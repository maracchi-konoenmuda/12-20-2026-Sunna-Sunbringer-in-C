#include "swing.h"

#include <stdlib.h>
#include <string.h>

// The game's settings are shares: so much of the way, or of the speed, within one of its steps. How long such a step is it says itself,
// beside the settings (VarTimeStep, BaseFps): a thirtieth of a second.
static const float kGameSteps = 30;  // a second
static const float kStep = SWING_STEP / 1e6f;
static const float kGravity = 9.81f;
enum { STEPS_TO_REST = 1000000 / SWING_STEP };  // what they put on hangs still after so many: a second
enum { ROUNDS = 4 };  // how often a step goes over all that holds a line together

typedef struct SwingLine {
    bool free;         // whether its point swings; or else it is where the clip has it
    float lightness;   // 1 / mass, 0 if it is not free
    Vector began;      // where its point was as the step began, after what it goes along with
    Vector direction;  // from what it hangs from, as the clip has it,
    float length;      // and how far
} SwingLine;

// ---- Turns ----

static const Quaternion kNoTurn = {0, 0, 0, 1};

static Vector direction_of(Vector a, Vector otherwise)
{
    float length = length_of(a);
    return length > 1e-9f ? scaled(a, 1 / length) : otherwise;
}

static Vector any_across(Vector a)
{
    return direction_of(cross(a, fabsf(a.x) < 0.5f ? (Vector){1, 0, 0} : (Vector){0, 1, 0}), (Vector){0, 0, 1});
}

// The shortest turn from one direction to another.
static Quaternion turn_between(Vector from, Vector to)
{
    float alike = along(from, to);
    Vector axis = alike > -0.9999f ? cross(from, to) : any_across(from);
    return whole((Quaternion){axis.x, axis.y, axis.z, alike > -0.9999f ? 1 + alike : 0});
}

// So much of a turn, the short way round.
static Quaternion share_of_turn(Quaternion a, float share)
{
    if (a.w < 0)
        a = (Quaternion){-a.x, -a.y, -a.z, -a.w};
    Vector axis = {a.x, a.y, a.z};
    float sine = length_of(axis), half = atan2f(sine, a.w) * share;
    axis = scaled(axis, sine > 1e-9f ? sinf(half) / sine : share);
    return whole((Quaternion){axis.x, axis.y, axis.z, cosf(half)});
}

// How a bone is turned on the stage; -1 is the stage itself.
static Quaternion turn_of_bone(const Character *character, const Pose *pose, int32_t bone)
{
    Quaternion turn = kNoTurn;
    for (; bone >= 0; bone = character->bones[bone].parent)
        turn = both(pose->placed[bone].rotation, turn);
    return whole(turn);
}

static Vector place_of_bone(const Pose *pose, int32_t bone)
{
    return bone < 0 ? (Vector){} : (Vector){pose->places[bone].row[0][3], pose->places[bone].row[1][3], pose->places[bone].row[2][3]};
}

static Vector place_of_point(const Pose *pose, const ClothPoint *point) { return moved(&pose->places[point->bone], point->end); }

// ---- What swings where ----

static const bool *loose_in(const Swing *swing, const Clip *clip)
{
    uint32_t which = clip ? (uint32_t)(clip - swing->character.clips) : swing->character.clip_count;
    return &swing->loose[(size_t)which * swing->points];
}

// Marks each bone of which anything is keyed in the clip, and all that it hangs from. A clip has a single key for what stays still.
static void mark_keyed(const Character *character, const Clip *clip, bool *keyed)
{
    memset(keyed, 0, character->bone_count);
    for (uint32_t i = 0; clip && i < clip->track_count; i++) {
        const TrackHead *track = clip->tracks[i].head;
        if (track->moves >= TRACK_SHAPE || track->keys == 1)  // the others move no bone
            continue;
        for (int32_t bone = (int32_t)track->target; bone >= 0 && !keyed[bone]; bone = character->bones[bone].parent)
            keyed[bone] = true;
    }
}

