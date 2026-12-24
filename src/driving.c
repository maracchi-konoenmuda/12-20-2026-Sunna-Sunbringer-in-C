#include "driving.h"

#include <stddef.h>
#include <stdlib.h>
#include <string.h>

// These are of the method, the same for everybody. What goes by somebody's body or clips is in their data (character.h, DrivingHead).

// Between one key let go and the next pressed nobody means them to stop: seconds.
static const float kLetsGo = 0.06f;

static const float kFadeInPassing = 0.3f;  // seconds over which what was seen as they were first asked goes away
// A key to attack that is down for less than this is only pressed: ours, as the game's was not found. Its shortest attack that is left by a key that is kept down lasts longer.
static const float kHolds = 0.25f;
// And so long after it was pressed they still count as pressing it again and again: the game's own (ClickingModifier).
static const float kMashes = 0.25f;

static const float kIntoFight = 0.2f;  // seconds in which they go over into the stride of a fight as combat begins: ours, driving_goes_into_fight

static const float kMoment = 1 / 60.0f;    // by which it is found out how fast something goes
static const float kCarries = 0.05f;    // seconds in which they get most of the way from turning about one foot to turning about the other
static const float kLandsSoon = 0.07f;   // seconds before a foot comes down in which it is seen to where
static const float kSettles = 0.15f;    // seconds in which they get most of the way over their feet, standing
static const float kStandsStill = 0.5f; // seconds of it, then it is over

typedef struct Gait {
    const Clip *clip;
    const Driven *driven;
    const Track *way, *turn;  // null for none
    uint32_t first, count;    // its crossings
    uint32_t rests_from;      // the pose from which both feet stay down to its end
    float turns;              // how far it turns them in all
    bool turns_foot[2];       // turning them round where they stand, whether it turns the left and the right on the ground
} Gait;

// ---- What a clip does with them as a whole ----

static float end_of(const Gait *gait) { return gait->clip->head->length; }

// Two keys, and the share of the second, at so many seconds.
static float find_keys(const Gait *gait, const Track *track, float seconds, const float **from, const float **to)
{
    uint32_t last = track->head->keys - 1, numbers = numbers_in_key(track->head->moves);
    float frame = between(0, seconds, end_of(gait)) * gait->clip->head->rate;
    uint32_t before = frame < (float)last ? (uint32_t)frame : last, after = before < last ? before + 1 : last;
    *from = &track->keys[(size_t)before * numbers];
    *to = &track->keys[(size_t)after * numbers];
    return frame - (float)before;
}

static Vector way_at(const Gait *gait, float seconds)
{
    const float *a, *b;
    if (!gait->way)
        return (Vector){};
    float share = find_keys(gait, gait->way, seconds, &a, &b);
    return (Vector){a[0] + (b[0] - a[0]) * share, 0, a[2] + (b[2] - a[2]) * share};
}

static float turn_at(const Gait *gait, float seconds)
{
    const float *a, *b;
    if (!gait->turn)
        return 0;
    float share = find_keys(gait, gait->turn, seconds, &a, &b);
    float from = 2 * atan2f(a[1], a[3]), by = way_round(2 * atan2f(b[1], b[3]) - from);
    return from + by * share;
}

// How far they go between two moments, as seen by them at the first. Before its beginning and beyond its end one that goes round goes on.
static Vector goes(const Gait *gait, float from, float to)
{
    Vector way = from_to(way_at(gait, from), way_at(gait, to));
    float length = end_of(gait);
    if (gait->clip->head->goes_round && to > length)
        way = sum(way, way_at(gait, to - length));
    if (gait->clip->head->goes_round && to < 0)
        way = from_to(from_to(way_at(gait, to + length), way_at(gait, length)), way);
    return turned(turn_about_up(-turn_at(gait, from)), way);
}

static bool is_down(const Gait *gait, float seconds, int side)
{
    uint32_t pose = (uint32_t)fmaxf(seconds * gait->clip->head->rate, 0), poses = gait->driven->head->poses;
    return gait->driven->marks[pose < poses ? pose : poses - 1] >> side & 1;
}

// The pose they are in at that moment, as the game counts them.
static uint32_t pose_at(const Gait *gait, float seconds)
{
    uint32_t pose = (uint32_t)fmaxf(floorf(seconds * gait->clip->head->rate + 1e-3f), 0), poses = gait->driven->head->poses;
    return pose < poses ? pose : poses - 1;
}

static uint32_t hips_of(const Character *character) { return (uint32_t)character->bones[character->driving->legs[0][0]].parent; }

// Has the first bone lie in the middle and what hangs on it carry where it was instead. What a clip goes and turns is in both, the one
// against the other: gone over one by one from one clip to the next, they would swing the figure far about.
static void hand_down(const Character *character, Pose *pose)
{
    for (uint32_t i = 0; i < character->bone_count; i++) {
        int32_t on = character->bones[i].parent;
        if (on < 0 || character->bones[on].parent >= 0 || (uint32_t)on == hips_of(character))
            continue;
        const Placement *first = &pose->placed[on];
        Placement *bone = &pose->placed[i];
        bone->position = sum(first->position, turned(first->rotation, bone->position));
        bone->rotation = both(first->rotation, bone->rotation);
    }
    for (uint32_t i = 0; i < character->bone_count; i++)
        if (character->bones[i].parent < 0 && i != hips_of(character)) {
            pose->placed[i].position = (Vector){};
            pose->placed[i].rotation = (Quaternion){.w = 1};
        }
}

