#include "playing.h"

#include <stddef.h>
#include <stdlib.h>
#include <string.h>

// After so many steps all that swings has settled, whatever was before.
enum { STEPS_TO_SETTLE = 10 * 1000000 / SWING_STEP };

// So often they go over into another clip within one step, and no more. It is far more than anybody needs; but whatever their data may
// say, the step ends.
enum { MOST_CROSSINGS = 16 };

static const float kUnderWay = 300000;  // microseconds until it shows in full that they are under way, or no longer
static const int64_t kNear = 4000;  // microseconds by which it is found out how fast something goes

Moment playing_moment(const Playing *playing)
{
    return playing->is_driven ? playing->driven : clip_moment(playing->clip, playing->time - playing->began);
}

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

static Vector over(Spot spot) { return (Vector){spot.x, 0, spot.z}; }

static void set_down(const Playing *playing, Pose *pose)
{
    pose_turn(playing->character, playing->spot.turned, pose);
    pose_shift(playing->character, over(playing->spot), pose);
}

// The same on the stage, the way they face; what swings is still where the clip has it.
static void stand_there(Playing *playing, int64_t time, Pose *pose)
{
    if (playing->is_driven) {
        driving_take(&playing->driving, playing->drives, 0, pose);
    } else {
        take_clip(playing, time, pose);
        set_down(playing, pose);
    }
    gaze_lay(playing->character, &playing->gaze, time, over(playing->is_driven ? playing->drives->spot : playing->spot), pose, nullptr);
    pose_place(playing->character, pose);
}

// ---- Driven ----

// How they are now, or were so many microseconds before, as seen from where they stand and the way they face.
static void take_own(Playing *playing, int64_t ago, Pose *pose)
{
    if (!playing->is_driven) {
        take_clip(playing, playing->time - ago, pose);
        return;
    }
    driving_take(&playing->driving, playing->shown, (float)ago / 1e6f, pose);
    pose_shift(playing->character, (Vector){-playing->spot.x, 0, -playing->spot.z}, pose);
    pose_turn(playing->character, -playing->spot.turned, pose);
}

// They are driven for so many seconds. What hangs on them is let go of before they go over into another clip, and taken up after, unless
// that is only to be seen.
static void drive(Playing *playing, DrivingState *state, float seconds, bool to_be_seen)
{
    Driving *driving = &playing->driving;
    const Swing *swing = &playing->swing;
    float due;
    for (int i = 0; i < MOST_CROSSINGS && (due = driving_due_in(driving, state)) < seconds; i++) {
        if (due > 0)
            driving_pass(driving, due, state);
        seconds -= due;
        const Clip *before = driving_clip(driving, state);
        driving_take(driving, state, 0, &playing->seen);
        pose_place(playing->character, &playing->seen);
        swing_show(swing, before, playing->swung, playing->swung->step * SWING_STEP, &playing->seen);
        if (!to_be_seen)
            swing_let_go(swing, before, &playing->seen, playing->swung);
        driving_cross(driving, swing, &playing->seen, state);
        if (to_be_seen)
            continue;
        playing->clip = driving_clip(driving, state);
        stand_there(playing, 0, &playing->seen);
        swing_take_up(swing, playing->clip, &playing->seen, playing->swung);
    }
    driving_pass(driving, seconds, state);
}

// Works out how they are driven between the last step and now.
static void show_driven(Playing *playing)
{
    size_t size = driving_state_size(playing->character);
    memcpy(playing->shown, playing->drives, size);
    int64_t since = playing->time - playing->swung->step * SWING_STEP;
    if (since > 0)
        drive(playing, playing->shown, (float)since / 1e6f, true);
    playing->spot = playing->shown->spot;
    playing->driven = driving_moment(&playing->driving, playing->shown);
    for (int side = 0; side < 2; side++)
        playing->down[side] = driving_has_down(&playing->driving, playing->shown, side);
    playing->cut_short = driving_is_cut_short(playing->shown);
}

// They leave the clip they are in.
static void note_left(Playing *playing)
{
    memmove(playing->left + 1, playing->left, sizeof playing->left - sizeof *playing->left);
    Left left = {.moment = playing_moment(playing)};
    if (!playing->is_driven && playing->time < playing->began) {
        left.into = (float)(playing->time - playing->picked) / 1e6f;
        left.passage = (float)(playing->began - playing->picked) / 1e6f;
    }
    left.driven = playing->is_driven;
    if (left.driven)
        memcpy(playing->was_driven, playing->shown, sizeof playing->was_driven);
    playing->left[0] = left;
}

