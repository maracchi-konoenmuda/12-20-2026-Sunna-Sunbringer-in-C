#include "passage.h"

#include <stdlib.h>
#include <string.h>

static const float kLongest = 0.35f;   // seconds
static const float kFarApart = 1;      // radians that a bone turns by; what is at least so far apart takes the longest
static const float kMetresFar = 0.3f;  // that a bone moves by, for the same; and for a shape it is the whole of it
static const float kNothing = 0.002f;  // of that: not worth a passage
static const float kMostSwing = 1;     // that a bone would go on by at the speed it has, in radians or 0.3 m: more would throw it about

bool passage_create(const Character *character, Passage *passage)
{
    uint32_t bones = character->bone_count;
    *passage = (Passage){
        .from = calloc(bones, sizeof *passage->from),
        .bones = calloc(bones, sizeof *passage->bones),
        .shapes = calloc((size_t)character->shape_count + 1, sizeof *passage->shapes),
        .seen = calloc(bones, sizeof *passage->seen),
    };
    if (!passage->from || !passage->bones || !passage->shapes || !passage->seen) {
        passage_free(passage);
        return false;
    }
    for (uint32_t i = 0; i < character->part_count; i++) {
        const Part *part = &character->parts[i];
        for (uint32_t k = 0; part_is_seen(part) && k < part->head->joints; k++)
            passage->seen[part->joints[k].bone] = true;
    }
    for (uint32_t i = bones; i-- > 0;)  // and what those hang on
        if (passage->seen[i] && character->bones[i].parent >= 0)
            passage->seen[character->bones[i].parent] = true;
    return true;
}

void passage_free(Passage *passage)
{
    free(passage->from);
    free(passage->bones);
    free(passage->shapes);
    free(passage->seen);
    *passage = (Passage){};
}

// The turn that leads from one to the other the short way: its axis, as long as its angle.
static Vector turn_from_to(Quaternion from, Quaternion to) { return axis_of(both(back(from), to)); }

static float how_far_apart(const Character *character, const Passage *passage, const Pose *a, const Pose *b)
{
    float most = 0;
    for (uint32_t i = 0; i < character->bone_count; i++)
        if (passage->seen[i]) {
            most = fmaxf(most, length_of(turn_from_to(a->placed[i].rotation, b->placed[i].rotation)) / kFarApart);
            most = fmaxf(most, length_of(from_to(a->placed[i].position, b->placed[i].position)) / kMetresFar);
            most = fmaxf(most, length_of(from_to(a->placed[i].scale, b->placed[i].scale)));
        }
    for (uint32_t i = 0; i < character->shape_count; i++)
        most = fmaxf(most, fabsf(a->shapes[i] - b->shapes[i]));
    return most;
}

// Three courses: from one place to another, with the ways that are covered around each within so many seconds.
static void lay(Course course[3], Vector from, Vector to, Vector leaving, Vector arriving, float most)
{
    float fast = length_of(leaving), slow = length_of(arriving);
    leaving = scaled(leaving, fast > most ? most / fast : 1);
    arriving = scaled(arriving, slow > most ? most / slow : 1);
    course[0] = (Course){from.x, to.x, leaving.x, arriving.x};
    course[1] = (Course){from.y, to.y, leaving.y, arriving.y};
    course[2] = (Course){from.z, to.z, leaving.z, arriving.z};
}

void passage_lay(const Character *character, Going from, Going to, Passage *passage)
{
    float apart = how_far_apart(character, passage, from.at, to.at);
    passage->seconds = apart < kNothing ? 0 : kLongest * sqrtf(fminf(apart, 1));
    float before = from.apart > 0 ? passage->seconds / from.apart : 0, after = to.apart > 0 ? passage->seconds / to.apart : 0;
    for (uint32_t i = 0; i < character->bone_count; i++) {
        const Placement *a = &from.at->placed[i], *b = &to.at->placed[i], *earlier = &from.near->placed[i], *later = &to.near->placed[i];
        Course *course = passage->bones[i];
        passage->from[i] = a->rotation;
        lay(course, a->position, b->position, scaled(from_to(earlier->position, a->position), before),
            scaled(from_to(b->position, later->position), after), kMostSwing * kMetresFar);
        // The turn is laid as seen from where the bone was; so is how fast it turns at both ends, or it would arrive turning another way.
        Vector all_the_way = turn_from_to(a->rotation, b->rotation);
        lay(course + 3, (Vector){}, all_the_way, scaled(turn_from_to(earlier->rotation, a->rotation), before),
            scaled(from_to(all_the_way, turn_from_to(a->rotation, later->rotation)), after), kMostSwing);
        lay(course + 6, a->scale, b->scale, (Vector){}, (Vector){}, 0);
    }
    for (uint32_t i = 0; i < character->shape_count; i++)
        passage->shapes[i] = (Course){from.at->shapes[i], to.at->shapes[i], 0, 0};
    passage->blink = from.at->blink;
}

// Where it is at that share of the passage, from 0 to 1. How fast it was going is soon lost, and how fast it will go is taken up late: so
// within the first and the last eighth or so. Kept up for longer, it would throw a bone well past where any clip has it, and back.
static float at(const Course *course, float share)
{
    float s = share, rest = 1 - share, settled = s * s * (3 - 2 * s);
    float rest_7 = rest * rest * rest * rest * rest * rest * rest, s_7 = s * s * s * s * s * s * s;
    return course->from + (course->to - course->from) * settled + course->leaving * s * rest_7 - course->arriving * s_7 * rest;
}

static Vector three_at(const Course course[3], float share)
{
    return (Vector){at(&course[0], share), at(&course[1], share), at(&course[2], share)};
}

void passage_take(const Character *character, const Passage *passage, float seconds, Pose *pose)
{
    float share = passage->seconds > 0 ? between(0, seconds / passage->seconds, 1) : 1;
    for (uint32_t i = 0; i < character->bone_count; i++) {
        const Course *course = passage->bones[i];
        pose->placed[i] = (Placement){
            .position = three_at(course, share),
            .rotation = both(passage->from[i], turn_about(three_at(course + 3, share))),
            .scale = three_at(course + 6, share),
        };
    }
    for (uint32_t i = 0; i < character->shape_count; i++)
        pose->shapes[i] = at(&passage->shapes[i], share);
    pose->blink = passage->blink * (1 - share);
    pose->turn = 0;
    pose->way = (Vector){};
}

void passage_dress(const Alike *alike, const Passage *passage, const Pose *begins, Passage *to)
{
    to->seconds = passage->seconds;
    to->blink = passage->blink;
    for (uint32_t i = 0; i < alike->to->bone_count; i++) {
        int32_t same = alike->bones[i];
        const Placement *there = &begins->placed[i];
        Course *course = to->bones[i];
        to->from[i] = same < 0 ? there->rotation : passage->from[same];
        if (same >= 0) {
            memcpy(course, passage->bones[same], sizeof passage->bones[same]);
            continue;
        }
        lay(course, there->position, there->position, (Vector){}, (Vector){}, 0);
        lay(course + 3, (Vector){}, (Vector){}, (Vector){}, (Vector){}, 0);
        lay(course + 6, there->scale, there->scale, (Vector){}, (Vector){}, 0);
    }
    for (uint32_t i = 0; i < alike->to->shape_count; i++)
        to->shapes[i] = alike->shapes[i] < 0 ? (Course){begins->shapes[i], begins->shapes[i], 0, 0} : passage->shapes[alike->shapes[i]];
}
