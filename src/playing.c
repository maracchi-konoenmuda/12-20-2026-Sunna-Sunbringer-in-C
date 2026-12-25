#include "playing.h"

#include "alike.h"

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
static const float kAsItNeeds = -1;  // seconds of a passage that takes as long as the two poses are apart
static const float kNoLongerDriven = 0.2f;  // seconds of the one from standing, driven, to the same clip as it is

// One outfit after the other, from the one that is worn; null after the last.
static Playing *outfit_after(const Playing *one, const Playing *worn) { return one->next_outfit == worn ? nullptr : one->next_outfit; }

static const Track *moved_by(const Clip *clip, TrackMoves moves)
{
    for (uint32_t i = 0; i < clip->track_count; i++)
        if (clip->tracks[i].head->moves == moves)
            return &clip->tracks[i];
    return nullptr;
}

Spot playing_began_at(const Playing *playing)
{
    Moment now = playing_moment(playing);
    if (!now.clip)
        return playing->spot;
    const Track *way = moved_by(now.clip, TRACK_WAY), *turn = moved_by(now.clip, TRACK_TURN);
    double frame = now.seconds * now.clip->head->rate;
    float gone[3] = {}, by[4] = {0, 0, 0, 1};
    if (way)
        track_take(way, frame, gone);
    if (turn)
        track_take(turn, frame, by);
    float faced = playing->spot.turned - 2 * atan2f(by[1], by[3]);
    Vector since = turned(turn_about_up(faced), (Vector){gone[0], 0, gone[2]});
    return (Spot){playing->spot.x - since.x, playing->spot.z - since.z, faced};
}

// Where a clip takes somebody by then who was there as it began.
static Spot taken_from(Spot there, const Clip *clip, double seconds)
{
    const Track *way = clip ? moved_by(clip, TRACK_WAY) : nullptr;
    float gone[3] = {};
    if (way)
        track_take(way, seconds * clip->head->rate, gone);
    Vector so_far = turned(turn_about_up(there.turned), (Vector){gone[0], 0, gone[2]});
    return (Spot){there.x + so_far.x, there.z + so_far.z, there.turned};
}

// Who goes along with another form goes the way of their clip. Everybody else who is not driven stays in their place.
static void go_along(Playing *playing)
{
    if (playing->goes_along)
        playing->spot = taken_from(playing->along, playing->clip, playing_moment(playing).seconds);
}

Moment playing_moment(const Playing *playing)
{
    return playing->is_driven ? playing->driven : clip_moment(playing->clip, playing->time - playing->began);
}

bool playing_shows_cat(const Playing *playing)
{
    const Clip *clip = playing_moment(playing).clip;
    return clip && clip->head->shows_cat;
}

Doing playing_doing(const Playing *playing)
{
    Moment now = playing_moment(playing);
    if (!now.clip)
        return (Doing){};
    const Entered *entered = &playing->entered;
    float rate = now.clip->head->rate, frame = (float)now.seconds * rate;
    if (!playing->is_driven)
        return (Doing){.clip = now.clip, .since = playing->began, .frame = frame};
    return (Doing){now.clip, playing->character->driven[entered->number].head->state.text, entered->since, entered->from * rate, frame,
        entered->answers, entered->waits};
}