// Marks each bone that some clip moves, and only the one itself.
static void mark_moved(const Clip *clip, bool *moved)
{
    for (uint32_t i = 0; i < clip->track_count; i++)
        if (clip->tracks[i].head->moves < TRACK_SHAPE && clip->tracks[i].head->keys > 1)
            moved[clip->tracks[i].head->target] = true;
}

// Finds what becomes in that clip of the bones that only this outfit has. Those that move anywhere are marked; the other marks are to work with.
static OwnMoves find_own(const Swing *swing, const Clip *clip, const bool *moved_anywhere, bool *moves)
{
    const Character *character = &swing->character;
    const bool *loose = loose_in(swing, clip);
    OwnMoves own = {};
    if (!character->bone_in_default)
        return own;
    memset(moves, 0, character->bone_count);
    mark_moved(clip, moves);
    for (uint32_t i = 0; i < character->cloth_count; i++)
        for (uint32_t k = 0; k < character->cloths[i].head->points; k++, loose++)
            if (*loose) {
                uint32_t bone = character->cloths[i].points[k].bone;
                moves[bone] = true;
                own.swings = own.swings || character->bone_in_default[bone] < 0;
            }
    for (uint32_t i = 0; i < character->bone_count; i++) {
        int32_t parent = character->bones[i].parent;
        if (character->bone_in_default[i] >= 0)
            continue;
        moves[i] = moves[i] || (parent >= 0 && character->bone_in_default[parent] < 0 && moves[parent]);
        own.stays = own.stays || (moved_anywhere[i] && !moves[i]);
    }
    return own;
}

bool swing_create(const Character *character, Swing *swing)
{
    *swing = (Swing){.character = *character};
    for (uint32_t i = 0; i < character->cloth_count; i++)
        swing->points += character->cloths[i].head->points;
    size_t count = swing->points;
    swing->loose = calloc(((size_t)character->clip_count + 1) * count + 1, sizeof *swing->loose);
    swing->own = calloc((size_t)character->clip_count + 1, sizeof *swing->own);
    swing->along = calloc(count + 1, sizeof *swing->along);
    swing->lines = calloc(count + 1, sizeof *swing->lines);
    bool *keyed = calloc((size_t)character->bone_count + 1, sizeof *keyed);
    bool *moved = calloc((size_t)character->bone_count + 1, sizeof *moved);
    if (!swing->loose || !swing->own || !swing->along || !swing->lines || !keyed || !moved) {
        free(keyed);
        free(moved);
        swing_free(swing);
        return false;
    }
    uint32_t first = 0;
    for (uint32_t i = 0; i < character->cloth_count; i++) {
        const Cloth *cloth = &character->cloths[i];
        for (uint32_t k = 0; k < cloth->head->points; k++) {
            int32_t from = cloth->points[k].hangs_from;
            swing->along[first + k] = -1;
            if (from >= 0 && swing->along[first + (uint32_t)from] < 0)  // where a line parts, the bone lies along the first
                swing->along[first + (uint32_t)from] = (int32_t)k;
        }
        first += cloth->head->points;
    }
    for (uint32_t c = 0; c <= character->clip_count; c++) {
        const Clip *clip = c < character->clip_count ? &character->clips[c] : nullptr;
        mark_keyed(character, clip, keyed);
        bool *loose = &swing->loose[c * count];
        first = 0;
        for (uint32_t i = 0; i < character->cloth_count; i++) {
            const Cloth *cloth = &character->cloths[i];
            for (uint32_t k = 0; k < cloth->head->points; k++, first++)
                loose[first] = swing->along[first] >= 0 && !keyed[cloth->points[k].bone];
        }
    }
    for (uint32_t c = 0; c < character->clip_count; c++)
        mark_moved(&character->clips[c], moved);
    for (uint32_t c = 0; c < character->clip_count; c++)
        swing->own[c] = find_own(swing, &character->clips[c], moved, keyed);
    free(keyed);
    free(moved);
    return true;
}

void swing_free(Swing *swing)
{
    free(swing->loose);
    free(swing->own);
    free(swing->along);
    free(swing->lines);
    *swing = (Swing){};
}