static Moment moment_of(const Gait *gait, float seconds)
{
    float length = end_of(gait);
    if (gait->clip->head->goes_round)
        seconds = seconds < 0 ? seconds + length : seconds >= length ? seconds - length : seconds;
    return (Moment){gait->clip, between(0, seconds, length), 1, gait->driven};
}

// How they are at that moment, over the middle of the stage and facing the front.
static void take_pose(const Driving *driving, const Gait *gait, float seconds, Pose *pose)
{
    Moment moment = moment_of(gait, seconds);
    pose_take(&driving->character, &moment, pose);
    pose_turn(&driving->character, -pose->turn, pose);
    hand_down(&driving->character, pose);
    pose->turn = 0;
    if (!gait->clip->head->fights)
        pose_put_away(&driving->character, pose);
}

// ---- Made once ----

static void know_clip(const Character *character, uint32_t number, Gait *gait)
{
    const Driven *driven = &character->driven[number];
    *gait = (Gait){.clip = &character->clips[driven->head->clip], .driven = driven, .rests_from = driven->head->poses};
    for (uint32_t i = 0; i < gait->clip->track_count; i++) {
        const Track *track = &gait->clip->tracks[i];
        if (track->head->moves == TRACK_WAY)
            gait->way = track;
        if (track->head->moves == TRACK_TURN)
            gait->turn = track;
    }
    gait->turns = turn_at(gait, end_of(gait));
    while (gait->rests_from && driven->marks[gait->rests_from - 1] == 3)
        gait->rests_from--;
    while (gait->first < character->driving->crossings && character->crossings[gait->first].from < number)
        gait->first++;
    while (gait->first + gait->count < character->driving->crossings && character->crossings[gait->first + gait->count].from == number)
        gait->count++;
}

// Whether the clip turns that foot while it is down by more than one may be off that stays as it came down. That is the foot they turn on, and
// with some the other as well, once they have set it down again.
static bool turns_foot(Driving *driving, const Gait *gait, int side)
{
    const Character *character = &driving->character;
    float came_down = 0, furthest = 0;
    bool was_down = false;
    for (uint32_t pose = 0; pose < gait->driven->head->poses; pose++) {
        bool down = gait->driven->marks[pose] >> side & 1;
        if (down) {
            pose_take(character, &(Moment){.clip = gait->clip, .seconds = between(0, (float)pose / gait->clip->head->rate, end_of(gait))}, &driving->now);
            float now = feet_lies(character, &driving->now, side);
            came_down = was_down ? came_down : now;
            furthest = fmaxf(furthest, fabsf(way_round(now - came_down)));
        }
        was_down = down;
    }
    return furthest > feet_may_lie_off(character->driving);
}

bool driving_can(const Character *character) { return character->driving->clips; }

bool driving_create(const Character *character, Driving *driving)
{
    *driving = (Driving){.character = *character};
    uint32_t count = character->driving->clips;
    driving->gaits = calloc((size_t)count + 1, sizeof *driving->gaits);
    if (!driving->gaits || !pose_create(character, &driving->now) || !pose_create(character, &driving->before) ||
        !pose_create(character, &driving->here) || !pose_create(character, &driving->there) || !pose_create(character, &driving->leaving)) {
        driving_free(driving);
        return false;
    }
    for (uint32_t i = 0; i < count; i++) {
        Gait *gait = &driving->gaits[i];
        know_clip(character, i, gait);
        for (int side = 0; side < 2 && gait->driven->head->kind == DRIVEN_TURNS_ROUND; side++)
            gait->turns_foot[side] = turns_foot(driving, gait, side);
    }
    return true;
}

void driving_free(Driving *driving)
{
    free(driving->gaits);
    pose_free(&driving->now);
    pose_free(&driving->before);
    pose_free(&driving->here);
    pose_free(&driving->there);
    pose_free(&driving->leaving);
    *driving = (Driving){};
}

size_t driving_state_size(const Character *character)
{
    return sizeof(DrivingState) + character->bone_count * (sizeof(LeftOver) + sizeof(Placement) + sizeof(bool) + sizeof(char)) +
           character->shape_count * sizeof(float[3]);
}

// What is left over of each shape, and how fast that was changing.
static float (*shapes_of(const Character *character, const DrivingState *state))[2]
{
    return (void *)&((DrivingState *)state)->left[character->bone_count];
}

// How they were as they left the last clip, and how much of each shape there was.
static Placement *held_of(const Character *character, const DrivingState *state)
{
    return (void *)&shapes_of(character, state)[character->shape_count];
}
static float *held_shapes_of(const Character *character, const DrivingState *state)
{
    return (void *)&held_of(character, state)[character->bone_count];
}

// The bones that are held so though the clip they left plays on: what swings in it and is keyed in the next.
static bool *kept_of(const Character *character, const DrivingState *state)
{
    return (void *)&held_shapes_of(character, state)[character->shape_count];
}

// Of each bone what becomes of the weapon on it as they go over (Weapon).
static char *weapons_of(const Character *character, const DrivingState *state)
{
    return (void *)&kept_of(character, state)[character->bone_count];
}

// ---- Mixing the clip they leave into the next ----

// How much of the clip they are in there is so long ago, against the one they left: as the game does it, more and more of it by the same
// amount each second, until there is nothing else.
static float share_of_next(const DrivingState *state, float ago)
{
    float since = state->since - ago;
    return state->blend > 0 && since < state->blend ? fmaxf(since, 0) / state->blend : 1;
}