// What hangs on them is let go of as they leave the clip they are in for another, and all of them is handed over: now has them as they were just now,
// near as they were so many seconds before, which this gives.
static float leave_for(Playing *playing, const Clip *next)
{
    const Swing *swing = &playing->swing;
    note_left(playing);
    stand_there(playing, playing->time, &playing->seen);
    swing_show(swing, playing->clip, playing->swung, playing->time, &playing->seen);
    swing_let_go(swing, playing->clip, &playing->seen, playing->swung);
    int64_t since = playing->time - playing->picked, earlier = since < kNear ? since : kNear;
    take_own(playing, 0, &playing->now);
    take_own(playing, earlier, &playing->near);
    swing_hand_over(swing, playing->clip, next, &playing->seen, &playing->now);
    swing_hand_over(swing, playing->clip, next, &playing->seen, &playing->near);
    return (float)earlier / 1e6f;
}

// And taken up again, once they are in it.
static void arrive(Playing *playing)
{
    stand_there(playing, playing->time, &playing->seen);
    swing_take_up(&playing->swing, playing->clip, &playing->seen, playing->swung);
}

static void begin(Playing *playing, const Clip *clip, float facing);

// Once they only stand they are in their idle clip as ever, and no longer driven.
static void stop_driving_if_over(Playing *playing, int64_t time)
{
    if (!driving_is_over(&playing->driving, playing->drives))
        return;
    playing->time = time;
    show_driven(playing);
    begin(playing, playing->clip, playing->spot.turned);
}

// Works out what hangs on them up to this time, through the clip they are in. What was before the last ten seconds no longer
// matters: so it takes no longer than that, however long the viewer was held up.
static void swing_until(Playing *playing, int64_t time)
{
    const Swing *swing = &playing->swing;
    SwingState *swung = playing->swung;
    int64_t last = time / SWING_STEP;
    if (!swing_has_any(swing, playing->clip) && !playing->is_driven)
        swung->step = last;
    if (last - swung->step > STEPS_TO_SETTLE && !playing->is_driven) {
        stand_there(playing, playing->time, &playing->seen);
        swing_show(swing, playing->clip, swung, playing->time, &playing->seen);
        swing_let_go(swing, playing->clip, &playing->seen, swung);
        swung->step = last - STEPS_TO_SETTLE;
        stand_there(playing, swung->step * SWING_STEP, &playing->seen);
        swing_take_up(swing, playing->clip, &playing->seen, swung);
    }
    while (swung->step < last) {
        if (playing->is_driven)
            drive(playing, playing->drives, SWING_STEP / 1e6f, false);
        stand_there(playing, (swung->step + 1) * SWING_STEP, &playing->seen);
        swing_step(swing, playing->clip, &playing->seen, swung);
        if (playing->is_driven)
            stop_driving_if_over(playing, swung->step * SWING_STEP);
    }
    playing->time = time;
    if (playing->is_driven)
        show_driven(playing);
}

// Lays the passage from how they are now, and were near that so many seconds before, to the beginning of a clip; 0 for as long as it takes.
static void lay_passage(Playing *playing, float apart, const Clip *clip, float seconds)
{
    const Character *character = playing->character;
    pose_take(character, &(Moment){.clip = clip, .round = 1}, &playing->next);
    Moment later = clip_moment(clip, kNear);
    pose_take(character, &later, &playing->after);
    Going from = {&playing->now, &playing->near, apart}, to = {&playing->next, &playing->after, (float)later.seconds};
    if (seconds > 0)
        passage_lay_over(character, from, to, seconds, &playing->passage);
    else
        passage_lay(character, from, to, &playing->passage);
}

// Begins a clip, with the passage to it, facing that way.
static void begin(Playing *playing, const Clip *clip, float facing)
{
    const Character *character = playing->character;
    float apart = leave_for(playing, clip);

    // Both as seen by who faces that way and has not turned within the clip yet.
    float turn = playing->spot.turned - facing;
    pose_turn(character, turn, &playing->now);
    pose_turn(character, turn, &playing->near);
    lay_passage(playing, apart, clip, 0);

    playing->clip = clip;
    playing->spot.turned = facing;
    playing->is_driven = playing->cut_short = false;
    playing->down[0] = playing->down[1] = true;
    playing->picked = playing->time;
    playing->began = playing->time + llroundf(playing->passage.seconds * 1e6f);
    arrive(playing);
}