size_t swing_state_size(const Swing *swing) { return sizeof(SwingState) + swing->points * sizeof(SwingPoint); }

bool swing_has_any(const Swing *swing, const Clip *clip)
{
    const bool *loose = loose_in(swing, clip);
    for (uint32_t i = 0; i < swing->points; i++)
        if (loose[i])
            return true;
    return false;
}

void swing_mark(const Swing *swing, const Clip *clip, bool *bones)
{
    const Character *character = &swing->character;
    const bool *loose = loose_in(swing, clip);
    memset(bones, 0, character->bone_count);
    for (uint32_t i = 0; i < character->cloth_count; i++)
        for (uint32_t k = 0; k < character->cloths[i].head->points; k++, loose++)
            bones[character->cloths[i].points[k].bone] |= *loose;
    for (uint32_t i = 0; i < character->bone_count; i++)
        bones[i] = bones[i] || (character->bones[i].parent >= 0 && bones[character->bones[i].parent]);
}

OwnMoves swing_own_in(const Swing *swing, const Clip *clip) { return swing->own[clip - swing->character.clips]; }

// ---- What sways by itself ----

// To and fro like a pendulum, by the number of the step alone: so nothing that begins or ends in between throws it off its beat.
static float angle_of_sway(const float between[2], float starts, float seconds, int64_t step)
{
    double rounds = (double)step * SWING_STEP / 1e6 / (double)seconds + (double)starts;
    float share = 0.5f + 0.5f * sinf((float)(rounds - floor(rounds)) * 6.2831853f);
    return between[0] + share * (between[1] - between[0]);
}

// Turns what sways by itself and is loose in that clip, as it is at that step: what hangs there then swings after it, as after a clip.
static void sway(const Swing *swing, const Clip *clip, int64_t step, Pose *pose)
{
    const Character *character = &swing->character;
    const bool *loose = loose_in(swing, clip);
    const int32_t *along = swing->along;
    bool any = false;
    for (uint32_t i = 0; i < character->cloth_count; i++) {
        const Cloth *cloth = &character->cloths[i];
        for (uint32_t k = 0; k < cloth->head->sways; k++) {
            const ClothSway *own = &cloth->sways[k];
            const ClothPoint *point = &cloth->points[own->point];
            if (!loose[own->point])
                continue;
            const ClothPoint *next = &cloth->points[along[own->point]];
            Vector line = next->is_end ? next->end : character->bones[next->bone].built.position;
            Quaternion up = turn_about(scaled(direction_of(cross(line, point->facing), (Vector){}),
                angle_of_sway(own->up, own->up_starts, own->seconds, step)));
            Quaternion sideways = turn_about(scaled(direction_of(point->facing, (Vector){}),
                angle_of_sway(own->sideways, own->side_starts, own->seconds, step)));
            Quaternion *turn = &pose->placed[point->bone].rotation;
            *turn = whole(both(*turn, both(sideways, up)));
            any = true;
        }
        loose += cloth->head->points;
        along += cloth->head->points;
    }
    if (any)
        pose_place(character, pose);
}

// ---- From one clip to another ----

// The first point of the line that this one belongs to, and the bone it hangs on as a whole.
static uint32_t first_of(const Cloth *cloth, uint32_t number)
{
    while (cloth->points[number].hangs_from >= 0)
        number = (uint32_t)cloth->points[number].hangs_from;
    return number;
}

static int32_t hangs_on(const Character *character, const Cloth *cloth, uint32_t number)
{
    return character->bones[cloth->points[first_of(cloth, number)].bone].parent;
}