// How the clips have them so long ago, over the middle of the stage and facing the front: the one they are in, and the one they left mixed
// into it.
static void take_clips(Driving *driving, const DrivingState *state, float ago, Pose *pose)
{
    const Character *character = &driving->character;
    take_pose(driving, &driving->gaits[state->now], state->seconds - ago, pose);
    float share = share_of_next(state, ago);
    if (share >= 1)
        return;
    const Placement *held = held_of(character, state);
    const float *held_shapes = held_shapes_of(character, state);
    const bool *kept = kept_of(character, state);
    const char *weapons = weapons_of(character, state);
    bool plays_on = state->from >= 0;
    if (plays_on)
        take_pose(driving, &driving->gaits[state->from], state->from_seconds - ago, &driving->leaving);
    for (uint32_t i = 0; i < character->bone_count; i++) {
        Placement was = plays_on && !kept[i] ? driving->leaving.placed[i] : held[i], *bone = &pose->placed[i];
        pose_hold_weapon(weapons[i], &was, bone);
        bone->position = mixed_vector(was.position, bone->position, share);
        bone->rotation = mixed_turn(was.rotation, bone->rotation, share);
        bone->scale = mixed_vector(was.scale, bone->scale, share);
    }
    for (uint32_t i = 0; i < character->shape_count; i++) {
        float was = plays_on ? driving->leaving.shapes[i] : held_shapes[i];
        pose->shapes[i] = was + (pose->shapes[i] - was) * share;
    }
}

// How far the clips take them from now to so many seconds later, or before, as seen by them now; and how far round.
static Vector goes_by(const Driving *driving, const DrivingState *state, float later)
{
    Vector way = goes(&driving->gaits[state->now], state->seconds, state->seconds + later);
    float share = share_of_next(state, -later / 2);
    if (share >= 1)
        return way;
    Vector was = state->from < 0 ? (Vector){} : goes(&driving->gaits[state->from], state->from_seconds, state->from_seconds + later);
    return mixed_vector(was, way, share);
}

static float turns_by(const Driving *driving, const DrivingState *state, float later)
{
    const Gait *gait = &driving->gaits[state->now];
    float by = way_round(turn_at(gait, state->seconds + later) - turn_at(gait, state->seconds)), share = share_of_next(state, -later / 2);
    if (share >= 1 || state->from < 0)
        return by * share;
    const Gait *from = &driving->gaits[state->from];
    return by * share + way_round(turn_at(from, state->from_seconds + later) - turn_at(from, state->from_seconds)) * (1 - share);
}

// Whether the clip has that foot down so many seconds later, and it is held there. While two clips are mixed none is: the game holds no foot
// (its controller has no IK on feet), and one that both have down goes from where the one has it to where the other has.
static bool has_down(const Driving *driving, const DrivingState *state, float later, int side)
{
    return share_of_next(state, -later) >= 1 && is_down(&driving->gaits[state->now], state->seconds + later, side);
}

// ---- How they are seen ----

static Vector added(Vector a, Vector left, float share, Vector changing, float by)
{
    return sum(a, sum(scaled(left, share), scaled(changing, by)));
}

// As they were seen so long ago, as seen by them now: over the middle of the stage and facing the front. Their feet are still where the
// clips have them.
static void take_seen(Driving *driving, const DrivingState *state, float ago, Pose *pose)
{
    const Character *character = &driving->character;
    take_clips(driving, state, ago, pose);
    float since = state->passing - ago;
    if (since < kFadeInPassing) {
        // From what was left over and how fast it was changing, down to nothing, and to changing no more.
        float gone = since / kFadeInPassing, share = 1 - gone * gone * (3 - 2 * gone);
        float by = kFadeInPassing * gone * (1 - gone) * (1 - gone);
        for (uint32_t i = 0; i < character->bone_count; i++) {
            const LeftOver *left = &state->left[i];
            Placement *bone = &pose->placed[i];
            bone->position = added(bone->position, left->by.position, share, left->changing.position, by);
            bone->rotation = whole(both(bone->rotation, turn_about(added((Vector){}, left->by.turn, share, left->changing.turn, by))));
            bone->scale = added(bone->scale, left->by.scale, share, left->changing.scale, by);
        }
        const float(*shapes)[2] = shapes_of(character, state);
        for (uint32_t i = 0; i < character->shape_count; i++)
            pose->shapes[i] = between(0, pose->shapes[i] + shapes[i][0] * share + shapes[i][1] * by, 1);
    }
    if (ago > 0)
        pose_shift(character, goes_by(driving, state, -ago), pose);
}

static void set_down(const Character *character, Spot spot, Pose *pose)
{
    pose_turn(character, spot.turned, pose);
    pose_shift(character, (Vector){spot.x, 0, spot.z}, pose);
}

void driving_take(Driving *driving, const DrivingState *state, float ago, Pose *pose)
{
    take_seen(driving, state, ago, pose);
    set_down(&driving->character, state->spot, pose);
    feet_place(&driving->character, &state->feet, pose);
    pose->way = (Vector){};
}

// ---- What is left over as they are first asked ----

static Apart apart(const Placement *one, const Placement *other)  // how far the one is from the other
{
    return (Apart){from_to(other->position, one->position), axis_of(both(back(other->rotation), one->rotation)), from_to(other->scale, one->scale)};
}