bool playing_create(const Character *character, Playing *playing)
{
    *playing = (Playing){.character = character};
    if (!pose_create(character, &playing->now) || !pose_create(character, &playing->near) || !pose_create(character, &playing->next) ||
        !pose_create(character, &playing->after) || !pose_create(character, &playing->seen) || !passage_create(character, &playing->passage) ||
        !expression_create(character, &playing->expression) || !swing_create(character, &playing->swing) ||
        !(playing->swung = calloc(1, swing_state_size(&playing->swing))) || !driving_create(character, &playing->driving) ||
        !(playing->drives = calloc(1, driving_state_size(character))) || !(playing->shown = calloc(1, driving_state_size(character)))) {
        playing_free(playing);
        return false;
    }
    const Swing *swing = &playing->swing;
    playing->down[0] = playing->down[1] = true;
    const Clip *clip = playing->clip = clip_find(character, CLIP_STAND, 0);
    playing->swung->step = -STEPS_TO_SETTLE;
    stand_there(playing, 0, &playing->seen);
    swing_let_go(swing, clip, &playing->seen, playing->swung);
    swing_take_up(swing, playing->clip, &playing->seen, playing->swung);
    for (int i = 0; i < STEPS_TO_SETTLE; i++) {  // all that hangs on them is at rest from the first
        stand_there(playing, 0, &playing->seen);
        swing_step(swing, clip, &playing->seen, playing->swung);
    }
    return true;
}

void playing_free(Playing *playing)
{
    free(playing->swung);
    free(playing->drives);
    free(playing->shown);
    driving_free(&playing->driving);
    swing_free(&playing->swing);
    expression_free(&playing->expression);
    passage_free(&playing->passage);
    pose_free(&playing->now);
    pose_free(&playing->near);
    pose_free(&playing->next);
    pose_free(&playing->after);
    pose_free(&playing->seen);
    *playing = (Playing){};
}

// Which way they face once the turn within their clip is done with, as far as it has come.
static float facing_now(Playing *playing)
{
    if (playing->is_driven)
        return playing->spot.turned;
    take_clip(playing, playing->time, &playing->now);
    return playing->spot.turned + playing->now.turn;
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
    if (!clip || playing->is_driven || (clip->head->goes_round && !playing->leaves) || !next_of(playing))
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
        swing_until(playing, next);
        if (next == expression)
            playing_wear(playing, nullptr);
        else
            go_on(playing);
    }
    swing_until(playing, until);
    float by = (float)microseconds / kUnderWay;
    bool goes = playing->is_driven && driving_goes(&playing->driving, playing->shown);
    playing->under_way = goes ? fminf(playing->under_way + by, 1) : fmaxf(playing->under_way - by, 0);
}

void playing_drive(Playing *playing, Asked asked)
{
    if (!driving_can(playing->character) || (!asked.goes && !playing->is_driven))
        return;
    if (playing->is_driven) {
        driving_ask(playing->drives, asked);
        driving_ask(playing->shown, asked);
        return;
    }
    const Clip *stand = clip_find(playing->character, CLIP_STAND, 0);
    float apart = leave_for(playing, stand);
    float turn = playing->now.turn;  // within their clip, which is done with
    pose_turn(playing->character, -turn, &playing->now);
    pose_turn(playing->character, -turn, &playing->near);
    playing->spot.turned += turn;
    driving_begin(&playing->driving, playing->spot, &playing->now, &playing->near, apart, playing->drives);
    driving_ask(playing->drives, asked);
    playing->is_driven = true;
    playing->held = playing->leaves = false;
    playing->picked = playing->began = playing->time;
    playing->clip = stand;
    playing->swung->step = playing->time / SWING_STEP;
    show_driven(playing);
    arrive(playing);
}

void playing_pick(Playing *playing, const Clip *clip)
{
    if (!clip || !clip_can_be_played(clip))
        return;
    if (clip->head->use == CLIP_EXPRESSION) {
        playing_wear(playing, playing->expression.clip == clip ? nullptr : clip);
        return;
    }
    playing->held = !clip->head->goes_round;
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
    if (playing->is_driven)
        return nullptr;
    const Clip *end = nullptr;
    for (const Clip *clip = playing->clip; clip && (clip = clip_after(playing->character, clip));)
        if (!clip->head->goes_round)
            end = clip;
    return end;
}

