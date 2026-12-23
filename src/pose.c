#include "pose.h"

#include <stdlib.h>
#include <string.h>

static Matrix matrix_of(const Placement *placement)
{
    Quaternion q = placement->rotation;
    Vector p = placement->position, s = placement->scale;
    return (Matrix){{
        {(1 - 2 * (q.y * q.y + q.z * q.z)) * s.x, 2 * (q.x * q.y - q.z * q.w) * s.y, 2 * (q.x * q.z + q.y * q.w) * s.z, p.x},
        {2 * (q.x * q.y + q.z * q.w) * s.x, (1 - 2 * (q.x * q.x + q.z * q.z)) * s.y, 2 * (q.y * q.z - q.x * q.w) * s.z, p.y},
        {2 * (q.x * q.z - q.y * q.w) * s.x, 2 * (q.y * q.z + q.x * q.w) * s.y, (1 - 2 * (q.x * q.x + q.y * q.y)) * s.z, p.z},
    }};
}

bool pose_create(const Character *character, Pose *pose)
{
    size_t bones = character->bone_count;
    *pose = (Pose){
        .places = calloc(bones, sizeof *pose->places),
        .shapes = calloc((size_t)character->shape_count + 1, sizeof *pose->shapes),
        .seen = calloc((size_t)character->part_count + 1, sizeof *pose->seen),
        .placed = calloc(bones, sizeof *pose->placed),
    };
    if (pose->places && pose->shapes && pose->seen && pose->placed) {
        pose_see(character, &(Moment){}, pose);
        return true;
    }
    pose_free(pose);
    return false;
}

void pose_free(Pose *pose)
{
    free(pose->places);
    free(pose->shapes);
    free(pose->seen);
    free(pose->placed);
    *pose = (Pose){};
}

// Takes what a track has at so many frames from the beginning of its clip.
static void take_track(const Track *track, double frame, Pose *pose)
{
    uint32_t last = track->head->keys - 1, target = track->head->target, moves = track->head->moves, numbers = numbers_in_key(moves);
    uint32_t before = frame < last ? (uint32_t)frame : last, after = before < last ? before + 1 : last;
    float share = before < last ? (float)(frame - before) : 0;
    const float *from = &track->keys[(size_t)before * numbers], *to = &track->keys[(size_t)after * numbers];

    // A turn can be written down in two ways, each the other times -1. From one to the next it goes the short way round.
    float sign = 1, value[4];
    if (numbers == 4 && from[0] * to[0] + from[1] * to[1] + from[2] * to[2] + from[3] * to[3] < 0)
        sign = -1;
    for (uint32_t i = 0; i < numbers; i++)
        value[i] = from[i] + (sign * to[i] - from[i]) * share;

    switch (moves) {
    case TRACK_POSITION:
        pose->placed[target].position = (Vector){value[0], value[1], value[2]};
        break;
    case TRACK_ROTATION: {
        float length = sqrtf(value[0] * value[0] + value[1] * value[1] + value[2] * value[2] + value[3] * value[3]);
        pose->placed[target].rotation = (Quaternion){value[0] / length, value[1] / length, value[2] / length, value[3] / length};
        break;
    }
    case TRACK_SCALE:
        pose->placed[target].scale = (Vector){value[0], value[1], value[2]};
        break;
    case TRACK_SHAPE:
        pose->shapes[target] = fminf(fmaxf(value[0], 0), 1);  // as the game holds them
        break;
    case TRACK_WAY:
        pose->way = (Vector){value[0], 0, value[2]};  // how high they are belongs to the clip
        break;
    case TRACK_TURN:
        pose->turn = 2 * atan2f(value[1], value[3]);
        break;
    case TRACK_BLINK:
        pose->blink = value[0];
        break;
    }
}