void swing_let_go(const Swing *swing, const Clip *clip, const Pose *seen, SwingState *state)
{
    const Character *character = &swing->character;
    const bool *loose = loose_in(swing, clip);
    SwingPoint *now = state->points;
    for (uint32_t i = 0; i < character->cloth_count; i++) {
        const Cloth *cloth = &character->cloths[i];
        for (uint32_t k = 0; k < cloth->head->points; k++) {
            const ClothPoint *point = &cloth->points[k];
            int32_t on = hangs_on(character, cloth, k);
            Quaternion as_seen_there = back(turn_of_bone(character, seen, on));
            bool swung = point->hangs_from >= 0 && loose[point->hangs_from];
            now[k].at = turned(as_seen_there, from_to(place_of_bone(seen, on), place_of_point(seen, point)));
            now[k].speed = swung ? turned(as_seen_there, now[k].speed) : (Vector){};
            now[k].before = now[k].now = seen->placed[point->bone].rotation;
        }
        now += cloth->head->points;
        loose += cloth->head->points;
    }
}

void swing_take_up(const Swing *swing, const Clip *clip, Pose *pose, SwingState *state)
{
    const Character *character = &swing->character;
    sway(swing, clip, state->step, pose);
    SwingPoint *now = state->points;
    for (uint32_t i = 0; i < character->cloth_count; i++) {
        const Cloth *cloth = &character->cloths[i];
        for (uint32_t k = 0; k < cloth->head->points; k++) {
            int32_t on = hangs_on(character, cloth, k);
            now[k].hung = turn_of_bone(character, pose, on);
            now[k].at = sum(place_of_bone(pose, on), turned(now[k].hung, now[k].at));
            now[k].speed = turned(now[k].hung, now[k].speed);
            now[k].posed = place_of_point(pose, &cloth->points[k]);
        }
        now += cloth->head->points;
    }
    if (character->felt->bone != NO_BONE) {
        state->felt_at = place_of_bone(pose, (int32_t)character->felt->bone);
        state->felt_turn = turn_of_bone(character, pose, (int32_t)character->felt->bone);
    }
}

// ---- From one outfit into another ----

// The same point as it swung in the outfit they leave; null if it did not.
static const SwingPoint *same_point(const Undressed *from, const ClothPoint *point)
{
    const Character *character = &from->swing->character;
    int32_t bone = from->alike->bones[point->bone];
    const bool *loose = loose_in(from->swing, from->clip);
    const SwingPoint *points = from->state->points;
    for (uint32_t i = 0; bone >= 0 && i < character->cloth_count; i++) {
        const ClothPoint *all = character->cloths[i].points;
        uint32_t count = character->cloths[i].head->points;
        for (uint32_t k = 0; k < count; k++)
            if (all[k].bone == (uint32_t)bone && all[k].is_end == point->is_end)
                return all[k].hangs_from >= 0 && loose[all[k].hangs_from] ? &points[k] : nullptr;
        points += count;
        loose += count;
    }
    return nullptr;
}

static void take_up_in(const Swing *swing, const Clip *clip, const Pose *pose, Pose *work, SwingState *state)
{
    pose_copy(&swing->character, pose, work);
    pose_place(&swing->character, work);
    swing_take_up(swing, clip, work, state);
}

// Has all of it come to rest in that pose, from how it hung on them last, by the step that it is at then.
static void settle(const Swing *swing, const Clip *clip, const Pose *now, Pose *work, SwingState *state)
{
    const Character *character = &swing->character;
    const bool *loose = loose_in(swing, clip);
    const SwingPoint *last = state->points;
    pose_copy(character, now, work);
    for (uint32_t i = 0; i < character->cloth_count; i++)
        for (uint32_t k = 0; k < character->cloths[i].head->points; k++, last++, loose++)
            if (*loose)
                work->placed[character->cloths[i].points[k].bone].rotation = last->now;
    pose_place(character, work);
    swing_let_go(swing, clip, work, state);
    take_up_in(swing, clip, now, work, state);
    for (int i = 0; i < STEPS_TO_REST; i++) {
        pose_copy(character, now, work);
        pose_place(character, work);
        swing_step(swing, clip, work, state);
    }
}

void swing_recall(const Swing *swing, const Clip *clip, const Pose *pose, SwingState *state)
{
    const Character *character = &swing->character;
    const bool *loose = loose_in(swing, clip);
    SwingPoint *point = state->points;
    for (uint32_t i = 0; i < character->cloth_count; i++)
        for (uint32_t k = 0; k < character->cloths[i].head->points; k++, point++, loose++)
            if (!*loose)
                point->now = pose->placed[character->cloths[i].points[k].bone].rotation;
}