// What is seen now, which was the other so many seconds ago, and the first clip does not have; nor so many seconds later.
static void leave_over(Driving *driving, float ago, float later, DrivingState *state)
{
    const Character *character = &driving->character;
    const Pose *now = &driving->now, *before = &driving->before, *here = &driving->here, *there = &driving->there;
    hand_down(character, &driving->now);
    hand_down(character, &driving->before);
    hand_down(character, &driving->there);
    for (uint32_t i = 0; i < character->bone_count; i++) {
        LeftOver *left = &state->left[i];
        *left = (LeftOver){};
        if (pose_lacks_weapon(character, now, i))
            continue;
        left->by = apart(&now->placed[i], &here->placed[i]);
        if (ago <= 0)
            continue;
        Apart was = apart(&now->placed[i], &before->placed[i]), goes_on = apart(&there->placed[i], &here->placed[i]);
        left->changing = (Apart){
            from_to(scaled(goes_on.position, 1 / later), scaled(was.position, 1 / ago)),
            from_to(scaled(goes_on.turn, 1 / later), scaled(was.turn, 1 / ago)),
            from_to(scaled(goes_on.scale, 1 / later), scaled(was.scale, 1 / ago)),
        };
    }
    float(*shapes)[2] = shapes_of(character, state);
    for (uint32_t i = 0; i < character->shape_count; i++) {
        shapes[i][0] = now->shapes[i] - here->shapes[i];
        shapes[i][1] = ago <= 0 ? 0 : (now->shapes[i] - before->shapes[i]) / ago - (there->shapes[i] - here->shapes[i]) / later;
    }
}

// The one of the clips they can stand by that this is; or else the first.
static uint32_t stands_by(const Driving *driving, const Clip *clip)
{
    for (uint32_t i = 1; i < driving->character.driving->clips; i++)
        if (driving->gaits[i].driven->head->kind == DRIVEN_STANDS && driving->gaits[i].clip == clip)
            return i;
    return 0;
}

const Clip *driving_stands_by(const Driving *driving, const Clip *clip) { return driving->gaits[stands_by(driving, clip)].clip; }

const Clip *driving_stands_in_fight(const Driving *driving)
{
    for (uint32_t i = 0; i < driving->character.driving->clips; i++)
        if (driving->gaits[i].driven->head->kind == DRIVEN_STANDS && driving->gaits[i].clip->head->fights)
            return driving->gaits[i].clip;
    return nullptr;
}

void driving_begin(Driving *driving, const Clip *clip, Spot spot, const Pose *now, const Pose *near, float ago, DrivingState *state)
{
    const Character *character = &driving->character;
    *state = (DrivingState){.asked.way = spot.turned, .let_go = 1, .round = 1, .entered = 1, .now = stands_by(driving, clip), .spot = spot, .from = -1};
    pose_copy(character, now, &driving->now);
    pose_copy(character, near, &driving->before);
    const Gait *gait = &driving->gaits[state->now];
    take_pose(driving, gait, 0, &driving->here);
    take_pose(driving, gait, kMoment, &driving->there);
    pose_shift(character, goes(gait, 0, kMoment), &driving->there);
    pose_place(character, &driving->now);
    leave_over(driving, ago, kMoment, state);
    set_down(character, spot, &driving->now);
    state->feet = feet_begin(character, &driving->now);
}

// The clip in which they go round and round at that pace, in a fight or as every day; null if there is none.
static const Gait *stride_at(const Driving *driving, Pace pace, bool fights)
{
    for (uint32_t i = 0; i < driving->character.driving->clips; i++) {
        const Gait *gait = &driving->gaits[i];
        if (gait->driven->head->kind == DRIVEN_GOES && gait->driven->head->pace == pace && gait->clip->head->goes_round && gait->clip->head->fights == fights)
            return gait;
    }
    return nullptr;
}

// The same in a fight, or another there: not every character has them all.
static const Gait *stride_in_fight(const Driving *driving, Pace pace)
{
    const Gait *gait = stride_at(driving, pace, true);
    gait = gait ? gait : stride_at(driving, PACE_RUN, true);
    return gait ? gait : stride_at(driving, PACE_SPRINT, true);
}

// As far into that stride as they are into the clip they are in, if that is one.
static float same_share(const Gait *left, float seconds, const Gait *gait)
{
    bool strides = left->driven->head->kind == DRIVEN_GOES && left->clip->head->goes_round;
    return strides ? seconds / end_of(left) * end_of(gait) : 0;
}

bool driving_goes_into_fight(const Driving *driving, const DrivingState *state, Crossing *crossing)
{
    const Gait *gait = state->asked.goes ? stride_in_fight(driving, state->asked.pace) : nullptr;
    if (!gait)
        return false;
    *crossing = (Crossing){.from = state->now, .to = (uint32_t)(gait - driving->gaits), .start = same_share(&driving->gaits[state->now], state->seconds, gait), .blend = kIntoFight};
    return true;
}

bool driving_go_on(Driving *driving, const Driving *others, const DrivingState *was, DrivingState *state)
{
    const Character *character = &driving->character;
    const Gait *left = &others->gaits[was->now], *gait = was->asked.goes && left->clip->head->fights ? stride_in_fight(driving, was->asked.pace) : nullptr;
    if (!gait && was->asked.goes)
        gait = stride_at(driving, was->asked.pace, false);
    if (!gait)
        return false;
    memset(state, 0, driving_state_size(character));
    *state = (DrivingState){.asked = was->asked, .now = (uint32_t)(gait - driving->gaits), .seconds = same_share(left, was->seconds, gait),
        .round = 1, .entered = 1, .spot = was->spot, .from = -1, .passing = kFadeInPassing};
    take_pose(driving, gait, state->seconds, &driving->now);
    set_down(character, state->spot, &driving->now);
    state->feet = feet_begin(character, &driving->now);
    return true;
}

// ---- What they do next ----

static const Gait *gait_named(const Driving *driving, const char *state)
{
    const Character *character = &driving->character;
    for (uint32_t i = 0; i < character->driving->clips; i++)
        if (driving->gaits[i].clip->head->fights && !strcmp(character->driven[i].head->state.text, state))
            return &driving->gaits[i];
    return nullptr;
}