void playing_stand(Playing *playing)
{
    const Clip *stand = clip_find(playing->character, CLIP_STAND, 0), *end = end_of(playing);
    if (!stand || (playing->clip == stand && !playing->spot.turned && !playing->is_driven))  // who stands already goes on as they are
        return;
    playing->held = playing->leaves = false;
    begin(playing, end ? end : stand, end ? facing_now(playing) : 0);
}

void playing_wear(Playing *playing, const Clip *expression)
{
    take_own(playing, 0, &playing->now);
    expression_choose(playing->character, expression, playing->time, playing->now.blink, &playing->expression);
}

void playing_look(Playing *playing, bool on, Vector at)
{
    gaze_turn_to(&playing->gaze, playing->time, on && gaze_is_possible(playing->character), from_to(over(playing->spot), at));
}

void playing_take(Playing *playing, Pose *pose)
{
    if (playing->is_driven)
        driving_take(&playing->driving, playing->shown, 0, pose);
    else
        take_clip(playing, playing->time, pose);
    expression_lay(playing->character, playing->time, &playing->expression, pose);
    if (!playing->is_driven)
        set_down(playing, pose);
    gaze_lay(playing->character, &playing->gaze, playing->time, over(playing->spot), pose, &playing->gazed);
    swing_show(&playing->swing, playing->clip, playing->swung, playing->time, pose);
}

// ---- In another outfit ----

// As stand_there has them, so many microseconds ago; if they were not there yet, as they were at first.
static void stood_there(Playing *playing, int64_t ago, Pose *pose)
{
    if (ago > playing->time)
        ago = playing->time;
    if (playing->is_driven) {
        driving_take(&playing->driving, playing->drives, (float)ago / 1e6f, pose);
    } else {
        take_clip(playing, playing->time - ago, pose);
        set_down(playing, pose);
    }
    gaze_lay(playing->character, &playing->gaze, playing->time, over(playing->is_driven ? playing->drives->spot : playing->spot), pose, nullptr);
    pose_place(playing->character, pose);
}

// Whether something is still seen of how they were as their clip began, or was just before, by which it is found out how fast all goes.
static bool is_passing(const Playing *playing)
{
    return playing->is_driven ? driving_is_passing(playing->drives, (float)kNear / 1e6f) : playing->time - kNear < playing->began;
}

// Has the poses now and near be as they were at that moment of a clip, and so many seconds before, which this gives.
static float recall_clip(Playing *playing, Moment moment)
{
    Moment earlier = moment;
    earlier.seconds = fmax(moment.seconds - (double)kNear / 1e6, 0);
    pose_take(playing->character, &moment, &playing->now);
    pose_take(playing->character, &earlier, &playing->near);
    return (float)(moment.seconds - earlier.seconds);
}

// The same for how they were driven as they left that. If something was still left over of what came before, now and near have to be as that was, so many
// seconds apart.
static float recall_driven(Playing *playing, float apart)
{
    const Character *character = playing->character;
    const DrivingState *was = (const DrivingState *)playing->was_driven;
    if (driving_is_passing(was, (float)kNear / 1e6f))
        driving_begin(&playing->driving, was->spot, &playing->now, &playing->near, apart, playing->drives);
    driving_recall(&playing->driving, was, playing->drives);
    Pose *poses[] = {&playing->now, &playing->near};
    for (int i = 0; i < 2; i++) {
        driving_take(&playing->driving, playing->drives, (float)(i * kNear) / 1e6f, poses[i]);
        pose_shift(character, (Vector){-was->spot.x, 0, -was->spot.z}, poses[i]);
        pose_turn(character, -was->spot.turned, poses[i]);
    }
    return (float)kNear / 1e6f;
}

// What swings in that clip and was keyed in one that they left, before the one of that number, hangs where it came to rest as this clip began. Where something is in its way
// that has it stay on one side: a strap that her arm is pressed against hangs before the arm or behind it. The other outfit cannot tell, if it has no such thing.
static void hang_as_it_began(Playing *playing, const Alike *alike, const Clip *clip, int before)
{
    const Swing *swing = &playing->swing;
    bool any = false;
    for (int i = MOST_LEFT; i-- > before;) {
        const Moment *moment = &playing->left[i].moment;
        if (!moment->clip || !swing_hands_over(swing, clip, moment->clip, alike))
            continue;
        pose_take(playing->character, moment, &playing->next);
        swing_recall(swing, moment->clip, &playing->next, playing->swung);
        any = true;
    }
    if (!any)
        return;
    pose_take(playing->character, &(Moment){.clip = clip, .round = 1}, &playing->next);
    swing_rest(swing, clip, &playing->next, &playing->seen, playing->swung);
}

