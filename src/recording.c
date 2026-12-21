#include "recording.h"

#include <stdlib.h>
#include <string.h>

static const int64_t kApart = 50000;  // microseconds: between two further apart than that nobody saw how they got there

static size_t place_floats(const Character *character) { return (size_t)character->bone_count * (sizeof(Matrix) / sizeof(float)); }

bool recording_create(const Character *character, Recording *recording)
{
    size_t size = sizeof(Recorded) + (place_floats(character) + character->shape_count) * sizeof(float), room = RECORDING_LARGEST / size;
    *recording = (Recording){.character = character, .size = size, .room = room, .moments = calloc(room, sizeof(Recorded *))};
    if (recording->moments && (recording->spare = malloc(size))) {  // so that there is always room for one
        recording->taken = size;
        return true;
    }
    recording_free(recording);
    return false;
}

void recording_free(Recording *recording)
{
    for (size_t i = 0; recording->moments && i < recording->room; i++)
        free(recording->moments[i]);
    free(recording->moments);
    free(recording->spare);
    *recording = (Recording){};
}

static Recorded **slot(const Recording *recording, size_t number)
{
    return &recording->moments[(recording->first + number) % recording->room];
}

const Recorded *recording_moment(const Recording *recording, size_t number) { return *slot(recording, number); }
int64_t recording_first(const Recording *recording) { return recording_moment(recording, 0)->playing.time; }
int64_t recording_last(const Recording *recording) { return recording_moment(recording, recording->count - 1)->playing.time; }

static void drop_first(Recording *recording)
{
    Recorded **first = slot(recording, 0);
    if (recording->spare) {
        free(recording->spare);
        recording->taken -= recording->size;
    }
    recording->spare = *first;
    *first = nullptr;
    recording->first = (recording->first + 1) % recording->room;
    recording->count--;
}

// Where the next is to lie. If there is no more memory, the earliest makes room for it.
static Recorded *next_slot(Recording *recording)
{
    if (recording->count == recording->room)
        drop_first(recording);
    Recorded **next = slot(recording, recording->count);
    if (!recording->spare && (recording->spare = malloc(recording->size)))
        recording->taken += recording->size;
    if (!recording->spare) {
        drop_first(recording);
        next = slot(recording, recording->count);
    }
    *next = recording->spare;
    recording->spare = nullptr;
    return *next;
}

void recording_add(Recording *recording, const Playing *playing, const Pose *pose)
{
    const Character *character = recording->character;
    int64_t time = playing->time;
    if (recording->count && recording_last(recording) >= time)
        return;
    while (recording->count && recording_first(recording) < time - RECORDING_KEEPS)
        drop_first(recording);
    Recorded *now = next_slot(recording);
    now->playing = *playing;
    now->pose = *pose;
    now->pose.places = (Matrix *)now->numbers;
    now->pose.shapes = now->numbers + place_floats(character);
    now->pose.placed = nullptr;
    memcpy(now->pose.places, pose->places, character->bone_count * sizeof *pose->places);
    memcpy(now->pose.shapes, pose->shapes, character->shape_count * sizeof *pose->shapes);
    recording->count++;
}

size_t recording_before(const Recording *recording, int64_t time)
{
    size_t low = 0, high = recording->count;
    while (high - low > 1) {
        size_t middle = low + (high - low) / 2;
        if (recording_moment(recording, middle)->playing.time <= time)
            low = middle;
        else
            high = middle;
    }
    return low;
}

size_t recording_nearest(const Recording *recording, int64_t time)
{
    size_t before = recording_before(recording, time);
    if (before + 1 == recording->count)
        return before;
    int64_t since = time - recording_moment(recording, before)->playing.time;
    int64_t until = recording_moment(recording, before + 1)->playing.time - time;
    return until < since ? before + 1 : before;
}

static void lay_between(const float *from, const float *to, float share, size_t count, float *between)
{
    for (size_t i = 0; i < count; i++)
        between[i] = from[i] + (to[i] - from[i]) * share;
}

const Playing *recording_take(Recording *recording, int64_t time, Pose *pose)
{
    size_t number = recording_before(recording, time);
    const Recorded *then = recording_moment(recording, number), *after = then;
    if (number + 1 < recording->count)
        after = recording_moment(recording, number + 1);
    int64_t since = time - then->playing.time, apart = after->playing.time - then->playing.time;
    float share = since > 0 && apart <= kApart ? (float)since / (float)apart : 0;

    Pose own = *pose;
    *pose = then->pose;
    pose->places = own.places;
    pose->shapes = own.shapes;
    pose->placed = own.placed;
    size_t places = place_floats(recording->character), shapes = recording->character->shape_count;
    if (share > 0) {
        lay_between(&then->pose.places->row[0][0], &after->pose.places->row[0][0], share, places, &pose->places->row[0][0]);
        lay_between(then->pose.shapes, after->pose.shapes, share, shapes, pose->shapes);
        recording->between = then->playing;
        const Spot *from = &then->playing.spot, *to = &after->playing.spot;
        recording->between.spot = (Spot){from->x + (to->x - from->x) * share, from->z + (to->z - from->z) * share, from->turned};
        recording->between.under_way += (after->playing.under_way - then->playing.under_way) * share;
    } else {  // to the last bit
        memcpy(pose->places, then->pose.places, places * sizeof(float));
        memcpy(pose->shapes, then->pose.shapes, shapes * sizeof(float));
    }
    return share > 0 ? &recording->between : &then->playing;
}