bool driving_has_state(const Character *character, const char *state)
{
    for (uint32_t i = 0; i < character->driving->clips; i++)
        if (character->clips[character->driven[i].head->clip].head->fights && !strcmp(character->driven[i].head->state.text, state))
            return true;
    return false;
}

// What the key asks for that waits. Once they have gone over for just that it no longer does. One that is held can lead on while another waits: that one is not answered by it.
static uint32_t asked_for(const DrivingState *state) { return state->pressed != PRESS_WHICHEVER_SPECIAL ? state->pressed : state->special ? state->special : PRESS_SPECIAL; }

// The same as it is for who comes in: a heavy blow, if they can meet none, is the same as the light one to who meets none.
static uint32_t waits_for(const Character *character, uint32_t waits)
{
    return waits == PRESS_HEAVY_BLOW && !driving_answers(character, PRESS_HEAVY_BLOW) ? PRESS_COUNTER : waits;
}

bool driving_come_in(Driving *driving, const DrivingState *was, const char *called, float start, float later, Press answers, DrivingState *state)
{
    const Character *character = &driving->character;
    const Gait *gait = gait_named(driving, called);
    if (!gait)
        return false;
    memset(state, 0, driving_state_size(character));
    *state = (DrivingState){.asked = was->asked, .let_go = was->let_go, .now = (uint32_t)(gait - driving->gaits), .seconds = start - later, .round = 1, .entered = 1, .from_start = start,
        .spot = was->spot, .acts = was->asked.way, .pressed = waits_for(character, asked_for(was) == answers ? 0 : was->pressed), .special = was->special, .answers = answers, .attack_held = was->attack_held, .mashes = was->mashes, .since = -later, .from = -1, .passing = kFadeInPassing};
    Vector way = turned(turn_about_up(state->spot.turned), goes(gait, start - later, start));
    state->spot.x -= way.x;
    state->spot.z -= way.z;
    take_pose(driving, gait, state->seconds, &driving->now);
    set_down(character, state->spot, &driving->now);
    state->feet = feet_begin(character, &driving->now);
    return true;
}

void driving_ask(DrivingState *state, Asked asked)
{
    if (state->asked.holds_attack != asked.holds_attack) {
        state->attack_held = 0;
        state->wish = 0;  // so that a crossing is chosen anew
    }
    state->asked.holds_attack = asked.holds_attack;
    state->asked.holds = asked.holds;
    if (asked.goes) {
        state->asked = asked;
        state->let_go = 0;
    }
    state->asked.goes = asked.goes;
}

void driving_press(DrivingState *state, Press press)
{
    state->pressed = press;
    if (press == PRESS_ATTACK)
        state->mashes = kMashes;
    state->wish = 0;  // so that a crossing is chosen anew
}

void driving_say_special(DrivingState *state, Press press)
{
    if (state->special == press)
        return;
    state->special = press;
    if (state->pressed == PRESS_WHICHEVER_SPECIAL)
        state->wish = 0;  // what they were to do for it may be something else now
}

bool driving_answers(const Character *character, Press press)
{
    for (uint32_t i = 0; i < character->driving->crossings; i++)
        if (character->crossings[i].pressed == press)
            return true;
    return false;
}

// How much further they would have to turn once the clip they are in has turned them; to the right, or the left if it is below 0.
static float still_to_turn(const Driving *driving, const DrivingState *state)
{
    const Gait *gait = &driving->gaits[state->now];
    float way = gait->driven->head->kind == DRIVEN_ACTS ? state->acts : state->asked.way;
    return way_round(way - state->spot.turned - way_round(gait->turns - turn_at(gait, state->seconds)));
}

// Whether the clip can be left for that from the pose they are in now, without a key pressed for it.
static bool can(const Driving *driving, const DrivingState *state, uint32_t wish)
{
    const Gait *gait = &driving->gaits[state->now];
    uint32_t pose = pose_at(gait, state->seconds);
    for (uint32_t i = 0; i < gait->count; i++) {
        const Crossing *crossing = &driving->character.crossings[gait->first + i];
        if (crossing->when & wish && !crossing->pressed && !crossing->only && crossing->first <= pose && pose <= crossing->last)
            return true;
    }
    return false;
}

// Whether they are to be turned further round where they stand before they may go on. Where the controller names the pose from which on they
// may, it is that one. If it lets them go at any, the game's code has them stay until the clip has turned them.
static bool turns_on(const Driving *driving, const DrivingState *state)
{
    const Gait *gait = &driving->gaits[state->now];
    if (gait->driven->head->kind != DRIVEN_TURNS_ROUND || turn_at(gait, state->seconds) / gait->turns >= 0.999f)
        return false;
    for (uint32_t i = 0; i < gait->count; i++) {
        const Crossing *crossing = &driving->character.crossings[gait->first + i];
        if (crossing->when & WISH_WALK && !crossing->pressed)  // a key takes them away at any pose
            return crossing->first == 0;
    }
    return true;
}

static uint32_t wish_of(const Driving *driving, const DrivingState *state)
{
    const DrivingHead *numbers = driving->character.driving;
    const Asked *asked = &state->asked;
    if (!asked->goes && state->let_go > kLetsGo)
        return asked->holds && driving->gaits[state->now].clip->head->fights ? WISH_STAND_HOLDING : WISH_STAND;
    float still = still_to_turn(driving, state);
    if (turns_on(driving, state))
        return driving->gaits[state->now].turns < 0 ? WISH_TURN_LEFT : WISH_TURN_RIGHT;
    if (asked->pace == PACE_WALK) {
        uint32_t turn = still < 0 ? WISH_TURN_LEFT : WISH_TURN_RIGHT;
        return fabsf(still) > numbers->turns_round_from && can(driving, state, turn) ? turn : WISH_WALK;
    }
    if (fabsf(still) > numbers->turns_back_from && can(driving, state, WISH_TURN_BACK))
        return WISH_TURN_BACK;
    return asked->pace == PACE_RUN ? WISH_RUN : WISH_SPRINT;
}