// What swung in the clip they left, by its number, and is keyed in the next, which neither can tell, is in now and near as it hangs at rest. That takes a while: so only
// if it is anything that the other outfit has not.
static void hang_over(Playing *playing, const Alike *alike, int which, const Clip *next)
{
    const Clip *clip = playing->left[which].moment.clip;
    if (!swing_hands_over(&playing->swing, clip, next, alike))
        return;
    hang_as_it_began(playing, alike, clip, which + 1);
    pose_copy(playing->character, &playing->now, &playing->next);
    swing_rest(&playing->swing, clip, &playing->next, &playing->seen, playing->swung);
    swing_hand_over(&playing->swing, clip, next, &playing->next, &playing->now);
    swing_hand_over(&playing->swing, clip, next, &playing->next, &playing->near);
}

// Has the poses now and near be how they were as they left the last clip, and so many seconds before, which this gives: worked out from the clips they left alone.
static float as_they_left(Playing *playing, const Alike *alike)
{
    const Character *character = playing->character;
    const Left *left = playing->left;
    int which = 0, driven = -1;  // the earliest that counts, and the one that was_driven is of
    for (;; which++) {
        if (left[which].driven && driven < 0)
            driven = which;
        bool cut_short = left[which].passage > 0 || (which == driven && driving_is_passing((const DrivingState *)playing->was_driven, (float)kNear / 1e6f));
        if (!cut_short || which + 1 == MOST_LEFT)
            break;
    }
    float apart = recall_clip(playing, left[which].moment);
    if (which == driven)
        apart = recall_driven(playing, apart);
    for (; which; which--) {
        const Left *then = &left[which - 1];
        hang_over(playing, alike, which, which - 1 == driven ? clip_find(character, CLIP_STAND, 0) : then->moment.clip);
        if (which - 1 == driven) {
            apart = recall_driven(playing, apart);
            continue;
        }
        lay_passage(playing, apart, then->moment.clip, then->passage);
        apart = fminf(then->into, (float)kNear / 1e6f);
        passage_take(character, &playing->passage, then->into, &playing->now);
        passage_take(character, &playing->passage, then->into - apart, &playing->near);
    }
    hang_over(playing, alike, 0, playing->clip);
    return apart;
}

void playing_dress(Playing *from, Playing *to)
{
    const Character *character = to->character;
    Alike alike;
    alike_find(from->character, character, &alike);
    stand_there(from, from->time, &from->seen);
    swing_show(&from->swing, from->clip, from->swung, from->time, &from->seen);

    const Clip *clip = alike_clip(from->character, character, from->clip);
    bool same_passage = to->clip == clip && to->is_driven == from->is_driven && to->picked == from->picked && to->began == from->began;
    memcpy(to, from, offsetof(Playing, passage));
    to->character = character;
    to->clip = clip;
    to->driven.clip = alike_clip(from->character, character, from->driven.clip);
    for (int i = 0; i < MOST_LEFT; i++)
        to->left[i].moment.clip = alike_clip(from->character, character, from->left[i].moment.clip);

    to->swung->step = from->swung->step;
    // If they were in this outfit since the passage began, it has been laid there already, and knows more than the clips.
    if (is_passing(from) && !same_passage) {
        float apart = as_they_left(to, &alike);
        if (to->is_driven) {
            driving_begin(&to->driving, to->spot, &to->now, &to->near, apart, to->drives);
            driving_begin(&to->driving, to->spot, &to->now, &to->near, apart, to->shown);
        } else {
            lay_passage(to, apart, clip, from->passage.seconds);
        }
    }
    if (!same_passage) {
        passage_dress(&alike, &from->passage, &to->passage);
        hang_as_it_began(to, &alike, clip, 0);
    }
    expression_dress(&alike, &from->expression, &to->expression);
    if (to->is_driven) {
        driving_dress(&to->driving, &alike, from->drives, same_passage, to->drives);
        driving_dress(&to->driving, &alike, from->shown, same_passage, to->shown);
    }
    stood_there(to, 0, &to->now);
    stood_there(to, kNear, &to->near);
    swing_dress(&to->swing, clip, &(Undressed){&alike, &from->swing, from->clip, from->swung, &from->seen}, &to->now, &to->near, (float)kNear / 1e6f,
        &to->seen, to->swung);
}
