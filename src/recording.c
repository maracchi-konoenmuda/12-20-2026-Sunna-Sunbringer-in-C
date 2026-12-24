#include "recording.h"

#include <stdlib.h>
#include <string.h>

static const int64_t kApart = 50000;  // microseconds: between two further apart than that nobody saw how they got there
static const int64_t kAtOnce = SWING_STEP;  // and these are at the same time, to whoever asks for one

static size_t place_floats(const Character *character) { return (size_t)character->bone_count * (sizeof(Matrix) / sizeof(float)); }

static size_t floats(const Character *character) { return place_floats(character) + character->shape_count; }

size_t recording_size(const Character *character, const Character *cat)
{
    return sizeof(Recorded) + (floats(character) + (cat ? floats(cat) : 0)) * sizeof(float);
}

bool recording_create(size_t largest, Recording *recording)
{
    size_t room = RECORDING_LARGEST / sizeof(Recorded);  // so that it is never the ring that is too small, whatever they wear
    *recording = (Recording){.room = room, .moments = calloc(room, sizeof(Recorded *)), .begin = malloc(largest), .taken = room * sizeof(Recorded *)};
    if (recording->moments && recording->begin)
        return true;
    recording_free(recording);
    return false;
}

static Recorded **slot(const Recording *recording, size_t number)
{
    return &recording->moments[(recording->first + number) % recording->room];
}

const Recorded *recording_moment(const Recording *recording, size_t number) { return *slot(recording, number); }
int64_t recording_first(const Recording *recording) { return recording_moment(recording, 0)->at; }
int64_t recording_last(const Recording *recording) { return recording_moment(recording, recording->count - 1)->at; }

static size_t size_of(const Recorded *moment)
{
    size_t size = moment->size;
    for (int i = 0; i < MOST_BESIDE; i++)
        size += moment->beside[i] ? moment->beside[i]->size : 0;
    return size;
}

static void drop_first(Recording *recording)
{
    Recorded **first = slot(recording, 0);
    recording->taken -= size_of(*first);
    for (int i = 0; i < MOST_BESIDE; i++)
        free((*first)->beside[i]);
    free(*first);
    *first = nullptr;
    recording->first = (recording->first + 1) % recording->room;
    recording->count--;
}

void recording_free(Recording *recording)
{
    while (recording->count)
        drop_first(recording);
    free(recording->moments);
    free(recording->begin);
    *recording = (Recording){};
}

// Memory for so large a moment, for which the earliest make room; null if there is none all the same. The last one always stays.
static Recorded *make_room(Recording *recording, size_t size)
{
    while (recording->count > 1 && (recording->count == recording->room || recording->taken + size > RECORDING_LARGEST))
        drop_first(recording);
    Recorded *now = recording->begin ? recording->begin : malloc(size);
    recording->begin = nullptr;
    while (!now && recording->count > 1) {
        drop_first(recording);
        now = malloc(size);
    }
    return now;
}

// Without a cat there is none in it.
static void write_down(Recorded *now, int64_t at, const Playing *playing, const Pose *pose, const Cat *cat)
{
    const Character *character = playing->character, *its = cat ? &cat->file.character : nullptr;
    *now = (Recorded){.at = at, .playing = *playing, .pose = *pose, .size = recording_size(character, its)};
    now->pose.places = (Matrix *)now->numbers;
    now->pose.shapes = now->numbers + place_floats(character);
    now->pose.placed = nullptr;
    now->pose.seen = nullptr;
    memcpy(now->pose.places, pose->places, character->bone_count * sizeof *pose->places);
    memcpy(now->pose.shapes, pose->shapes, character->shape_count * sizeof *pose->shapes);
    if (its) {
        now->cats = now->numbers + floats(character);
        memcpy(now->cats, cat->pose.places, place_floats(its) * sizeof(float));
        memcpy(now->cats + place_floats(its), cat->pose.shapes, its->shape_count * sizeof(float));
    }
}

void recording_add(Recording *recording, const Playing *playing, const Pose *pose, const Cat *cat)
{
    const Character *character = playing->character;
    int64_t at = playing->time;
    if (recording->count && recording_last(recording) >= at) {
        at = recording_last(recording) + 1;
        if (recording_outfit(recording, at) == character)
            return;
    }
    const Character *its = cat->now.there ? &cat->file.character : nullptr;
    size_t size = recording_size(character, its);
    Recorded *now = make_room(recording, size);
    if (!now)
        return;
    write_down(now, at, playing, pose, cat->now.there ? cat : nullptr);
    now->cat = cat->now;
    *slot(recording, recording->count++) = now;
    recording->taken += size;
    while (recording_first(recording) < at - RECORDING_KEEPS)
        drop_first(recording);
}

void recording_add_beside(Recording *recording, const Playing *playing, const Pose *pose)
{
    size_t size = recording_size(playing->character, nullptr);
    while (recording->count > 1 && recording->taken + size > RECORDING_LARGEST)
        drop_first(recording);
    Recorded *last = recording->count ? *slot(recording, recording->count - 1) : nullptr;
    int which = 0;
    while (last && which < MOST_BESIDE && last->beside[which] && last->beside[which]->playing.character != playing->character)
        which++;
    if (!last || which == MOST_BESIDE || last->beside[which] || !(last->beside[which] = malloc(size)))
        return;
    write_down(last->beside[which], last->at, playing, pose, nullptr);
    recording->taken += size;
}

size_t recording_before(const Recording *recording, int64_t time)
{
    size_t low = 0, high = recording->count;
    while (high - low > 1) {
        size_t middle = low + (high - low) / 2;
        if (recording_moment(recording, middle)->at <= time)
            low = middle;
        else
            high = middle;
    }
    return low;
}