void swing_rest(const Swing *swing, const Clip *clip, Pose *pose, Pose *work, SwingState *state)
{
    int64_t step = state->step;
    state->step = step - STEPS_TO_REST;
    settle(swing, clip, pose, work, state);
    pose_copy(&swing->character, work, pose);
    state->step = step;
}

void swing_dress(const Swing *swing, const Clip *clip, const Undressed *from, const Pose *now, const Pose *before, float apart, Pose *work,
    SwingState *state)
{
    const Character *character = &swing->character;
    state->step = from->state->step - STEPS_TO_REST;
    settle(swing, clip, now, work, state);
    pose_copy(character, now, work);
    const bool *loose = loose_in(swing, clip);
    SwingPoint *next = state->points;
    for (uint32_t i = 0; i < character->cloth_count; i++)
        for (uint32_t k = 0; k < character->cloths[i].head->points; k++, next++, loose++) {
            const ClothPoint *point = &character->cloths[i].points[k];
            const SwingPoint *same = same_point(from, point);
            int32_t bone = from->alike->bones[point->bone];
            next->speed = same ? same->speed : scaled(from_to(place_of_point(before, point), place_of_point(now, point)), 1 / apart);
            if (*loose)
                work->placed[point->bone].rotation = bone < 0 ? next->now : from->seen->placed[bone].rotation;
        }
    pose_place(character, work);
    swing_let_go(swing, clip, work, state);
    take_up_in(swing, clip, now, work, state);
}

// ---- A step ----

// Of a movement further than what is felt, the share that is not.
static float not_felt(float far, float most)
{
    most *= kGameSteps * kStep;
    return far > most ? 1 - most / far : 0;
}

// Has everything go along with so much of her movement as is not felt.
static void go_along(const Swing *swing, const Pose *pose, SwingState *state)
{
    const Character *character = &swing->character;
    const Felt *felt = character->felt;
    if (felt->bone == NO_BONE)
        return;
    Vector at = place_of_bone(pose, (int32_t)felt->bone), way = from_to(state->felt_at, at);
    Quaternion turn = turn_of_bone(character, pose, (int32_t)felt->bone), by = both(turn, back(state->felt_turn));
    float angle = 2 * atan2f(length_of((Vector){by.x, by.y, by.z}), fabsf(by.w));
    way = scaled(way, not_felt(length_of(way), felt->way));
    by = share_of_turn(by, not_felt(angle, felt->turn));
    Vector from = state->felt_at, to = sum(from, way);
    for (uint32_t i = 0; i < swing->points; i++) {
        SwingPoint *point = &state->points[i];
        point->at = sum(to, turned(by, from_to(from, point->at)));
        point->posed = sum(to, turned(by, from_to(from, point->posed)));
        point->speed = turned(by, point->speed);
        point->hung = both(by, point->hung);
    }
    state->felt_at = at;
    state->felt_turn = turn;
}

