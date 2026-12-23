#include "framing.h"

#include <stdlib.h>

// All shares are of how high they are built.
static const float kMiddle = 0.12f;       // so near to the line up through their middle a point counts
static const float kWaist = 0.5f;         // above that is the upper body,
static const float kHead = 0.85f;         // and above that the head of who has no face of their own
static const float kWholeSeen = 1.65f, kWholeAcross = 1.1f;  // how much of the stage is seen: room for arms that are raised or held out
static const float kUpperSeen = 0.66f, kUpperAcross = 0.5f, kUpperMiddle = 0.77f;
static const float kFaceSeen = 2.0f;      // times the face itself
static const float kLeaps = 0.04f;        // so much higher than they stand their head or middle is in a leap
static const float kDegrees = 57.2957795f;

typedef enum Among { AMONG_WHOLE, AMONG_UPPER, AMONG_FACE, AMONG_HEAD, AMONG_ALL } Among;

// What is being looked through: somebody as they were built.
typedef struct Built {
    const Character *character;
    const Pose *pose;
    Box box;
} Built;

static bool is_among(const Built *built, Among among, uint32_t number, Vector at)
{
    const Part *part = &built->character->parts[number];
    float height = built->box.high.y - built->box.low.y, up = at.y - built->box.low.y;
    bool in_the_middle = hypotf(at.x, at.z) < kMiddle * height;
    switch (among) {
    case AMONG_WHOLE:
        return in_the_middle;
    case AMONG_UPPER:
        return in_the_middle && up > kWaist * height && up < kHead * height;  // the head may look elsewhere
    case AMONG_FACE:
        return part->head->head != NO_BONE && part_has_shapes(built->character, number);  // hair turns with the head as well
    case AMONG_HEAD:
        return in_the_middle && up > kHead * height;
    case AMONG_ALL:
        return true;
    }
    return false;
}

// Goes through all points of that kind, and takes every so many-th of them. Gives how many there are.
static int gather(const Built *built, Among among, int every, Sampled *sampled, Box *box)
{
    int found = 0;
    sampled->count = 0;
    *box = (Box){{INFINITY, INFINITY, INFINITY}, {-INFINITY, -INFINITY, -INFINITY}};
    for (uint32_t i = 0; i < built->character->part_count; i++) {
        const Part *part = &built->character->parts[i];
        bool there = part_is_seen(part, false) && pose_has_size(built->pose, part);
        for (uint32_t k = 0; there && k < part->head->vertices; k++) {
            Vector at = pose_point(built->pose, part, &part->vertices[k]);
            if (!is_among(built, among, i, at))
                continue;
            *box = box_round(box, &(Box){at, at});
            if (found++ % every == 0 && sampled->count < MOST_SAMPLES)
                sampled->samples[sampled->count++] = (Sample){.part = part, .vertex = &part->vertices[k]};
        }
    }
    return found;
}

static Box sample(const Built *built, Among among, Among otherwise, Sampled *sampled)
{
    Box box;
    int found = gather(built, among, 1, sampled, &box);
    if (!found)
        found = gather(built, among = otherwise, 1, sampled, &box);
    if (!found)
        found = gather(built, among = AMONG_ALL, 1, sampled, &box);
    gather(built, among, (found + MOST_SAMPLES - 1) / MOST_SAMPLES, sampled, &box);
    return box;
}

// Gives each sample the part it has in two sums over them all: one is where the point that was at middle as they were built is now, the
// other the way that was +z then. Both follow from the turn and shift that takes the samples, as nearly as can be, from where they were to
// where they are.
static void weigh(const Pose *built, Vector middle, Sampled *sampled)
{
    Vector mean = {}, x = {}, y = {}, z = {};  // the last three: how the samples lie about their mean, squared
    for (int i = 0; i < sampled->count; i++)
        mean = sum(mean, scaled(pose_point(built, sampled->samples[i].part, sampled->samples[i].vertex), 1 / (float)sampled->count));
    for (int i = 0; i < sampled->count; i++) {
        Vector from = from_to(mean, pose_point(built, sampled->samples[i].part, sampled->samples[i].vertex));
        x = sum(x, scaled(from, from.x));
        y = sum(y, scaled(from, from.y));
        z = sum(z, scaled(from, from.z));
    }
    float little = 1e-6f * (x.x + y.y + z.z) + 1e-12f;  // so that it goes well if all lie in one plane
    x.x += little;
    y.y += little;
    z.z += little;
    Vector yz = cross(y, z), zx = cross(z, x), xy = cross(x, y), shift = from_to(mean, middle);
    float whole = along(x, yz);
    Vector to_middle = scaled(sum(sum(scaled(yz, shift.x), scaled(zx, shift.y)), scaled(xy, shift.z)), 1 / whole);
    Vector to_front = scaled(xy, 1 / whole);
    for (int i = 0; i < sampled->count; i++) {
        Sample *one = &sampled->samples[i];
        Vector from = from_to(mean, pose_point(built, one->part, one->vertex));
        one->at = 1 / (float)sampled->count + along(from, to_middle);
        one->facing = along(from, to_front);
    }
}

