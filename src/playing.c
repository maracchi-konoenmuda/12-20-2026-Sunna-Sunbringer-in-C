#include "playing.h"

static const int64_t kNear = 4000;  // microseconds by which it is found out how fast something goes

bool playing_create(const Character *character, Playing *playing)
{
    *playing = (Playing){.character = character};
    if (pose_create(character, &playing->now) && pose_create(character, &playing->near) && pose_create(character, &playing->next) &&
        pose_create(character, &playing->after) && passage_create(character, &playing->passage) &&
        expression_create(character, &playing->expression)) {
        playing->clip = clip_find(character, CLIP_STAND, 0);
        return true;
    }
    playing_free(playing);
    return false;
}

void playing_free(Playing *playing)
{
    expression_free(&playing->expression);
    passage_free(&playing->passage);
    pose_free(&playing->now);
    pose_free(&playing->near);
    pose_free(&playing->next);
    pose_free(&playing->after);
    *playing = (Playing){};
}

Moment playing_moment(const Playing *playing) { return clip_moment(playing->clip, playing->time - playing->began); }

// How the clip, or the passage to it, has them at a time since it was picked: neither turned the way they face, nor with an expression.
static void take_clip(const Playing *playing, int64_t time, Pose *pose)
{
    if (time < playing->began) {
        passage_take(playing->character, &playing->passage, (float)(time - playing->picked) / 1e6f, pose);
        return;
    }
    Moment moment = clip_moment(playing->clip, time - playing->began);
    pose_take(playing->character, &moment, pose);
}

// Begins a clip, with the passage to it, facing that way.
static void begin(Playing *playing, const Clip *clip, float facing)
{
    const Character *character = playing->character;
    int64_t since = playing->time - playing->picked, back = since < kNear ? since : kNear;
    take_clip(playing, playing->time, &playing->now);
    take_clip(playing, playing->time - back, &playing->near);

    // Both as seen by who faces that way and has not turned within the clip yet.
    float turn = playing->facing - facing;
    pose_turn(character, turn, &playing->now);
    pose_turn(character, turn, &playing->near);
    pose_take(character, &(Moment){.clip = clip, .round = 1}, &playing->next);
    Moment later = clip_moment(clip, kNear);
    pose_take(character, &later, &playing->after);
    passage_lay(character, (Going){&playing->now, &playing->near, (float)back / 1e6f},
        (Going){&playing->next, &playing->after, (float)later.seconds}, &playing->passage);

    playing->clip = clip;
    playing->facing = facing;
    playing->picked = playing->time;
    playing->began = playing->time + llroundf(playing->passage.seconds * 1e6f);
}

// Which way they face once the turn within their clip is done with, as far as it has come.
static float facing_now(Playing *playing)
{
    take_clip(playing, playing->time, &playing->now);
    return playing->facing + playing->now.turn;
}

// What comes after their clip; null if there is nothing, and they stay as they are at its end.
static const Clip *next_of(const Playing *playing)
{
    const Clip *next = clip_after(playing->character, playing->clip);
    return next ? next : clip_find(playing->character, CLIP_STAND, 0);
}

// When the clip is over, if it is not left before; INT64_MAX if it goes on and on.
static int64_t clip_ends(const Playing *playing)
{
    const Clip *clip = playing->clip;
    if (!clip || (clip->head->goes_round && !playing->leaves) || !next_of(playing))
        return INT64_MAX;
    int64_t first_round = playing->began + clip_length(clip);
    return first_round > playing->time ? first_round : playing->time;
}

static void go_on(Playing *playing)
{
    const Clip *next = next_of(playing);
    playing->leaves = next->head->goes_round && clip_after(playing->character, next) && !playing->held;
    begin(playing, next, facing_now(playing));
}

void playing_wait(Playing *playing, int64_t microseconds)
{
    int64_t until = playing->time + microseconds;
    for (;;) {
        int64_t clip = clip_ends(playing), expression = expression_ends(&playing->expression);
        int64_t next = clip < expression ? clip : expression;
        if (next > until)
            break;
        playing->time = next;
        if (next == expression)
            playing_wear(playing, nullptr);
        else
            go_on(playing);
    }
    playing->time = until;
}

void playing_pick(Playing *playing, const Clip *clip, bool held)
{
    if (!clip || !clip_can_be_played(clip))
        return;
    if (clip->head->use == CLIP_EXPRESSION) {
        playing_wear(playing, playing->expression.clip == clip ? nullptr : clip);
        return;
    }
    playing->held = held && !clip->head->goes_round;
    playing->leaves = false;
    begin(playing, clip, facing_now(playing));
}

void playing_let_go(Playing *playing)
{
    if (!playing->held)
        return;
    playing->held = false;
    playing->leaves = playing->clip->head->goes_round && clip_after(playing->character, playing->clip);
}

// What ends a gesture that has begun: the last of what is to follow; null if nothing is.
static const Clip *end_of(const Playing *playing)
{
    const Clip *end = nullptr;
    for (const Clip *clip = playing->clip; clip && (clip = clip_after(playing->character, clip));)
        if (!clip->head->goes_round)
            end = clip;
    return end;
}

void playing_stand(Playing *playing)
{
    const Clip *stand = clip_find(playing->character, CLIP_STAND, 0), *end = end_of(playing);
    if (!stand || (playing->clip == stand && !playing->facing))  // who stands already goes on as they are
        return;
    playing->held = playing->leaves = false;
    begin(playing, end ? end : stand, end ? facing_now(playing) : 0);
}

void playing_wear(Playing *playing, const Clip *expression)
{
    take_clip(playing, playing->time, &playing->now);
    expression_choose(playing->character, expression, playing->time, playing->now.blink, &playing->expression);
}

void playing_take(Playing *playing, Pose *pose)
{
    take_clip(playing, playing->time, pose);
    expression_lay(playing->character, playing->time, &playing->expression, pose);
    pose_turn(playing->character, playing->facing, pose);
    pose_place(playing->character, pose);
}