// Moves what hangs from this first point on for a step, as if nothing held it.
static void set_out(const Swing *swing, const Cloth *cloth, uint32_t first, const Pose *pose, SwingPoint *points, SwingLine *lines)
{
    const ClothHead *head = cloth->head;
    Vector root = points[first].posed, way = from_to(root, place_of_point(pose, &cloth->points[first]));
    Quaternion hung = turn_of_bone(&swing->character, pose, hangs_on(&swing->character, cloth, first));
    Quaternion turn = share_of_turn(both(hung, back(points[first].hung)), head->turning);
    way = (Vector){way.x * head->sideways, way.y * head->up, way.z * head->sideways};
    points[first].hung = hung;
    for (uint32_t i = first; i < head->points; i++) {
        const ClothPoint *point = &cloth->points[i];
        if (first_of(cloth, i) != first)
            continue;
        SwingPoint *now = &points[i];
        SwingLine *line = &lines[i];
        Vector posed = place_of_point(pose, point), was = now->posed;
        if (i != first) {
            Vector way_there = from_to(points[point->hangs_from].posed, posed);
            line->length = length_of(way_there);
            line->direction = direction_of(way_there, (Vector){0, -1, 0});
        }
        now->posed = posed;
        if (!line->free) {
            now->at = posed;
            now->speed = (Vector){};
            continue;
        }
        Vector goes = from_to(now->at, sum(sum(root, way), turned(turn, from_to(root, now->at))));
        now->at = line->began = sum(now->at, goes);
        now->speed = turned(turn, now->speed);
        Vector with_her = scaled(from_to(sum(was, goes), posed), point->follows / kStep);
        float left = powf(1 - point->slowing, kGameSteps * kStep);
        now->speed = sum(with_her, scaled(from_to(with_her, now->speed), left));
        now->speed.y -= kGravity * head->weight * point->drop * kStep;
        now->at = sum(now->at, scaled(now->speed, kStep));
    }
}

// Moves the two ends of a line so much of the way to where, seen from the first, the second is wanted. The share is one of the
// game's: it makes a spring that would go that far in one of its steps, and acts as softly in ours.
static void pull(SwingPoint *a, SwingPoint *b, float light_a, float light_b, Vector wanted, float share)
{
    float steps = kGameSteps * kStep, strength = share / (1 - share) * steps * steps / ROUNDS;
    Vector by = scaled(from_to(from_to(a->at, b->at), wanted), strength / (1 + strength) / (light_a + light_b));
    a->at = sum(a->at, scaled(by, -light_a));
    b->at = sum(b->at, scaled(by, light_b));
}

static void hold(const Cloth *cloth, uint32_t number, const Pose *pose, SwingPoint *points, const SwingLine *lines)
{
    const ClothPoint *point = &cloth->points[number];
    uint32_t from = (uint32_t)point->hangs_from;
    const SwingLine *line = &lines[number], *before = &lines[from];
    SwingPoint *a = &points[from], *b = &points[number];
    float light_a = before->lightness, light_b = line->lightness;

    pull(a, b, light_a, light_b, scaled(line->direction, line->length), point->to_pose);
    Vector straight = line->direction;
    if (before->free) {
        Vector now = direction_of(from_to(points[cloth->points[from].hangs_from].at, a->at), before->direction);
        straight = turned(turn_between(before->direction, now), straight);
    }
    pull(a, b, light_a, light_b, scaled(straight, line->length), point->straight);

    Vector apart = from_to(a->at, b->at);
    Vector facing = from_to(moved(&pose->places[cloth->points[from].bone], (Vector){}),
        moved(&pose->places[cloth->points[from].bone], cloth->points[from].facing));
    Vector side = direction_of(cross(line->direction, facing), (Vector){});
    pull(a, b, light_a, light_b, sum(apart, scaled(side, -along(apart, side))), point->flat);

    Vector now = direction_of(from_to(a->at, b->at), line->direction);
    float straight_on = along(now, line->direction);
    if (straight_on < cosf(point->furthest)) {
        Vector off = direction_of(sum(now, scaled(line->direction, -straight_on)), any_across(line->direction));
        Vector most = sum(scaled(line->direction, cosf(point->furthest)), scaled(off, sinf(point->furthest)));
        pull(a, b, light_a, light_b, scaled(most, line->length), point->turn_back);
    }

    apart = from_to(a->at, b->at);
    float missing = (line->length - length_of(apart)) / (light_a + light_b);
    apart = direction_of(apart, line->direction);
    a->at = sum(a->at, scaled(apart, -light_a * missing));
    b->at = sum(b->at, scaled(apart, light_b * missing));
}

// Two points stay as far apart as the clip has them, whichever way that is.
static void tie(const ClothSpring *spring, SwingPoint *points, const SwingLine *lines)
{
    SwingPoint *a = &points[spring->a], *b = &points[spring->b];
    if (!lines[spring->a].free && !lines[spring->b].free)
        return;
    Vector posed = from_to(a->posed, b->posed), apart = from_to(a->at, b->at);
    float far = length_of(posed);
    pull(a, b, lines[spring->a].lightness, lines[spring->b].lightness, scaled(direction_of(apart, direction_of(posed, (Vector){1, 0, 0})), far),
        length_of(apart) > far ? spring->stretched : spring->squeezed);
}

