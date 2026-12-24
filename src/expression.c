#include "expression.h"

#include <stdlib.h>
#include <string.h>

static const float kComes = 0.2f;  // seconds that it takes to come or to go
static const float kAlike = 0.1f;  // of 1: with no shape further off, a face is the same

bool expression_create(const Character *character, Expression *expression)
{
    size_t things = (size_t)character->bone_count + character->shape_count;
    *expression = (Expression){
        .share = calloc(things, sizeof *expression->share),
        .share_before = calloc(things, sizeof *expression->share_before),
    };
    if (expression->share && expression->share_before && pose_create(character, &expression->worn) &&
        pose_create(character, &expression->shut) && pose_create(character, &expression->before))
        return true;
    expression_free(expression);
    return false;
}

void expression_free(Expression *expression)
{
    free(expression->share);
    free(expression->share_before);
    pose_free(&expression->worn);
    pose_free(&expression->shut);
    pose_free(&expression->before);
    *expression = (Expression){};
}

static float mixed(float a, float b, float share) { return a + (b - a) * share; }

static float softly(float share)  // from 0 to 1, without a corner at either end
{
    share = fminf(fmaxf(share, 0), 1);
    return share * share * (3 - 2 * share);
}

static Vector mixed_vectors(Vector a, Vector b, float share) { return sum(a, scaled(from_to(a, b), share)); }

static Placement mixed_placements(const Placement *a, const Placement *b, float share)
{
    Quaternion p = a->rotation, q = b->rotation;
    float sign = p.x * q.x + p.y * q.y + p.z * q.z + p.w * q.w < 0 ? -1 : 1;
    q = (Quaternion){mixed(p.x, sign * q.x, share), mixed(p.y, sign * q.y, share), mixed(p.z, sign * q.z, share),
        mixed(p.w, sign * q.w, share)};
    return (Placement){
        .position = mixed_vectors(a->position, b->position, share),
        .rotation = whole(q),
        .scale = mixed_vectors(a->scale, b->scale, share),
    };
}

// The clip that an expression comes by: one that ends, and is followed by it.
static const Clip *coming_of(const Character *character, const Clip *clip)
{
    for (uint32_t i = 0; clip && i < character->clip_count; i++) {
        const Clip *one = &character->clips[i];
        if (one->head->use == CLIP_EXPRESSION && !one->head->goes_round && clip_can_be_played(one) && clip_after(character, one) == clip)
            return one;
    }
    return nullptr;
}

// The clip that an expression goes by: the one after it, if that ends, and if the expression has one to come by as well: three parts, as a mood has them. Of any
// other the clip after it is the same face as it blinks.
static const Clip *going_of(const Character *character, const Clip *clip)
{
    bool has_three = clip && clip->head->use == CLIP_EXPRESSION && clip->head->goes_round && coming_of(character, clip);
    const Clip *next = has_three ? clip_after(character, clip) : nullptr;
    return next && next->head->use == CLIP_EXPRESSION && !next->head->goes_round ? next : nullptr;
}

// The track by which a clip moves a shape; null if it does not, or if there is no clip.
static const Track *track_of(const Clip *clip, uint32_t shape)
{
    for (uint32_t i = 0; clip && i < clip->track_count; i++)
        if (clip->tracks[i].head->moves == TRACK_SHAPE && clip->tracks[i].head->target == shape)
            return &clip->tracks[i];
    return nullptr;
}

static float shape_at(const Track *track, const Clip *clip, int64_t microseconds)  // as the game holds them
{
    float value;
    track_take(track, clip_moment(clip, microseconds).seconds * clip->head->rate, &value);
    return fminf(fmaxf(value, 0), 1);
}

// How much of a shape is seen, at the time that was worked out last.
static float seen(const Character *character, const Expression *expression, const Pose *pose, uint32_t shape)
{
    return mixed(pose->shapes[shape], expression->worn.shapes[shape], expression->share[character->bone_count + shape]);
}