// How the clip, or the passage to it, has them at a time since it was picked: neither turned the way they face, nor with an expression.
static void take_clip(const Playing *playing, int64_t time, Pose *pose)
{
    if (time < playing->arrived) {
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

static DrivingState *state_of(const Playing *playing, bool to_be_seen) { return to_be_seen ? playing->shown : playing->drives; }

// They go over into another clip in this outfit. What hangs on them is let go of before and taken up after, unless that is only to be seen.
static void go_over(Playing *playing, const Crossing *crossing, bool to_be_seen)
{
    Driving *driving = &playing->driving;
    DrivingState *state = state_of(playing, to_be_seen);
    const Swing *swing = &playing->swing;
    const Clip *before = driving_clip(driving, state);
    driving_take(driving, state, 0, &playing->seen);
    pose_place(playing->character, &playing->seen);
    swing_show(swing, before, playing->swung, playing->swung->step * SWING_STEP, &playing->seen);
    if (!to_be_seen)
        swing_let_go(swing, before, &playing->seen, playing->swung);
    driving_cross(driving, crossing, swing, &playing->seen, state);
    if (to_be_seen)
        return;
    playing->clip = driving_clip(driving, state);
    stand_there(playing, 0, &playing->seen);
    swing_take_up(swing, playing->clip, &playing->seen, playing->swung);
}

static void have_others_follow(const Playing *worn, bool to_be_seen)
{
    for (Playing *one = outfit_after(worn, worn); one; one = outfit_after(one, worn))
        driving_follow(state_of(worn, to_be_seen), state_of(one, to_be_seen));
}

// So many seconds of the clip they are in pass; and if not only to be seen, what they earn and what it costs counts.
static void pass(Playing *playing, float seconds, bool to_be_seen)
{
    DrivingState *state = state_of(playing, to_be_seen);
    uint32_t driven = state->now;
    float from = state->seconds;
    int64_t round = state->round;
    driving_pass(&playing->driving, seconds, state);
    if (!to_be_seen && round <= 1)
        energy_pass(playing->character, driven, from, state->round > round ? INFINITY : state->seconds, &playing->energy);
}

// They are driven for so many seconds, be it only to be seen.
static void drive(Playing *playing, float seconds, bool to_be_seen)
{
    Driving *driving = &playing->driving;
    DrivingState *state = state_of(playing, to_be_seen);
    float due;
    driving_say_special(state, energy_asks(playing->character, &playing->energy));
    for (int i = 0; i < MOST_CROSSINGS && (due = driving_due_in(driving, state)) < seconds; i++) {
        if (due > 0)
            pass(playing, due, to_be_seen);
        seconds -= due;
        have_others_follow(playing, to_be_seen);
        const Crossing *crossing = driving_crossing(driving, state);
        if (driving_leads_out(driving, crossing)) {
            playing->turns_into = crossing;
            return;
        }
        for (Playing *one = playing; one; one = outfit_after(one, playing))
            go_over(one, crossing, to_be_seen);
    }
    pass(playing, seconds, to_be_seen);
    have_others_follow(playing, to_be_seen);
}

// Works out how they are driven between the last step and now.
static void show_driven(Playing *playing)
{
    for (Playing *one = playing; one; one = outfit_after(one, playing))
        memcpy(one->shown, one->drives, driving_state_size(one->character));
    int64_t since = playing->time - playing->swung->step * SWING_STEP;
    if (since > 0)
        drive(playing, (float)since / 1e6f, true);
    for (Playing *one = playing; one; one = outfit_after(one, playing))
        one->spot = playing->shown->spot;
    playing->driven = driving_moment(&playing->driving, playing->shown);
    for (int side = 0; side < 2; side++)
        playing->down[side] = driving_has_down(&playing->driving, playing->shown, side);
    playing->cut_short = driving_is_cut_short(playing->shown);
    const DrivingState *state = playing->shown;
    Entered *entered = &playing->entered;
    if (entered->count != state->entered || entered->number != state->now || entered->answers != state->answers)
        entered->since = playing->time - llroundf(state->since * 1e6f);
    entered->number = state->now;
    entered->count = state->entered;
    entered->from = state->from_start;
    entered->answers = state->answers;
    entered->waits = state->pressed;
}

// ---- From clip to clip ----

// What hangs on them is let go of as they leave the clip they are in for another, and all of them is handed over: now has them as they were just now,
// near as they were so many seconds before, which this gives. Both are as seen by who faces that way and has not turned within the clip, as they do from now on.
static float leave_for(Playing *playing, const Clip *next, float facing)
{
    const Swing *swing = &playing->swing;
    stand_there(playing, playing->time, &playing->seen);
    swing_show(swing, playing->clip, playing->swung, playing->time, &playing->seen);
    swing_let_go(swing, playing->clip, &playing->seen, playing->swung);
    int64_t since = playing->time - playing->picked, earlier = since < kNear ? since : kNear;
    Moment moment = playing_moment(playing);
    take_own(playing, 0, &playing->now);
    pose_see(playing->character, &moment, &playing->now);
    take_own(playing, earlier, &playing->near);
    if (!playing_fights(playing)) {
        pose_put_away(playing->character, &playing->now);
        pose_put_away(playing->character, &playing->near);
    }
    swing_hand_over(swing, playing->clip, next, &playing->seen, &playing->now);
    swing_hand_over(swing, playing->clip, next, &playing->seen, &playing->near);
    float turn = playing->spot.turned - facing;
    pose_turn(playing->character, turn, &playing->now);
    pose_turn(playing->character, turn, &playing->near);
    playing->spot.turned = facing;
    return (float)earlier / 1e6f;
}

// And taken up again, once they are in it.
static void arrive(Playing *playing)
{
    stand_there(playing, playing->time, &playing->seen);
    swing_take_up(&playing->swing, playing->clip, &playing->seen, playing->swung);
}

// A weapon that is seen in one of the two alone does not move, seen from what it hangs on, as they go over into the next.
static void hold_weapons(Playing *playing)
{
    const Character *character = playing->character;
    Pose *now = &playing->now, *next = &playing->next;
    pose_place(character, now);
    pose_place(character, next);
    for (uint32_t i = 0; i < character->bone_count; i++) {
        Weapon weapon = pose_weapon(character, now, next, i);
        pose_hold_weapon(weapon, &now->placed[i], &next->placed[i]);
        if (weapon == WEAPON_IN_BOTH)
            continue;
        playing->near.placed[i] = now->placed[i];
        playing->after.placed[i] = next->placed[i];
    }
}

// Begins a clip in this outfit, with the passage to it of so many seconds, from that spot. As they arrive they are so many microseconds into it.
static void begin_from(Playing *playing, const Clip *clip, int64_t into, Spot spot, float seconds)
{
    const Character *character = playing->character;
    float apart = leave_for(playing, clip, spot.turned);
    if (spot.x != playing->spot.x || spot.z != playing->spot.z) {  // they are where they were, seen from there
        Vector by = turned(turn_about_up(-spot.turned), from_to(over(spot), over(playing->spot)));
        pose_shift(character, by, &playing->now);
        pose_shift(character, by, &playing->near);
        playing->spot = spot;
    }
    Moment there = clip_moment(clip, into), later = clip_moment(clip, into + kNear);
    pose_take(character, &there, &playing->next);
    pose_take(character, &later, &playing->after);
    pose_see(character, &there, &playing->next);
    hold_weapons(playing);
    if (clip && clip->head->shows_cat && !playing_shows_cat(playing)) {  // it is there from now on, and does not come from where it lay unseen
        pose_take_cat(character, &playing->next, &playing->now);
        pose_take_cat(character, &playing->next, &playing->near);
    }
    Going from = {&playing->now, &playing->near, apart}, to = {&playing->next, &playing->after, (float)(later.seconds - there.seconds)};
    if (seconds == kAsItNeeds)
        passage_lay(character, from, to, &playing->passage);
    else
        passage_lay_over(character, from, to, seconds, &playing->passage);

    playing->clip = clip;
    playing->is_driven = playing->cut_short = playing->goes_along = false;
    playing->down[0] = playing->down[1] = true;
    playing->picked = playing->time;
    playing->arrived = playing->time + llroundf(playing->passage.seconds * 1e6f);
    playing->began = playing->arrived - into;
    arrive(playing);
}

static void begin_in(Playing *playing, const Clip *clip, int64_t into, float facing, float seconds)  // from where they are
{
    begin_from(playing, clip, into, (Spot){playing->spot.x, playing->spot.z, facing}, seconds);
}

// Begins it in all of them. The passage takes as long in each as it needs in the one that is worn, so that they are at the same moment of the clip ever after.
static void begin(Playing *playing, const Clip *clip, float facing)
{
    begin_in(playing, clip, 0, facing, kAsItNeeds);
    for (Playing *one = outfit_after(playing, playing); one; one = outfit_after(one, playing))
        begin_in(one, alike_clip(playing->character, one->character, clip), 0, facing, playing->passage.seconds);
}

// ---- Time passes ----

// Once they only stand they are no longer driven, and go on in their idle clip from where they are in it: begun anew, it would have them twitch.
static void stop_driving_if_over(Playing *playing, int64_t time)
{
    if (!driving_is_over(&playing->driving, playing->drives))
        return;
    for (Playing *one = playing; one; one = outfit_after(one, playing))
        one->time = time;
    show_driven(playing);
    double gone = (double)(playing->driven.round - 1) * playing->clip->head->length + playing->driven.seconds;
    int64_t into = llround((gone + kNoLongerDriven) * 1e6);
    for (Playing *one = playing; one; one = outfit_after(one, playing))
        begin_in(one, one->clip, into, playing->spot.turned, kNoLongerDriven);
}

// What hangs on them hangs the same at that step, and nobody works out what was in between.
static void skip_to(Playing *playing, int64_t step)
{
    const Swing *swing = &playing->swing;
    stand_there(playing, playing->time, &playing->seen);
    swing_show(swing, playing->clip, playing->swung, playing->time, &playing->seen);
    swing_let_go(swing, playing->clip, &playing->seen, playing->swung);
    playing->swung->step = step;
    stand_there(playing, step * SWING_STEP, &playing->seen);
    swing_take_up(swing, playing->clip, &playing->seen, playing->swung);
}

static void swing_on(Playing *playing)  // by one step, through the clip they are in
{
    if (!swing_has_any(&playing->swing, playing->clip)) {
        playing->swung->step++;
        return;
    }
    stand_there(playing, (playing->swung->step + 1) * SWING_STEP, &playing->seen);
    swing_step(&playing->swing, playing->clip, &playing->seen, playing->swung);
}

// Works out what hangs on them up to this time, through the clip they are in. What was before the last ten seconds no longer
// matters: so it takes no longer than that, however long the viewer was held up.
static void swing_until(Playing *playing, int64_t time)
{
    int64_t last = time / SWING_STEP;
    if (last - playing->swung->step > STEPS_TO_SETTLE && !playing->is_driven) {
        energy_wait(playing->character, playing->in_combat, (last - STEPS_TO_SETTLE - playing->swung->step) * SWING_STEP, &playing->energy);
        for (Playing *one = playing; one; one = outfit_after(one, playing))
            skip_to(one, last - STEPS_TO_SETTLE);
    }
    while (playing->swung->step < last) {
        if (playing->is_driven)
            drive(playing, SWING_STEP / 1e6f, false);
        energy_wait(playing->character, playing->in_combat, SWING_STEP, &playing->energy);
        for (Playing *one = playing; one; one = outfit_after(one, playing))
            swing_on(one);
        if (playing->is_driven)
            stop_driving_if_over(playing, playing->swung->step * SWING_STEP);
    }
    for (Playing *one = playing; one; one = outfit_after(one, playing))
        one->time = time;
    if (playing->is_driven)
        show_driven(playing);
}

// ---- What is asked of them ----

bool playing_create(const Character *character, Playing *playing)
{
    *playing = (Playing){.character = character, .next_outfit = playing};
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

void playing_join(Playing *playing, Playing *other)
{
    other->next_outfit = playing->next_outfit;
    playing->next_outfit = other;
}

// Which way they face once the turn within their clip is done with, as far as it has come.
static float facing_now(Playing *playing)
{
    if (playing->is_driven)
        return playing->spot.turned;
    take_clip(playing, playing->time, &playing->now);
    return playing->spot.turned + playing->now.turn;
}

// How they stand: in combat as in a fight, if they have a clip for that; but not while they perform to a song.
static const Clip *stand_of(const Playing *playing)
{
    const Clip *stand = playing->in_combat && !playing->to_song ? driving_stands_in_fight(&playing->driving) : nullptr;
    return stand ? stand : clip_find(playing->character, CLIP_STAND, 0);
}

// What comes after their clip; null if there is nothing, and they stay as they are at its end.
static const Clip *next_of(const Playing *playing)
{
    const Clip *next = clip_after(playing->character, playing->clip);
    return next ? next : stand_of(playing);
}

// When the clip is over, if it is not left before; INT64_MAX if it goes on and on.
static int64_t clip_ends(const Playing *playing)
{
    const Clip *clip = playing->clip;
    if (!clip || playing->is_driven || playing->goes_along || (clip->head->goes_round && !playing->leaves) || !next_of(playing))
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
    playing->turns_into = nullptr;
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
    go_along(playing);
    float by = (float)microseconds / kUnderWay;
    bool goes = playing->is_driven && driving_goes(&playing->driving, playing->shown);
    playing->under_way = goes ? fminf(playing->under_way + by, 1) : fmaxf(playing->under_way - by, 0);
}

int64_t playing_stays_for(const Playing *playing, int64_t most)
{
    if (!playing->is_driven)
        return most;
    int64_t step = SWING_STEP - playing->time % SWING_STEP;  // it is worked out anew then, from what is asked of them by then
    float due = driving_due_in(&playing->driving, playing->shown) * 1e6f;
    int64_t stays = due < (float)step ? llroundf(due) : step;
    stays = stays > 1 ? stays : 1;
    return stays < most ? stays : most;
}

static void set_off(Playing *playing, float facing)  // in this outfit, from how they are now
{
    const Clip *stand = driving_stands_by(&playing->driving, playing->clip);
    if (playing->in_combat && !stand->head->fights)
        stand = stand_of(playing);  // not as every day, whatever they did meanwhile
    float apart = leave_for(playing, stand, facing);
    driving_begin(&playing->driving, stand, playing->spot, &playing->now, &playing->near, apart, playing->drives);
    playing->is_driven = true;
    playing->held = playing->leaves = false;
    playing->picked = playing->arrived = playing->began = playing->time;
    playing->clip = stand;
}

// From here on they are driven, from how they are now, and are asked this.
static void begin_driving(Playing *playing, Asked asked, Press press)
{
    float facing = facing_now(playing);
    for (Playing *one = playing; one; one = outfit_after(one, playing)) {
        one->to_song = false;
        set_off(one, facing);
    }
    driving_ask(playing->drives, asked);
    driving_say_special(playing->drives, energy_asks(playing->character, &playing->energy));
    driving_press(playing->drives, press);
    playing->entered.count = 0;
    show_driven(playing);
    for (Playing *one = playing; one; one = outfit_after(one, playing))
        arrive(one);
}

void playing_drive(Playing *playing, Asked asked)
{
    if (!driving_can(playing->character) || (!asked.goes && !playing->is_driven))
        return;
    if (!playing->is_driven) {
        begin_driving(playing, asked, 0);
        return;
    }
    driving_ask(playing->drives, asked);
    driving_ask(playing->shown, asked);
}

void playing_press(Playing *playing, Press press)
{
    if (!driving_answers(playing->character, press == PRESS_WHICHEVER_SPECIAL ? PRESS_SPECIAL : press))
        return;
    if (!playing->is_driven) {
        begin_driving(playing, (Asked){}, press);
        return;
    }
    driving_press(playing->drives, press);
    driving_press(playing->shown, press);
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
    const Clip *stand = stand_of(playing), *end = end_of(playing);
    if (!stand || (playing->clip == stand && !playing->spot.turned && !playing->is_driven))  // who stands already goes on as they are
        return;
    playing->held = playing->leaves = false;
    begin(playing, end ? end : stand, end ? facing_now(playing) : 0);
}

void playing_begin_fight(Playing *playing)
{
    for (Playing *one = playing; one; one = outfit_after(one, playing)) {
        one->in_combat = true;
        one->to_song = false;
    }
    energy_begin(playing->character, &playing->energy);
    const Clip *stand = stand_of(playing);
    if (!stand || !stand->head->fights || playing_fights(playing))
        return;
    Crossing crossing;
    if (!playing->is_driven || !driving_goes_into_fight(&playing->driving, playing->drives, &crossing)) {
        playing->held = playing->leaves = false;
        begin(playing, stand, facing_now(playing));
        return;
    }
    for (Playing *one = playing; one; one = outfit_after(one, playing))
        go_over(one, &crossing, false);
    have_others_follow(playing, false);
    show_driven(playing);
}

void playing_end_fight(Playing *playing)
{
    for (Playing *one = playing; one; one = outfit_after(one, playing))
        one->in_combat = false;
    const Clip *stand = stand_of(playing);
    if (!stand || !playing_fights(playing))
        return;
    playing->held = playing->leaves = false;
    begin(playing, stand, facing_now(playing));
}

void playing_wear(Playing *playing, const Clip *expression)
{
    for (Playing *one = playing; one; one = outfit_after(one, playing)) {
        take_own(one, 0, &one->now);
        expression_choose(one->character, alike_clip(playing->character, one->character, expression), one->time, &one->now, &one->expression);
    }
}

void playing_look(Playing *playing, bool on, Vector at)
{
    gaze_turn_to(&playing->gaze, playing->time, on && gaze_is_possible(playing->character), from_to(over(playing->spot), at));
    for (Playing *one = outfit_after(playing, playing); one; one = outfit_after(one, playing))
        one->gaze = playing->gaze;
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
    Moment now = playing_moment(playing);
    pose_see(playing->character, &now, pose);
}

void playing_dress(const Playing *worn, Playing *playing)
{
    memcpy(playing, worn, offsetof(Playing, character));
    if (!playing->is_driven)
        return;
    driving_follow(worn->drives, playing->drives);
    playing->driven = driving_moment(&playing->driving, playing->shown);
}

// They are driven on in her, from where they are now: by a way out, or else as playing_become has it.
static bool drive_on(Playing *worn, Playing *playing)
{
    const Crossing *out = worn->turns_into;
    if (!out)
        return worn->is_driven && driving_go_on(&playing->driving, &worn->driving, worn->drives, playing->drives);
    float since = (float)(playing->time - playing->swung->step * SWING_STEP) / 1e6f;
    return driving_come_in(&playing->driving, worn->shown, driving_leads_out(&worn->driving, out)->state.text, out->start, since, driving_answered_by(out), playing->drives);
}

// As playing_become has it, but if there is a clip she is in that, so many microseconds after it began at that spot.
static void come(Playing *worn, Playing *playing, const Clip *by, Spot spot, int64_t into)
{
    bool looks = worn->gaze.on && gaze_is_possible(playing->character);
    for (Playing *one = playing; one; one = outfit_after(one, playing)) {
        // How it hung on her as she was seen last goes with her to where she is now.
        stand_there(one, one->time, &one->seen);
        swing_show(&one->swing, one->clip, one->swung, one->time, &one->seen);
        swing_let_go(&one->swing, one->clip, &one->seen, one->swung);
        if (one != worn)
            memcpy(one, worn, offsetof(Playing, character));
        one->swung->step = worn->swung->step;
        one->picked = one->arrived = one->time;
        one->began = one->time - into;
        one->held = one->leaves = one->cut_short = one->goes_along = one->to_song = false;
        one->down[0] = one->down[1] = true;
        one->entered.count = 0;  // whatever state she is driven in, she came into it just now
        one->spot = spot;
        one->gaze = looks ? worn->gaze : (Gaze){};
        one->is_driven = !by && drive_on(worn, one);
        one->turns_into = nullptr;
        one->clip = one->is_driven ? driving_clip(&one->driving, one->drives) :
                    by             ? alike_clip(playing->character, one->character, by) :
                                     stand_of(one);
        const Clip *expression = alike_clip(worn->character, one->character, worn->expression.clip);
        expression_begin(one->character, expression, worn->expression.since, &one->expression);
        arrive(one);
    }
    if (playing->is_driven)
        show_driven(playing);
}

static Spot there_now(Playing *playing) { return (Spot){playing->spot.x, playing->spot.z, facing_now(playing)}; }

void playing_become(Playing *worn, Playing *playing)
{
    worn->turns_into = nullptr;  // now it is by what the owner asked for
    come(worn, playing, nullptr, there_now(worn), 0);
}

const WayOut *playing_turns_into(const Playing *playing) { return playing->turns_into ? driving_leads_out(&playing->driving, playing->turns_into) : nullptr; }

void playing_open(Playing *playing, uint32_t which)
{
    for (Playing *one = playing; one; one = outfit_after(one, playing))
        one->driving.open |= 1u << which;
}

void playing_came_after(Playing *playing, uint32_t which)
{
    for (Playing *one = playing; one; one = outfit_after(one, playing))
        one->driving.came_after = which;
}

bool playing_has_ways_out(const Playing *playing) { return playing->driving.open; }

void playing_turn_into(Playing *worn, Playing *playing)
{
    come(worn, playing, nullptr, there_now(worn), 0);
    worn->turns_into = nullptr;
}

float playing_blends(const Playing *playing) { return playing->turns_into ? playing->turns_into->blend : playing->is_driven ? playing->shown->blend : 0; }

static Spot off(Spot spot, Vector by)
{
    Vector there = turned(turn_about_up(spot.turned), by);
    return (Spot){spot.x + there.x, spot.z + there.z, spot.turned};
}

void playing_go_along(Playing *worn, Playing *playing, const Clip *clip, const Partner *partner, bool was_there, float blend)
{
    Vector stands_off = {partner->aside, 0, partner->ahead};
    Spot spot = off(playing_began_at(worn), stands_off);
    double seconds = worn->driven.seconds - partner->begins;
    int64_t into = llround(seconds * 1e6), takes = llroundf(blend * 1e6f);
    if (was_there)
        for (Playing *one = playing; one; one = outfit_after(one, playing))
            begin_from(one, alike_clip(playing->character, one->character, clip), into + takes, taken_from(spot, clip, seconds), blend);
    else
        come(worn, playing, clip, spot, into);
    for (Playing *one = playing; one; one = outfit_after(one, playing)) {
        one->held = one->leaves = false;
        one->goes_along = true;
        one->along = spot;
        one->stands_off = stands_off;
        go_along(one);
    }
}

void playing_stay_beside(const Playing *worn, Playing *playing)
{
    Spot spot = playing_began_at(worn);
    for (Playing *one = playing; one; one = outfit_after(one, playing))
        one->along = off(spot, one->stands_off);
}

void playing_dance_in_the_middle(Playing *worn, const Clip *clip, int64_t into)
{
    come(worn, worn, clip, (Spot){}, into);
    for (Playing *one = worn; one; one = outfit_after(one, worn))
        one->held = !clip->head->goes_round;
}

void playing_dance_beside(Playing *worn, Playing *playing, const Clip *clip, Vector stands_off)
{
    Spot spot = off(worn->spot, stands_off);
    come(worn, playing, clip, spot, worn->time - worn->began);
    for (Playing *one = playing; one; one = outfit_after(one, playing)) {
        one->held = one->leaves = one->in_combat = false;  // whoever fights does it without her
        one->goes_along = true;
        one->along = spot;
        one->stands_off = stands_off;
        go_along(one);
    }
}

void playing_dance_on(Playing *playing, const Clip *clip, float seconds)
{
    for (Playing *one = playing; one; one = outfit_after(one, playing)) {
        bool goes_along = one->goes_along;
        begin_in(one, alike_clip(playing->character, one->character, clip), 0, playing->spot.turned, seconds);
        one->goes_along = goes_along;
        one->held = !goes_along;
        one->leaves = false;
    }
}

bool playing_goes_along_by(const Playing *playing, const Clip *clip) { return playing->goes_along && playing->clip == clip; }

// The clip by which they change into that one, and hers in it; false if either is missing.
static bool find_change(const Character *from, const Character *to, const Clip **leaves, const Clip **comes)
{
    *leaves = *comes = nullptr;
    for (uint32_t i = 0; i < from->clip_count && !*leaves; i++)
        if (!strcmp(from->clips[i].head->becomes.text, to->name) && clip_can_be_played(&from->clips[i]))
            *leaves = &from->clips[i];
    for (uint32_t i = 0; *leaves && i < to->clip_count && !*comes; i++)
        if (!strcmp(to->clips[i].head->name.text, (*leaves)->head->name.text) && clip_can_be_played(&to->clips[i]))
            *comes = &to->clips[i];
    return *comes;
}

bool playing_change(Playing *worn, Playing *playing)
{
    const Clip *leaves, *comes;
    if (!find_change(worn->character, playing->character, &leaves, &comes) ||
        (worn->is_driven && worn->drives->asked.goes && driving_can(playing->character)))
        return false;
    come(worn, playing, comes, there_now(worn), 0);
    worn->held = worn->leaves = false;
    begin(worn, leaves, facing_now(worn));
    for (Playing *one = playing; one; one = outfit_after(one, playing))
        one->began = worn->arrived;
    return true;
}

bool playing_has_left(const Playing *playing)
{
    const ClipHead *head = playing->clip->head;
    return !*head->becomes.text || playing->time - playing->began >= llround((double)head->gone_at * 1e6);
}