static void keep_out(const ClothBody *body, const Pose *pose, float radius, Vector *at)
{
    Vector a = moved(&pose->places[body->bone], body->a), axis = from_to(a, moved(&pose->places[body->bone], body->b));
    float square = along(axis, axis), share = square > 1e-12f ? between(0, along(from_to(a, *at), axis) / square, 1) : 0;
    Vector off = from_to(sum(a, scaled(axis, share)), *at);
    float missing = radius + body->radius_a + (body->radius_b - body->radius_a) * share - length_of(off);
    if (missing > 0)
        *at = sum(*at, scaled(direction_of(off, (Vector){0, 0, 1}), missing));
}

// Turns each bone that swings so that it lies along its line.
static void lay_on(const Swing *swing, const Cloth *cloth, const bool *loose, const int32_t *along, SwingPoint *points,
    const SwingLine *lines, Pose *pose)
{
    const Character *character = &swing->character;
    for (uint32_t i = 0; i < cloth->head->points; i++) {
        if (!loose[i])
            continue;
        uint32_t bone = cloth->points[i].bone;
        Vector line = direction_of(from_to(points[i].at, points[along[i]].at), lines[along[i]].direction);
        Quaternion posed = points[i].now;  // as the clip turns it on the stage: kept there by swing_cloth
        Quaternion on = turn_of_bone(character, pose, character->bones[bone].parent);
        pose->placed[bone].rotation = whole(both(back(on), both(turn_between(lines[along[i]].direction, line), posed)));
        points[i].now = pose->placed[bone].rotation;
    }
}

static void swing_cloth(const Swing *swing, const Cloth *cloth, const bool *loose, const int32_t *along, SwingLine *lines, Pose *pose,
    SwingPoint *points)
{
    uint32_t count = cloth->head->points;
    bool any = false;
    for (uint32_t i = 0; i < count; i++) {
        int32_t from = cloth->points[i].hangs_from;
        bool free = from >= 0 && loose[from];
        any = any || free;
        lines[i] = (SwingLine){.free = free, .lightness = free ? 1 / cloth->points[i].mass : 0};
    }
    if (!any)
        return;
    for (uint32_t i = 0; i < count; i++)
        if (cloth->points[i].hangs_from < 0)
            set_out(swing, cloth, i, pose, points, lines);
    for (int round = 0; round < ROUNDS; round++) {
        for (uint32_t i = 0; i < cloth->head->springs; i++)
            tie(&cloth->springs[i], points, lines);
        for (uint32_t i = 0; i < count; i++) {
            if (!lines[i].free)
                continue;
            hold(cloth, i, pose, points, lines);
            for (uint32_t k = 0; k < cloth->head->bodies; k++)
                keep_out(&cloth->bodies[k], pose, cloth->points[i].radius, &points[i].at);
        }
    }
    for (uint32_t i = 0; i < count; i++) {
        if (!lines[i].free)
            continue;
        // Nothing stretches: whatever has pulled at it, each line ends as long as it is.
        Vector from = points[cloth->points[i].hangs_from].at;
        points[i].at = sum(from, scaled(direction_of(from_to(from, points[i].at), lines[i].direction), lines[i].length));
        points[i].speed = scaled(from_to(lines[i].began, points[i].at), 1 / kStep);
    }
    for (uint32_t i = 0; i < count; i++)
        if (loose[i]) {
            points[i].before = points[i].now;
            points[i].now = turn_of_bone(&swing->character, pose, (int32_t)cloth->points[i].bone);
        }
    lay_on(swing, cloth, loose, along, points, lines, pose);
    pose_place(&swing->character, pose);
}