bool frames_create(const Character *character, Frames *frames)
{
    Pose pose;
    *frames = (Frames){.character = character, .ahead = calloc(character->bone_count, sizeof *frames->ahead)};
    if (!frames->ahead || !pose_create(character, &pose))
        return false;
    pose_take(character, &(Moment){}, &pose);
    pose_place(character, &pose);
    Built built = {.character = character, .pose = &pose};
    gather(&built, AMONG_ALL, 1, &frames->whole, &built.box);
    float low = built.box.low.y, height = built.box.high.y - low;

    sample(&built, AMONG_WHOLE, AMONG_ALL, &frames->whole);
    weigh(&pose, (Vector){0, low + height / 2, 0}, &frames->whole);
    frames->whole.height = kWholeSeen * height;
    frames->whole.width = kWholeAcross * height;
    frames->middle = low + height / 2;

    sample(&built, AMONG_UPPER, AMONG_WHOLE, &frames->upper);
    weigh(&pose, (Vector){0, low + kUpperMiddle * height, 0}, &frames->upper);
    frames->upper.height = kUpperSeen * height;
    frames->upper.width = kUpperAcross * height;

    Box face = sample(&built, AMONG_FACE, AMONG_HEAD, &frames->face);
    weigh(&pose, scaled(sum(face.low, face.high), 0.5f), &frames->face);
    frames->head = (face.low.y + face.high.y) / 2;
    frames->face.height = frames->face.width = kFaceSeen * (face.high.y - face.low.y);
    pose_free(&pose);
    return true;
}

void frames_free(Frames *frames)
{
    free(frames->ahead);
    *frames = (Frames){};
}

static float height_of(const Sampled *sampled, const Pose *pose)
{
    float height = 0;
    for (int i = 0; i < sampled->count; i++)
        height += sampled->samples[i].at * pose_point(pose, sampled->samples[i].part, sampled->samples[i].vertex).y;
    return height;
}

float frames_leap(const Frames *frames, const Pose *pose)
{
    float higher = fmaxf(height_of(&frames->whole, pose) - frames->middle, height_of(&frames->face, pose) - frames->head);
    return higher - kLeaps * frames->whole.height / kWholeSeen;
}

Framing frames_take(const Frames *frames, const Pose *pose, const Gazed *gazed, View view, float shape)
{
    const Sampled *sampled = view == VIEW_FACE ? &frames->face : view == VIEW_UPPER ? &frames->upper : &frames->whole;
    Vector at = {}, facing = {};
    Pose ahead = *pose;
    if (gazed->any) {
        gaze_take_off(frames->character, gazed, pose, frames->ahead);
        ahead.places = frames->ahead;
    }
    for (int i = 0; i < sampled->count; i++) {
        const Sample *one = &sampled->samples[i];
        Vector place = pose_point(pose, one->part, one->vertex);
        at = sum(at, scaled(place, one->at));
        if (gazed->any)
            place = pose_point(&ahead, one->part, one->vertex);
        facing = sum(facing, scaled(place, one->facing));
    }
    if (sampled == &frames->whole)
        at.y = frames->middle;  // the camera does not nod with each step
    return (Framing){
        .at = at,
        .round = atan2f(facing.x, facing.z) * kDegrees + (view == VIEW_BACK ? 180 : 0),
        .above = view == VIEW_FACE ? 0 : view == VIEW_UPPER ? 2 : 4,
        .distance = fmaxf(sampled->height, sampled->width / shape) / (2 * tanf(camera_height_of_view() / 2)),
    };
}