// Finds where they are to leave the clip for that, as the game does: the first crossing that may be taken, at the first moment that it
// may; of two at once, the one the game tries first.
static void choose(const Driving *driving, uint32_t wish, DrivingState *state)
{
    const Gait *gait = &driving->gaits[state->now];
    const Crossing *crossings = &driving->character.crossings[gait->first];
    float rate = gait->clip->head->rate, length = end_of(gait), soonest = INFINITY;
    int rounds = gait->clip->head->goes_round ? 2 : 1;
    state->wish = 0;
    for (uint32_t i = 0; i < gait->count; i++) {
        const Crossing *crossing = &crossings[i];
        if (!(crossing->when & wish) || (crossing->pressed && crossing->pressed != asked_for(state)))
            continue;
        uint32_t clips = driving->character.driving->clips;
        if (crossing->to >= clips && !(driving->open >> (crossing->to - clips) & 1))
            continue;
        if (crossing->only & ONLY_WHO_WAS_BEFORE && !(driving->came_after >> (crossing->to - clips) & 1))
            continue;
        if (crossing->only & ONLY_HOLDING_ATTACK && !state->asked.holds_attack)
            continue;
        float earliest = state->seconds + fmaxf((float)crossing->played / rate - state->since, 0);
        if (crossing->only & ONLY_HOLDING_ATTACK)
            earliest = fmaxf(earliest, state->seconds + kHolds - state->attack_held);
        if (crossing->only & ONLY_NOT_MASHING)
            earliest = fmaxf(earliest, state->seconds + state->mashes);
        for (int round = 0; round < rounds; round++) {
            float from = (float)crossing->first / rate + (float)round * length, to = (float)(crossing->last + 1) / rate + (float)round * length;
            float at = crossing->exits ? from : fmaxf(from, earliest);
            if (crossing->exits ? at < earliest - 1e-5f : at >= to)
                continue;
            if (at < soonest) {
                soonest = at;
                state->wish = wish;
                state->crossing = gait->first + i;
                state->due = at;
            }
            break;
        }
    }
}

// How long until they leave the clip they are in.
float driving_due_in(const Driving *driving, DrivingState *state)
{
    uint32_t wish = wish_of(driving, state);
    if (state->wish != wish)
        choose(driving, wish, state);
    return state->wish ? fmaxf(state->due - state->seconds, 0) : INFINITY;
}

Press driving_answered_by(const Crossing *crossing) { return crossing->only & ONLY_HOLDING_ATTACK ? PRESS_ATTACK : crossing->pressed; }

const Crossing *driving_crossing(const Driving *driving, const DrivingState *state) { return &driving->character.crossings[state->crossing]; }

const WayOut *driving_leads_out(const Driving *driving, const Crossing *crossing)
{
    uint32_t clips = driving->character.driving->clips;
    return crossing->to < clips ? nullptr : &driving->character.ways_out[crossing->to - clips];
}

// How far into the clip a crossing leads, from so far into the one it leaves.
static float entry_of(const Driving *driving, const Crossing *crossing, float seconds)
{
    const Gait *gait = &driving->gaits[crossing->to];
    float length = end_of(gait), entry = crossing->start + crossing->by * seconds;
    if (gait->clip->head->goes_round)
        return fmodf(fmodf(entry, length) + length, length);
    return between(0, entry, length);
}

// What becomes of each weapon as they go over so far into the next clip. One that is still left over from a clip they were not driven by goes from where it is seen.
static void hand_over_weapons(Driving *driving, const Gait *to, float seconds, const Pose *seen, DrivingState *state)
{
    const Character *character = &driving->character;
    Pose *now = &driving->now, *next = &driving->here;
    Placement *held = held_of(character, state);
    bool *kept = kept_of(character, state);
    for (uint32_t i = 0; i < character->bone_count; i++) {
        if (!character->of_weapons[i] || state->passing >= kFadeInPassing || !memcmp(&state->left[i], &(LeftOver){}, sizeof(LeftOver)))
            continue;
        now->placed[i] = held[i] = seen->placed[i];
        kept[i] = true;
        state->left[i] = (LeftOver){};
    }
    Moment left = driving_moment(driving, state), there = moment_of(to, seconds);
    take_pose(driving, to, seconds, next);
    pose_see(character, &left, now);
    pose_see(character, &there, next);
    pose_place(character, now);
    pose_place(character, next);
    for (uint32_t i = 0; i < character->bone_count; i++)
        weapons_of(character, state)[i] = (char)pose_weapon(character, now, next, i);
}