void pose_take(const Character *character, const Moment *moment, Pose *pose)
{
    for (uint32_t i = 0; i < character->bone_count; i++)
        pose->placed[i] = character->bones[i].built;
    memset(pose->shapes, 0, character->shape_count * sizeof *pose->shapes);
    pose->blink = pose->turn = 0;
    pose->way = (Vector){};
    const Clip *clip = moment->clip;
    for (uint32_t i = 0; clip && i < clip->track_count; i++)
        take_track(&clip->tracks[i], moment->seconds * clip->head->rate, pose);
    for (uint32_t i = 0; i < character->bone_count; i++)
        if (character->bones[i].parent < 0)
            pose->placed[i].position = from_to(pose->way, pose->placed[i].position);
}

void pose_see(const Character *character, const Moment *moment, Pose *pose)
{
    memset(pose->seen, true, character->part_count * sizeof *pose->seen);
    const Clip *clip = moment->clip;
    for (uint32_t i = 0; clip && i < clip->track_count; i++) {
        const TrackHead *head = clip->tracks[i].head;
        double frame = fmin(moment->seconds * clip->head->rate, head->keys - 1);
        if (head->moves == TRACK_SEEN)
            pose->seen[head->target] = clip->tracks[i].keys[(uint32_t)frame] > 0;
    }
}

void pose_copy(const Character *character, const Pose *from, Pose *to)
{
    memcpy(to->placed, from->placed, character->bone_count * sizeof *to->placed);
    memcpy(to->shapes, from->shapes, character->shape_count * sizeof *to->shapes);
    memcpy(to->seen, from->seen, character->part_count * sizeof *to->seen);
    to->blink = from->blink;
    to->way = from->way;
    to->turn = from->turn;
}

void pose_turn(const Character *character, float radians, Pose *pose)
{
    if (!radians)  // then not even by what is rounded off
        return;
    Quaternion by = turn_about_up(radians);
    for (uint32_t i = 0; i < character->bone_count; i++)
        if (character->bones[i].parent < 0) {
            pose->placed[i].position = turned(by, pose->placed[i].position);
            pose->placed[i].rotation = both(by, pose->placed[i].rotation);
        }
}

void pose_put_away(const Character *character, Pose *pose)
{
    for (uint32_t i = 0; i < character->bone_count; i++)
        if (character->put_away[i])
            pose->placed[i].scale = (Vector){};
}

void pose_take_cat(const Character *character, const Pose *there, Pose *pose)
{
    for (uint32_t i = 0; i < character->bone_count; i++)
        if (character->of_cat[i])
            pose->placed[i] = there->placed[i];
}

static bool hangs_on(const Character *character, const Part *part, uint32_t bone)
{
    for (uint32_t i = 0; i < part->head->joints; i++)
        for (int32_t on = (int32_t)part->joints[i].bone; on >= 0; on = character->bones[on].parent)
            if (on == (int32_t)bone)
                return true;
    return false;
}

bool pose_lacks_weapon(const Character *character, const Pose *pose, uint32_t bone)
{
    if (!character->of_weapons[bone])
        return false;
    for (uint32_t i = 0; i < character->part_count; i++) {
        const Part *part = &character->parts[i];
        if (part->head->shown == PART_IN_FIGHT && hangs_on(character, part, bone) && part_is_there(part, pose->seen[i], pose->places, SEEN_IN_FIGHT))
            return false;
    }
    return true;
}

Weapon pose_weapon(const Character *character, const Pose *from, const Pose *to, uint32_t bone)
{
    bool comes = pose_lacks_weapon(character, from, bone), goes = pose_lacks_weapon(character, to, bone);
    return comes == goes ? WEAPON_IN_BOTH : comes ? WEAPON_COMES : WEAPON_GOES;
}

void pose_hold_weapon(Weapon weapon, Placement *from, Placement *to)
{
    const Placement *there = weapon == WEAPON_COMES ? to : from;
    if (weapon == WEAPON_IN_BOTH)
        return;
    from->position = to->position = there->position;
    from->rotation = to->rotation = there->rotation;
}