void swing_step(const Swing *swing, const Clip *clip, Pose *pose, SwingState *state)
{
    const Character *character = &swing->character;
    const bool *loose = loose_in(swing, clip);
    sway(swing, clip, state->step + 1, pose);
    go_along(swing, pose, state);
    uint32_t first = 0;
    for (uint32_t i = 0; i < character->cloth_count; i++) {
        swing_cloth(swing, &character->cloths[i], &loose[first], &swing->along[first], &swing->lines[first], pose, &state->points[first]);
        first += character->cloths[i].head->points;
    }
    state->step++;
}

void swing_show(const Swing *swing, const Clip *clip, const SwingState *state, int64_t time, Pose *pose)
{
    const Character *character = &swing->character;
    const bool *loose = loose_in(swing, clip);
    float share = fminf((float)(time - state->step * SWING_STEP) / SWING_STEP, 1);
    const SwingPoint *now = state->points;
    for (uint32_t i = 0; i < character->cloth_count; i++)
        for (uint32_t k = 0; k < character->cloths[i].head->points; k++, now++, loose++)
            if (*loose)
                pose->placed[character->cloths[i].points[k].bone].rotation =
                    whole(both(share_of_turn(both(now->now, back(now->before)), share), now->before));
    pose_place(character, pose);
}

void swing_hand_over(const Swing *swing, const Clip *from, const Clip *to, const Pose *seen, Pose *pose)
{
    const Character *character = &swing->character;
    const bool *before = loose_in(swing, from), *after = loose_in(swing, to);
    for (uint32_t i = 0; i < character->cloth_count; i++)
        for (uint32_t k = 0; k < character->cloths[i].head->points; k++, before++, after++) {
            uint32_t bone = character->cloths[i].points[k].bone;
            if (*before && !*after)
                pose->placed[bone].rotation = seen->placed[bone].rotation;
        }
}

bool swing_hands_over(const Swing *swing, const Clip *from, const Clip *to, const Alike *alike)
{
    const Character *character = &swing->character;
    const bool *before = loose_in(swing, from), *after = loose_in(swing, to);
    for (uint32_t i = 0; i < character->cloth_count; i++)
        for (uint32_t k = 0; k < character->cloths[i].head->points; k++, before++, after++)
            if (*before && !*after && alike->bones[character->cloths[i].points[k].bone] < 0)
                return true;
    return false;
}

void swing_handed_over(const Swing *swing, const Clip *from, const Clip *to, bool *bones)
{
    const Character *character = &swing->character;
    const bool *before = loose_in(swing, from), *after = loose_in(swing, to);
    for (uint32_t i = 0; i < character->cloth_count; i++)
        for (uint32_t k = 0; k < character->cloths[i].head->points; k++, before++, after++)
            if (*before && !*after)
                bones[character->cloths[i].points[k].bone] = true;
}

static void report_bones(const Swing *swing, const bool *loose, bool which, FILE *out)
{
    const Character *character = &swing->character;
    const char *between = "";
    const int32_t *along = swing->along;
    fprintf(out, "%s: ", which ? "swings" : "keyed");
    for (uint32_t i = 0; i < character->cloth_count; i++)
        for (uint32_t k = 0; k < character->cloths[i].head->points; k++, loose++, along++)
            if (*along >= 0 && *loose == which) {
                fprintf(out, "%s%s", between, character->bones[character->cloths[i].points[k].bone].name.text);
                between = ", ";
            }
    fputc('\n', out);
}

void swing_report(const Swing *swing, const Clip *clip, const Pose *pose, FILE *out)
{
    const Character *character = &swing->character;
    report_bones(swing, loose_in(swing, clip), false, out);
    report_bones(swing, loose_in(swing, clip), true, out);
    for (uint32_t i = 0; i < character->cloth_count; i++)
        for (uint32_t k = 0; k < character->cloths[i].head->points; k++) {
            const ClothPoint *point = &character->cloths[i].points[k];
            Vector at = place_of_point(pose, point);
            if (point->is_end)
                fprintf(out, "end of %s: %.4f %.4f %.4f\n", character->bones[point->bone].name.text, at.x, at.y, at.z);
        }
}
