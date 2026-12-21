#include "expression.h"

#include <stdlib.h>
#include <string.h>

static const float kComes = 0.2f;  // seconds that it takes to come or to go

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
    float come = fminf((float)(time - expression->since) / 1e6f / kComes, 1);
    come = come * come * (3 - 2 * come);
    const Clip *blinking = clip ? clip_after(character, clip) : nullptr;
    Moment shut = blinking && blink > 0 ? shut_in(blinking) : (Moment){};

    Moment now = clip_moment(clip, time - expression->since);
    pose_take(character, &now, &expression->worn);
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
        if (shut.clip)
            *worn = mixed(*worn, expression->shut.shapes[i], blink);
        if (expression->share_before[bones + i] > 0)
            *worn = mixed(expression->before.shapes[i], *worn, expression->share[bones + i] >= expression->share_before[bones + i] ? come : 0);
    }
}

void expression_choose(const Character *character, const Clip *clip, int64_t time, float blink, Expression *expression)
{
    work_out(character, time, blink, expression);
    pose_copy(character, &expression->worn, &expression->before);
    memcpy(expression->share_before, expression->share,
        ((size_t)character->bone_count + character->shape_count) * sizeof *expression->share);
    expression->clip = clip;
    expression->since = time;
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

void expression_dress(const Alike *alike, const Expression *expression, Expression *to)
{
    uint32_t bones = alike->to->bone_count, bones_before = alike->from->bone_count;
    to->clip = alike_clip(alike->from, alike->to, expression->clip);
    to->since = expression->since;
    for (uint32_t i = 0; i < bones; i++) {
        int32_t same = alike->bones[i];
        to->share_before[i] = same < 0 ? 0 : expression->share_before[same];
        to->before.placed[i] = same < 0 ? alike->to->bones[i].built : expression->before.placed[same];
    }
    for (uint32_t i = 0; i < alike->to->shape_count; i++) {
        int32_t same = alike->shapes[i];
        to->share_before[bones + i] = same < 0 ? 0 : expression->share_before[bones_before + (uint32_t)same];
        to->before.shapes[i] = same < 0 ? 0 : expression->before.shapes[same];
    }
}