void driving_cross(Driving *driving, const Crossing *crossing, const Swing *swing, const Pose *seen, DrivingState *state)
{
    const Character *character = &driving->character;
    const Gait *from = &driving->gaits[state->now], *to = &driving->gaits[crossing->to];
    float seconds = entry_of(driving, crossing, state->seconds);

    // What they leave plays on. If they were still mixing two, the game mixes how they were then into the next instead.
    bool mixing = share_of_next(state, 0) < 1;
    take_clips(driving, state, 0, &driving->now);
    Placement *held = held_of(character, state);
    memcpy(held, driving->now.placed, character->bone_count * sizeof *held);
    memcpy(held_shapes_of(character, state), driving->now.shapes, character->shape_count * sizeof(float));
    bool *kept = kept_of(character, state);
    memset(kept, 0, character->bone_count * sizeof *kept);
    swing_handed_over(swing, from->clip, to->clip, kept);
    for (uint32_t i = 0; i < character->bone_count; i++)
        if (kept[i])
            held[i].rotation = seen->placed[i].rotation;
    hand_over_weapons(driving, to, seconds + crossing->blend, seen, state);  // by what is there once they have gone over
    state->from = mixing ? -1 : (int32_t)state->now;
    state->from_seconds = state->seconds;
    state->blend = crossing->blend;

    state->since = 0;
    state->now = crossing->to;
    state->seconds = state->from_start = seconds;
    state->entered++;
    state->answers = driving_answered_by(crossing);
    state->acts = state->asked.way;
    state->pressed = asked_for(state) == state->answers ? 0 : state->pressed;
    state->round = 1;
    state->wish = 0;
    if (to->driven->head->kind == DRIVEN_TURNS_BACK)
        state->turning = 0;
}

// ---- Time passes ----

// Turns them about a foot, or without one about their hips. From one foot to the other that changes where they go all at once: so the
// hips go over to it little by little, and meanwhile the foot is kept where it is by its leg.
static void turn_over(const Vector *foot, Vector hips, float by, float share, float seconds, DrivingState *state)
{
    Spot *spot = &state->spot;
    Quaternion turn = turn_about_up(by);
    Vector goes = foot ? scaled(from_to(hips, sum(*foot, turned(turn, from_to(*foot, hips)))), 1 / seconds) : (Vector){};
    state->carried = sum(state->carried, scaled(from_to(state->carried, goes), share));
    Vector to = sum(sum(hips, turned(turn, from_to(hips, (Vector){spot->x, 0, spot->z}))), scaled(state->carried, seconds));
    *spot = (Spot){to.x, to.z, way_round(spot->turned + by)};
}

static Vector hips(const Character *character, const Pose *pose)
{
    return pose_bone(character, pose, hips_of(character)).position;
}

// Turns them by so much, about the foot they stand on if they are to; and goes on with what is left of turning about one before.
static void turn_by(Driving *driving, float by, bool on_a_foot, float seconds, DrivingState *state)
{
    const Gait *gait = &driving->gaits[state->now];
    const Character *character = &driving->character;
    take_seen(driving, state, 0, &driving->now);
    set_down(character, state->spot, &driving->now);
    float share = gait->driven->head->kind == DRIVEN_TURNS_ROUND ? 1 : 1 - expf(-seconds / kCarries);  // that begins and ends slowly by itself
    int first = gait->turns < 0 ? 1 : 0;  // turning left they turn on the right
    for (int i = 0; i < 2 && on_a_foot; i++) {
        int side = i ? 1 - first : first;
        if (!state->feet.foot[side].down || !has_down(driving, state, 0, side))
            continue;
        Vector place = over_ground(feet_ball(character, &driving->now, side));
        turn_over(&place, over_ground(hips(character, &driving->now)), by, share, seconds, state);
        return;
    }
    turn_over(nullptr, over_ground(hips(character, &driving->now)), by, share, seconds, state);
}

// Turns them towards the way they are to go: a weight on a spring that does not overshoot, worked out for the whole time at once. Let go
// of, they still come round to where they were to go.
static void come_round(Driving *driving, float seconds, DrivingState *state)
{
    const DrivingHead *numbers = driving->character.driving;
    const Gait *gait = &driving->gaits[state->now];
    const DrivenHead *head = gait->driven->head;
    if (head->kind == DRIVEN_ACTS) {  // they do it the way they have begun it, and stay so if they are asked for nothing else
        if (!state->asked.goes)
            state->asked.way = state->acts;
        else if (state->since < numbers->sets_off_for)
            state->acts = state->asked.way;
    }
    float off = still_to_turn(driving, state);
    if (head->kind == DRIVEN_TURNS_BACK || head->kind == DRIVEN_TURNS_ROUND) {
        float gone = turn_at(gait, state->seconds) / gait->turns, next = turn_at(gait, state->seconds + seconds) / gait->turns;
        if (next < 0.999f && head->kind == DRIVEN_TURNS_ROUND) {  // it takes them further round, or less far
            // Asked another way when little of the clip is left, they would be flung round: what then remains they come round after it.
            float most = numbers->at_most[0] * seconds;
            float by = off * between(0, (next - gone) / (1 - gone), 1);
            state->turning = 0;
            if (fabsf(by) > most) {  // and they go on turning as fast as that, so far as they can still come to rest in time
                float rest = fabsf(off) - most, going = fminf(numbers->at_most[0], numbers->quickly[0] * rest);
                state->turning = by < 0 ? -going : going;
                by = by < 0 ? -most : most;
            }
            turn_by(driving, by, true, seconds, state);
            return;
        }
        // Braking before they turn back they stand on both feet: turned further, one of them would be dragged.
        if (next < 0.999f || (head->kind == DRIVEN_TURNS_BACK && has_down(driving, state, 0, 0) && has_down(driving, state, 0, 1)))
            return;
    }
    if (fabsf(off) < 1e-6f && fabsf(state->turning) < 1e-6f && along(state->carried, state->carried) < 1e-8f)
        return;
    bool sets_off = head->kind == DRIVEN_ACTS || (head->kind == DRIVEN_SETS_OFF && state->seconds < numbers->sets_off_for);
    bool comes_to_rest = head->kind == DRIVEN_STANDS || head->kind == DRIVEN_STOPS || head->kind == DRIVEN_TURNS_ROUND;
    int which = sets_off || comes_to_rest ? 0 : 1 + (int)head->pace;
    float quickly = numbers->quickly[which], at_most = numbers->at_most[which];
    // Straight back is as far round one way as the other: they keep to the one they have begun.
    if (fabsf(off) > 2.8f && off * state->turning < 0)
        off += off < 0 ? 2 * kHalfRound : -2 * kHalfRound;
    float most = 2 * at_most / quickly, ahead = between(-most, off, most), left = expf(-quickly * seconds);
    float gathers = (state->turning - quickly * ahead) * seconds, by = ahead + (gathers - ahead) * left;
    state->turning = (state->turning - quickly * gathers) * left;
    turn_by(driving, by, sets_off || comes_to_rest || head->kind == DRIVEN_TURNS_BACK, seconds, state);
}