void pose_shift(const Character *character, Vector by, Pose *pose)
{
    for (uint32_t i = 0; i < character->bone_count; i++)
        if (character->bones[i].parent < 0)
            pose->placed[i].position = sum(pose->placed[i].position, by);
}

Placement pose_bone(const Character *character, const Pose *pose, uint32_t bone)
{
    Placement at = pose->placed[bone];
    for (int32_t on = character->bones[bone].parent; on >= 0; on = character->bones[on].parent) {
        const Placement *parent = &pose->placed[on];
        Vector place = {at.position.x * parent->scale.x, at.position.y * parent->scale.y, at.position.z * parent->scale.z};
        at.position = sum(parent->position, turned(parent->rotation, place));
        at.rotation = both(parent->rotation, at.rotation);
    }
    return at;
}

void pose_place(const Character *character, Pose *pose)
{
    for (uint32_t i = 0; i < character->bone_count; i++) {
        int32_t parent = character->bones[i].parent;
        Matrix place = matrix_of(&pose->placed[i]);
        pose->places[i] = parent < 0 ? place : combined(&pose->places[parent], &place);
    }
}

Vector pose_point(const Pose *pose, const Part *part, const Vertex *vertex)
{
    Vector place = {};
    for (int i = 0; i < 4; i++) {
        if (!vertex->weights[i])
            continue;
        const Joint *joint = &part->joints[vertex->joints[i]];
        Vector from_bone = moved(&joint->from_mesh, vertex->position);
        place = sum(place, scaled(moved(&pose->places[joint->bone], from_bone), vertex->weights[i]));
    }
    return place;
}

bool pose_has_size(const Pose *pose, const Part *part)
{
    for (uint32_t i = 0; i < part->head->joints; i++) {
        const Matrix *place = &pose->places[part->joints[i].bone];
        for (int k = 0; k < 9; k++)
            if (place->row[k / 3][k % 3])
                return true;
    }
    return false;
}

Box box_round(const Box *a, const Box *b)
{
    return (Box){
        {fminf(a->low.x, b->low.x), fminf(a->low.y, b->low.y), fminf(a->low.z, b->low.z)},
        {fmaxf(a->high.x, b->high.x), fmaxf(a->high.y, b->high.y), fmaxf(a->high.z, b->high.z)},
    };
}

static bool hangs_on_any(const Part *part, const Vertex *vertex, const bool *bones)
{
    bool any = false;
    for (int i = 0; i < 4; i++)
        any = any || (vertex->weights[i] && bones[part->joints[vertex->joints[i]].bone]);
    return any;
}

bool pose_box(const Character *character, const Pose *pose, uint32_t number, uint32_t too, Box *box)
{
    return pose_box_without(character, pose, number, too, nullptr, box);
}

bool pose_box_without(const Character *character, const Pose *pose, uint32_t number, uint32_t too, const bool *bones, Box *box)
{
    const Part *part = &character->parts[number];
    Vertex *vertices = part_is_there(part, pose->seen[number], pose->places, too) && pose_has_size(pose, part) ? malloc(part->head->vertices * sizeof *vertices) : nullptr;
    if (!vertices)
        return false;
    shifted_vertices(character, number, pose->shapes, vertices);
    *box = (Box){{INFINITY, INFINITY, INFINITY}, {-INFINITY, -INFINITY, -INFINITY}};
    for (uint32_t k = 0; k < part->head->sections; k++) {
        const Section *section = &part->sections[k];
        for (uint32_t n = 0; section_is_seen(part, section, too) && n < section->count; n++) {
            const Vertex *vertex = &vertices[part->indices[section->first + n]];
            if (bones && hangs_on_any(part, vertex, bones))
                continue;
            Vector at = pose_point(pose, part, vertex);
            *box = box_round(box, &(Box){at, at});
        }
    }
    free(vertices);
    return box->low.x <= box->high.x && isfinite(box->high.x - box->low.x + box->high.y - box->low.y + box->high.z - box->low.z);
}