const Character *recording_outfit(const Recording *recording, int64_t time)
{
    return recording_moment(recording, recording_before(recording, time))->playing.character;
}

size_t recording_nearest(const Recording *recording, int64_t time)
{
    size_t before = recording_before(recording, time);
    if (before + 1 == recording->count)
        return before;
    int64_t since = time - recording_moment(recording, before)->at;
    int64_t until = recording_moment(recording, before + 1)->at - time;
    return until < since ? before + 1 : before;
}

static void lay_between(const float *from, const float *to, float share, size_t count, float *between)
{
    for (size_t i = 0; i < count; i++)
        between[i] = from[i] + (to[i] - from[i]) * share;
}

// How much of the way it is from one moment to the next; 0 if nobody knows, as there is no next one, or that is in another outfit or too far away.
static float way_to(const Recorded *then, const Recorded *after, int64_t time)
{
    if (!after || after->playing.character != then->playing.character)
        return 0;
    int64_t since = time - then->at, apart = after->at - then->at;
    return since > 0 && apart <= kApart ? (float)since / (float)apart : 0;
}

// How somebody was in that moment, or so much of the way to the one after it.
static void take_pose(const Recorded *then, const Recorded *after, float share, Pose *pose)
{
    const Character *character = then->playing.character;
    Pose own = *pose;
    *pose = then->pose;
    pose->places = own.places;
    pose->shapes = own.shapes;
    pose->placed = own.placed;
    pose->seen = own.seen;
    Moment moment = playing_moment(&then->playing);
    pose_see(character, &moment, pose);
    size_t places = place_floats(character), shapes = character->shape_count;
    if (share > 0) {
        lay_between(&then->pose.places->row[0][0], &after->pose.places->row[0][0], share, places, &pose->places->row[0][0]);
        lay_between(then->pose.shapes, after->pose.shapes, share, shapes, pose->shapes);
    } else {  // to the last bit
        memcpy(pose->places, then->pose.places, places * sizeof(float));
        memcpy(pose->shapes, then->pose.shapes, shapes * sizeof(float));
    }
}

bool recording_take_pose(const Recording *recording, int64_t time, const Character *character, Pose *pose)
{
    const Recorded *then = recording->count ? recording_moment(recording, recording_nearest(recording, time)) : nullptr;
    if (!then || llabs(then->at - time) > kAtOnce || then->playing.character != character)
        return false;
    take_pose(then, nullptr, 0, pose);
    return true;
}

// How somebody was in that moment, or between it and the one after it, if they were there then too. What they played in between is written into that.
static const Playing *take(const Recorded *then, const Recorded *after, int64_t time, Playing *between, Pose *pose)
{
    float share = way_to(then, after, time);
    take_pose(then, after, share, pose);
    if (share > 0) {
        *between = then->playing;
        const Spot *from = &then->playing.spot, *to = &after->playing.spot;
        between->spot = (Spot){from->x + (to->x - from->x) * share, from->z + (to->z - from->z) * share, from->turned};
        between->under_way += (after->playing.under_way - then->playing.under_way) * share;
        if (after->playing.is_driven && after->playing.entered.count == then->playing.entered.count && after->playing.driven.seconds > then->playing.driven.seconds)
            between->driven.seconds += (after->playing.driven.seconds - then->playing.driven.seconds) * share;
    }
    return share > 0 ? between : &then->playing;
}

static const Recorded *moment_after(const Recording *recording, int64_t time)
{
    size_t number = recording_before(recording, time) + 1;
    return number < recording->count ? recording_moment(recording, number) : nullptr;
}

const Playing *recording_take(Recording *recording, int64_t time, Pose *pose)
{
    return take(recording_moment(recording, recording_before(recording, time)), moment_after(recording, time), time, &recording->between, pose);
}

CatNow recording_take_cat(const Recording *recording, int64_t time, const Character *cat, Pose *pose)
{
    const Recorded *then = recording_moment(recording, recording_before(recording, time)), *after = moment_after(recording, time);
    float share = way_to(then, after, time);
    CatNow now = then->cat;
    if (!now.there)
        return now;
    if (!share || !after->cat.there || after->cat.came != now.came)
        after = then;
    size_t places = place_floats(cat);
    lay_between(then->cats, after->cats, share, places, &pose->places->row[0][0]);
    lay_between(then->cats + places, after->cats + places, share, cat->shape_count, pose->shapes);
    const Spot *from = &then->cat.spot, *to = &after->cat.spot;
    now.spot = (Spot){from->x + (to->x - from->x) * share, from->z + (to->z - from->z) * share, from->turned};
    now.faded += (after->cat.faded - now.faded) * share;
    return now;
}

static const Recorded *beside_then(const Recording *recording, int64_t time, int which)
{
    return recording_moment(recording, recording_before(recording, time))->beside[which];
}

const Character *recording_outfit_beside(const Recording *recording, int64_t time, int which)
{
    const Recorded *then = beside_then(recording, time, which);
    return then ? then->playing.character : nullptr;
}

const Playing *recording_take_beside(Recording *recording, int64_t time, int which, Pose *pose)
{
    const Recorded *then = beside_then(recording, time, which), *after = moment_after(recording, time), *hers = nullptr;
    for (int i = 0; then && after && i < MOST_BESIDE; i++)
        if (after->beside[i] && after->beside[i]->playing.character == then->playing.character)
            hers = after->beside[i];
    return then ? take(then, hers, time, &recording->beside[which], pose) : nullptr;
}