// Whether, in the shapes that a clip moves, their face is seen as that clip has it at a time.
static bool is_seen_as(const Character *character, const Clip *way, int64_t at, const Pose *pose, const Expression *expression)
{
    for (uint32_t i = 0; i < way->track_count; i++) {
        const Track *track = &way->tracks[i];
        if (track->head->moves == TRACK_SHAPE && fabsf(seen(character, expression, pose, track->head->target) - shape_at(track, way, at)) > kAlike)
            return false;
    }
    return true;
}

// Whether, in the shapes that a clip moves, their face will be as that clip begins once an expression has come: that leaves what it does not move to their own clip.
static bool will_be_as(const Clip *way, const Clip *comes, const Pose *pose)
{
    for (uint32_t i = 0; i < way->track_count; i++) {
        const Track *track = &way->tracks[i];
        if (track->head->moves != TRACK_SHAPE)
            continue;
        const Track *taken = track_of(comes, track->head->target);
        float then = taken ? shape_at(taken, comes, 0) : pose->shapes[track->head->target];
        if (fabsf(then - shape_at(track, way, 0)) > kAlike)
            return false;
    }
    return true;
}

// The clip by which their face leaves as an expression comes, or as none does: the one that some expression goes by, if their face is seen just as it begins,
// whoever has it so. None if their face would be the same again afterwards.
static const Clip *way_out(const Character *character, const Clip *comes, const Pose *pose, const Expression *expression)
{
    for (uint32_t i = 0; i < character->clip_count; i++) {
        const Clip *way = going_of(character, &character->clips[i]);
        if (way && is_seen_as(character, way, 0, pose, expression))
            return will_be_as(way, comes, pose) ? nullptr : way;
    }
    return nullptr;
}

// The moment at which the eyes are shut furthest in the clip by which it blinks.
static Moment shut_in(const Clip *clip)
{
    for (uint32_t i = 0; i < clip->track_count; i++) {
        const Track *track = &clip->tracks[i];
        uint32_t most = 0;
        if (track->head->moves != TRACK_BLINK)
            continue;
        for (uint32_t k = 1; k < track->head->keys; k++)
            if (track->keys[k] > track->keys[most])
                most = k;
        return (Moment){.clip = clip, .seconds = most / (double)clip->head->rate, .round = 1};
    }
    return (Moment){};
}