static bool at_rest(const Gait *gait, const DrivingState *state)
{
    uint32_t kind = gait->driven->head->kind;
    return kind == DRIVEN_STANDS || ((kind == DRIVEN_STOPS || kind == DRIVEN_TURNS_ROUND) &&
        state->seconds * gait->clip->head->rate >= (float)gait->rests_from);
}

static bool glides(const Foot *foot) { return foot->stepping >= 0 && !foot_is_lifted(foot); }

static void hold_feet(Driving *driving, float seconds, DrivingState *state)
{
    const Character *character = &driving->character;
    const Gait *gait = &driving->gaits[state->now];
    take_seen(driving, state, 0, &driving->now);
    take_clips(driving, state, 0, &driving->here);
    set_down(character, state->spot, &driving->now);
    set_down(character, state->spot, &driving->here);
    bool rests = at_rest(gait, state), mixing = share_of_next(state, 0) < 1;
    Tread treads[2];
    for (int side = 0; side < 2; side++) {
        float soon = 0;
        while (soon < kLandsSoon && !has_down(driving, state, soon, side))
            soon += kMoment;
        treads[side] = (Tread){
            .stands = has_down(driving, state, 0, side),
            .lands = soon < kLandsSoon && !mixing,  // a foot comes to where the clips have it as they are mixed, and steps nowhere
            .turns = gait->turns_foot[side] && !rests,
            .ball = feet_ball(character, &driving->here, side),
        };
        if (treads[side].stands || !treads[side].lands)
            continue;
        take_clips(driving, state, -soon, &driving->there);
        pose_shift(character, goes_by(driving, state, soon), &driving->there);
        set_down(character, state->spot, &driving->there);
        treads[side].ball = feet_ball(character, &driving->there, side);
    }
    feet_pass(character, &driving->now, treads, rests && !mixing, seconds, &state->feet);
    const Foot *left = &state->feet.foot[0], *right = &state->feet.foot[1];
    if (rests && (left->down || glides(left)) && (right->down || glides(right))) {  // they come to stand over their feet, and not their feet under them
        float share = (1 - expf(-seconds / kSettles)) / 2;
        state->spot.x += (left->off_x + right->off_x) * share;
        state->spot.z += (left->off_z + right->off_z) * share;
    }
}

void driving_pass(Driving *driving, float seconds, DrivingState *state)
{
    const Gait *gait = &driving->gaits[state->now];
    if (state->wish != WISH_TURN_BACK)  // they go straight on until that clip turns them
        come_round(driving, seconds, state);
    Vector way = turned(turn_about_up(state->spot.turned), goes_by(driving, state, seconds));
    state->spot.turned = way_round(state->spot.turned + turns_by(driving, state, seconds));
    state->spot.x += way.x;
    state->spot.z += way.z;
    float length = end_of(gait);
    state->seconds += seconds;
    if (gait->clip->head->goes_round && state->seconds >= length) {
        state->seconds -= length;
        state->round++;
        state->due -= length;
    }
    if (state->from >= 0) {
        const Gait *from = &driving->gaits[state->from];
        state->from_seconds += seconds;
        if (from->clip->head->goes_round && state->from_seconds >= end_of(from))
            state->from_seconds -= end_of(from);
    }
    state->since += seconds;
    state->passing += seconds;
    state->mashes = fmaxf(state->mashes - seconds, 0);
    if (state->asked.holds_attack)
        state->attack_held += seconds;
    if (!state->asked.goes)
        state->let_go += seconds;
    hold_feet(driving, seconds, state);
}

bool driving_goes(const Driving *driving, const DrivingState *state)
{
    return state->asked.goes || !at_rest(&driving->gaits[state->now], state);
}

bool driving_is_over(const Driving *driving, const DrivingState *state)
{
    return driving->gaits[state->now].driven->head->kind == DRIVEN_STANDS && !state->asked.goes && state->let_go > kLetsGo &&
           state->since > kStandsStill && state->feet.foot[0].down && state->feet.foot[1].down && fabsf(still_to_turn(driving, state)) < 1e-3f;
}

const Clip *driving_clip(const Driving *driving, const DrivingState *state) { return driving->gaits[state->now].clip; }

bool driving_has_down(const Driving *driving, const DrivingState *state, int side)
{
    return has_down(driving, state, 0, side) && !foot_is_lifted(&state->feet.foot[side]);
}

bool driving_is_cut_short(const DrivingState *state) { return state->from < 0 && share_of_next(state, 0) < 1; }

Moment driving_moment(const Driving *driving, const DrivingState *state)
{
    const Gait *gait = &driving->gaits[state->now];
    return (Moment){gait->clip, between(0, state->seconds, end_of(gait)), state->round, gait->driven};
}

// ---- In another outfit ----

void driving_follow(const DrivingState *worn, DrivingState *state)
{
    memcpy(state, worn, offsetof(DrivingState, left));
    state->wish = 0;  // a crossing is chosen by the outfit that is worn, among its own
}