// What it makes of them at that time, if their own clip has their eyes shut so far, and how much of it there is.
static void work_out(const Character *character, int64_t time, float blink, Expression *expression)
{
    const Clip *clip = expression->clip;
    uint32_t bones = character->bone_count, things = bones + character->shape_count;
    // Where the one before goes by a clip, all of the face takes as long as that; and what that clip moves gives way only in the last of it.
    const Clip *goes_by = expression->goes_by;
    float seconds = (float)(time - expression->since) / 1e6f, going = goes_by ? (float)clip_length(goes_by) / 1e6f : 0;
    float come = softly(seconds / fmaxf(kComes, going)), late = softly((seconds - fmaxf(going - kComes, 0)) / kComes);
    const Clip *blinking = clip && !going_of(character, clip) ? clip_after(character, clip) : nullptr;
    Moment shut = blinking && blink > 0 ? shut_in(blinking) : (Moment){};

    Moment now = clip_moment(clip, time - expression->since);
    pose_take(character, &now, &expression->worn);
    if (expression->comes_by && time - expression->since < clip_length(expression->comes_by)) {
        Moment coming = clip_moment(expression->comes_by, time - expression->since);
        pose_take_shapes(&coming, &expression->worn);
    }
    if (shut.clip)
        pose_take(character, &shut, &expression->shut);
    for (uint32_t i = 0; i < things; i++)
        expression->share[i] = mixed(expression->share_before[i], 0, come);
    for (uint32_t i = 0; clip && i < clip->track_count; i++) {
        const TrackHead *track = clip->tracks[i].head;
        if (track->moves <= TRACK_SHAPE) {
            uint32_t thing = track->moves == TRACK_SHAPE ? bones + track->target : track->target;
            expression->share[thing] = mixed(expression->share_before[thing], 1, come);
        }
    }
    // Where there was something of the one before, it passes into this one; what this one does not move fades as it was.
    for (uint32_t i = 0; i < bones; i++) {
        Placement *worn = &expression->worn.placed[i];
        if (shut.clip)
            *worn = mixed_placements(worn, &expression->shut.placed[i], blink);
        if (expression->share_before[i] > 0)
            *worn = mixed_placements(&expression->before.placed[i], worn, expression->share[i] >= expression->share_before[i] ? come : 0);
    }
    for (uint32_t i = 0; i < character->shape_count; i++) {
        float *worn = &expression->worn.shapes[i];
        const Track *leaves = track_of(goes_by, i);
        if (shut.clip)
            *worn = mixed(*worn, expression->shut.shapes[i], blink);
        if (leaves) {
            // As that clip has it. What there was more or less of than it begins with is gone as soon as any face comes.
            float more = expression->before.shapes[i] - shape_at(leaves, goes_by, 0);
            float left = fminf(fmaxf(shape_at(leaves, goes_by, time - expression->since) + more * (1 - softly(seconds / kComes)), 0), 1);
            bool taken = track_of(clip, i);
            *worn = taken ? mixed(left, *worn, late) : left;
            expression->share[bones + i] = taken ? 1 : 1 - late;
        } else if (expression->share_before[bones + i] > 0)
            *worn = mixed(expression->before.shapes[i], *worn, expression->share[bones + i] >= expression->share_before[bones + i] ? come : 0);
    }
}

void expression_choose(const Character *character, const Clip *clip, int64_t time, const Pose *pose, Expression *expression)
{
    work_out(character, time, pose->blink, expression);
    pose_copy(character, &expression->worn, &expression->before);
    memcpy(expression->share_before, expression->share,
        ((size_t)character->bone_count + character->shape_count) * sizeof *expression->share);
    // What leaves by a clip sets out from how it is seen now, whatever part of that the expression had.
    expression->goes_by = way_out(character, clip, pose, expression);
    for (uint32_t i = 0; i < character->shape_count; i++)
        if (track_of(expression->goes_by, i))
            expression->before.shapes[i] = seen(character, expression, pose, i);
    // It comes by its clip unless their face is already as that one ends.
    expression->comes_by = coming_of(character, clip);
    if (expression->comes_by && is_seen_as(character, expression->comes_by, clip_length(expression->comes_by), pose, expression))
        expression->comes_by = nullptr;
    expression->clip = clip;
    expression->since = time;
}

void expression_begin(const Character *character, const Clip *clip, int64_t since, Expression *expression)
{
    memset(expression->share_before, 0, ((size_t)character->bone_count + character->shape_count) * sizeof *expression->share_before);
    expression->clip = clip;
    expression->comes_by = coming_of(character, clip);
    expression->goes_by = nullptr;
    expression->since = since;
}

int64_t expression_ends(const Expression *expression)
{
    bool ends = expression->clip && !expression->clip->head->goes_round;
    return ends ? expression->since + clip_length(expression->clip) : INT64_MAX;
}

void expression_lay(const Character *character, int64_t time, Expression *expression, Pose *pose)
{
    work_out(character, time, pose->blink, expression);
    for (uint32_t i = 0; i < character->bone_count; i++)
        if (expression->share[i] > 0)
            pose->placed[i] = mixed_placements(&pose->placed[i], &expression->worn.placed[i], expression->share[i]);
    for (uint32_t i = 0; i < character->shape_count; i++)
        pose->shapes[i] = mixed(pose->shapes[i], expression->worn.shapes[i], expression->share[character->bone_count + i]);
}
