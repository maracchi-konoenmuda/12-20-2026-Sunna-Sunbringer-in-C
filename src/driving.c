#include "driving.h"

#include <stdlib.h>
#include <string.h>

static const float kHalfRound = 3.14159265f;

// Between one key let go and the next pressed nobody means them to stop: seconds.
static const float kLetsGo = 0.06f;

// Asked to go further round than this, they turn back in their stride; or at a walk turn where they stand, before they set off.
static const float kTurnsBack = 135 * 3.14159265f / 180, kTurnsRound = 60 * 3.14159265f / 180;

static const float kWaitCosts = 0.5f;  // for each pose, against how unlike two poses are
static const float kOnePose = 2;       // so much alike they are one pose: what is left over is not worth carrying on

// Seconds over which what is left over goes away. The game mixes two clips for a tenth to a fifth.
static const float kFade = 0.15f, kFadeAtSpeed = 0.2f, kFadeInPassing = 0.3f;
static const float kSettingOff = 0.3f;  // seconds into a clip for which they turn as from standing
static const float kQuickest = 4;       // times as fast, or as slow, as it is made: no clip is played beyond that
static const float kQuickens = 0.1f;    // seconds in which a clip gets most of the way to another speed
static const float kMoment = 1 / 60.0f;  // by which it is found out how fast something goes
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
} Gait;

static float way_round(float radians) { return remainderf(radians, 2 * kHalfRound); }
static float between(float least, float value, float most) { return fminf(fmaxf(value, least), most); }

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

// How they are at that moment, over the middle of the stage and facing the front.
static void take_pose(const Driving *driving, const Gait *gait, float seconds, Pose *pose)
{
    float length = end_of(gait);
    if (gait->clip->head->goes_round)
        seconds = seconds < 0 ? seconds + length : seconds >= length ? seconds - length : seconds;
    pose_take(&driving->character, &(Moment){gait->clip, between(0, seconds, length), 1}, pose);
    pose_turn(&driving->character, -pose->turn, pose);
    hand_down(&driving->character, pose);
    pose->turn = 0;
}

// ---- Made once ----

static void know_clip(const Character *character, uint32_t number, Gait *gait)
{
    const Driven *driven = &character->driven[number];
    *gait = (Gait){.clip = &character->clips[driven->head->clip], .driven = driven, .rests_from = driven->head->poses};
    for (uint32_t i = 0; i < gait->clip->head->tracks; i++) {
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

bool driving_can(const Character *character) { return character->driving->clips; }

bool driving_create(const Character *character, Driving *driving)
{
    *driving = (Driving){.character = *character};
    uint32_t count = character->driving->clips;
    driving->gaits = calloc((size_t)count + 1, sizeof *driving->gaits);
    if (!driving->gaits || !pose_create(character, &driving->now) || !pose_create(character, &driving->before) ||
        !pose_create(character, &driving->here) || !pose_create(character, &driving->there)) {
        driving_free(driving);
        return false;
    }
    for (uint32_t i = 0; i < count; i++) {
        Gait *gait = &driving->gaits[i];
        know_clip(character, i, gait);
        Vector way = way_at(gait, end_of(gait));
        if (gait->driven->head->kind == DRIVEN_GOES && gait->clip->head->goes_round)
            driving->speeds[gait->driven->head->pace] = hypotf(way.x, way.z) / end_of(gait);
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
    *driving = (Driving){};
}

size_t driving_state_size(const Character *character)
{
    return sizeof(DrivingState) + character->bone_count * sizeof(LeftOver) + character->shape_count * sizeof(float[2]);
}

// What is left over of each shape, and how fast that was changing.
static float (*shapes_of(const Character *character, DrivingState *state))[2] { return (void *)&state->left[character->bone_count]; }

// ---- How they are seen ----

static Vector over_ground(Vector a) { return (Vector){a.x, 0, a.z}; }

static Vector added(Vector a, Vector left, float share, Vector changing, float by)
{
    return sum(a, sum(scaled(left, share), scaled(changing, by)));
}

// As they were seen so long ago, as seen by them now: over the middle of the stage and facing the front. Their feet are still where the
// clips have them.
static void take_seen(const Driving *driving, const DrivingState *state, float ago, Pose *pose)
{
    const Character *character = &driving->character;
    const Gait *gait = &driving->gaits[state->now];
    take_pose(driving, gait, state->seconds - ago * state->quick, pose);
    float since = state->since - ago;
    if (since < state->fade) {
        // From what was left over and how fast it was changing, down to nothing, and to changing no more.
        float gone = since / state->fade, share = 1 - gone * gone * (3 - 2 * gone), by = state->fade * gone * (1 - gone) * (1 - gone);
        Vector foot = state->stands_on < 0 ? (Vector){} : feet_ball(character, pose, state->stands_on);
        for (uint32_t i = 0; i < character->bone_count; i++) {
            const LeftOver *left = &state->left[i];
            Placement *bone = &pose->placed[i];
            bone->position = added(bone->position, left->by.position, share, left->changing.position, by);
            bone->rotation = whole(both(bone->rotation, turn_about(added((Vector){}, left->by.turn, share, left->changing.turn, by))));
            bone->scale = added(bone->scale, left->by.scale, share, left->changing.scale, by);
        }
        const float(*shapes)[2] = shapes_of(character, (DrivingState *)state);
        for (uint32_t i = 0; i < character->shape_count; i++)
            pose->shapes[i] = between(0, pose->shapes[i] + shapes[i][0] * share + shapes[i][1] * by, 1);
        if (state->stands_on >= 0) {
            foot = added(foot, state->foot, share, state->foot_changing, by);
            pose_shift(character, over_ground(from_to(feet_ball(character, pose, state->stands_on), foot)), pose);
        }
    }
    if (ago > 0)
        pose_shift(character, goes(gait, state->seconds, state->seconds - ago * state->quick), pose);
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

// ---- What is left over from one clip to the next ----

static Apart apart(const Placement *one, const Placement *other)  // how far the one is from the other
{
    return (Apart){from_to(other->position, one->position), axis_of(both(back(other->rotation), one->rotation)), from_to(other->scale, one->scale)};
}

static Vector changes(Vector before, Vector now, float seconds) { return scaled(from_to(before, now), 1 / seconds); }

// What is seen now, which was the other so many seconds ago, and the next clip does not have; nor so many seconds later.
static void leave_over(Driving *driving, float ago, float later, DrivingState *state)
{
    const Character *character = &driving->character;
    const Pose *now = &driving->now, *before = &driving->before, *here = &driving->here, *there = &driving->there;
    hand_down(character, &driving->now);
    hand_down(character, &driving->before);
    hand_down(character, &driving->there);
    for (uint32_t i = 0; i < character->bone_count; i++) {
        LeftOver *left = &state->left[i];
        *left = (LeftOver){.by = apart(&now->placed[i], &here->placed[i])};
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
    if (state->stands_on < 0)
        return;
    Vector is = feet_ball(character, now, state->stands_on), to_be = feet_ball(character, here, state->stands_on);
    state->foot = from_to(to_be, is);
    state->foot_changing = ago <= 0 ? (Vector){}
        : from_to(changes(to_be, feet_ball(character, there, state->stands_on), later), changes(feet_ball(character, before, state->stands_on), is, ago));
}

static void take_next(Driving *driving, uint32_t number, float seconds)
{
    const Gait *gait = &driving->gaits[number];
    take_pose(driving, gait, seconds, &driving->here);
    take_pose(driving, gait, seconds + kMoment, &driving->there);
    pose_shift(&driving->character, goes(gait, seconds, seconds + kMoment), &driving->there);
}

void driving_begin(Driving *driving, Spot spot, const Pose *now, const Pose *near, float ago, DrivingState *state)
{
    const Character *character = &driving->character;
    *state = (DrivingState){.let_go = 1, .quick = 1, .round = 1, .spot = spot, .fade = kFadeInPassing, .in_passing = true, .stands_on = -1};
    pose_copy(character, now, &driving->now);
    pose_copy(character, near, &driving->before);
    take_next(driving, 0, 0);
    leave_over(driving, ago, kMoment, state);
    set_down(character, spot, &driving->now);
    state->feet = feet_begin(character, &driving->now);
}

// ---- What they do next ----

void driving_ask(DrivingState *state, Asked asked)
{
    if (asked.goes) {
        state->asked = asked;
        state->let_go = 0;
    }
    state->asked.goes = asked.goes;
}

// How much further they would have to turn once the clip they are in has turned them; to the right, or the left if it is below 0.
static float still_to_turn(const Driving *driving, const DrivingState *state)
{
    const Gait *gait = &driving->gaits[state->now];
    return way_round(state->asked.way - state->spot.turned - way_round(gait->turns - turn_at(gait, state->seconds)));
}

static uint32_t pose_after(const Gait *gait, float seconds) { return (uint32_t)ceilf(fmaxf(seconds * gait->clip->head->rate - 1e-3f, 0)); }

// Whether the clip can be left for that from where it is now.
static bool can(const Driving *driving, const DrivingState *state, uint32_t wish)
{
    const Gait *gait = &driving->gaits[state->now];
    uint32_t pose = pose_after(gait, state->seconds) % gait->driven->head->poses;
    for (uint32_t i = 0; i < gait->count; i++) {
        const Crossing *crossing = &driving->character.crossings[gait->first + i];
        if (crossing->at == pose && crossing->when & wish)
            return true;
    }
    return false;
}

static uint32_t wish_of(const Driving *driving, const DrivingState *state)
{
    const Asked *asked = &state->asked;
    if (!asked->goes && state->let_go > kLetsGo)
        return WISH_STAND;
    float still = still_to_turn(driving, state);
    if (asked->pace == PACE_WALK) {
        uint32_t turn = still < 0 ? WISH_TURN_LEFT : WISH_TURN_RIGHT;
        return fabsf(still) > kTurnsRound && can(driving, state, turn) ? turn : WISH_WALK;
    }
    if (fabsf(still) > kTurnsBack && can(driving, state, WISH_TURN_BACK))
        return WISH_TURN_BACK;
    return asked->pace == PACE_RUN ? WISH_RUN : WISH_SPRINT;
}

// Chooses how they are best to do that: of all crossings within their longest wait the one between the poses most alike, the sooner
// the better. Where there is none yet, the same from the first pose that has one.
static void choose(const Driving *driving, uint32_t wish, DrivingState *state)
{
    const Gait *gait = &driving->gaits[state->now];
    const Crossing *crossings = &driving->character.crossings[gait->first];
    uint32_t poses = gait->driven->head->poses, now = pose_after(gait, state->seconds), least_wait = UINT32_MAX;
    bool round = gait->clip->head->goes_round;
    state->wish = 0;
    for (uint32_t from = 0; !state->wish && from != UINT32_MAX; from = from ? UINT32_MAX : least_wait) {
        float least = INFINITY;
        for (uint32_t i = 0; i < gait->count; i++) {
            const Crossing *crossing = &crossings[i];
            if (!(crossing->when & wish) || (!round && crossing->at < now))
                continue;
            uint32_t ahead = round ? (crossing->at + poses - now % poses) % poses : crossing->at - now;
            if (ahead && ahead < least_wait)
                least_wait = ahead;
            float costs = crossing->unlike + kWaitCosts * (float)ahead;
            if (ahead < from || ahead > from + crossing->wait || costs >= least)
                continue;
            least = costs;
            state->wish = wish;
            state->at = (int32_t)(now + ahead);
            state->to = crossing->to;
            state->entry = crossing->entry;
        }
    }
}

// How long until they leave the clip they are in.
float driving_due_in(const Driving *driving, DrivingState *state)
{
    const Gait *gait = &driving->gaits[state->now];
    uint32_t wish = wish_of(driving, state);
    if (state->wish != wish)
        choose(driving, wish, state);
    if (state->wish)
        return fmaxf((float)state->at / gait->clip->head->rate - state->seconds, 0) / state->quick;
    return gait->clip->head->goes_round ? INFINITY : fmaxf(end_of(gait) - state->seconds, 0) / state->quick;
}

// The foot that they stand on in both; of two, the one they go on standing on for longer. -1 for none.
static int32_t common_foot(const Feet *feet, const Gait *from, float at, const Gait *to, float entry)
{
    int32_t foot = -1;
    uint32_t pose = (uint32_t)(entry * to->clip->head->rate), longest = 0;
    for (int side = 0; side < 2; side++) {
        uint32_t stays = 0;
        while (pose + stays < to->driven->head->poses && to->driven->marks[pose + stays] >> side & 1)
            stays++;
        if (feet->foot[side].down && is_down(from, at, side) && stays > longest) {
            longest = stays;
            foot = side;
        }
    }
    return foot;
}

static Vector hips(const Character *character, const Pose *pose)
{
    return pose_bone(character, pose, hips_of(character)).position;
}

// How fast the clip is to be played: one that turns them back is made for running, and at a sprint they are to go on as fast.
static float quick_for(const Driving *driving, const DrivingState *state)
{
    bool sprints = driving->gaits[state->now].driven->head->kind == DRIVEN_TURNS_BACK && state->asked.pace == PACE_SPRINT;
    return sprints && driving->speeds[PACE_RUN] > 0 ? between(1 / kQuickest, driving->speeds[PACE_SPRINT] / driving->speeds[PACE_RUN], kQuickest) : 1;
}

void driving_cross(Driving *driving, const Swing *swing, const Pose *seen, DrivingState *state)
{
    const Character *character = &driving->character;
    const Gait *from = &driving->gaits[state->now];
    bool chosen = state->wish;
    uint32_t number = chosen ? state->to : (uint32_t)from->driven->head->then, entry = chosen ? state->entry : from->driven->head->entry;
    const Gait *to = &driving->gaits[number];
    float seconds = (float)entry / to->clip->head->rate;
    bool at_speed = from->driven->head->pace == PACE_SPRINT || to->driven->head->pace == PACE_SPRINT || to->driven->head->kind == DRIVEN_TURNS_BACK;

    take_seen(driving, state, 0, &driving->now);
    take_seen(driving, state, kMoment, &driving->before);
    swing_hand_over(swing, from->clip, to->clip, seen, &driving->now);
    swing_hand_over(swing, from->clip, to->clip, seen, &driving->before);
    take_next(driving, number, seconds);

    // The next clip is set down so that the foot they stand on stays where it is, or else that their hips are over the same place.
    int32_t foot = state->in_passing ? -1 : common_foot(&state->feet, from, state->seconds, to, seconds);
    Vector is = foot < 0 ? hips(character, &driving->now) : feet_ball(character, &driving->now, foot);
    Vector to_be = foot < 0 ? hips(character, &driving->here) : feet_ball(character, &driving->here, foot);
    Vector off = over_ground(from_to(to_be, is)), way = turned(turn_about_up(state->spot.turned), off);
    pose_shift(character, scaled(off, -1), &driving->now);
    pose_shift(character, scaled(off, -1), &driving->before);
    state->spot.x += way.x;
    state->spot.z += way.z;

    // Where both clips have them in one pose a foot is just coming down: if its speed were carried on, it would slide.
    float how_far = 0;
    for (uint32_t i = 0; i < from->count && chosen; i++) {
        const Crossing *crossing = &character->crossings[from->first + i];
        if (crossing->at == (uint32_t)state->at % from->driven->head->poses && crossing->to == number && crossing->when & state->wish)
            how_far = crossing->unlike;
    }
    state->stands_on = foot;
    leave_over(driving, how_far > kOnePose || state->in_passing ? kMoment : 0, kMoment, state);
    state->fade = state->in_passing && state->since < state->fade ? kFadeInPassing : at_speed ? kFadeAtSpeed : kFade;
    state->in_passing = state->in_passing && state->since < state->fade;
    state->since = 0;
    state->now = number;
    state->seconds = seconds;
    state->round = 1;
    state->wish = 0;
    state->quick = quick_for(driving, state);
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

// Turns them by so much, about the foot they stand on if they are to; and goes on with what is left of turning about one before.
static void turn_by(Driving *driving, float by, bool on_a_foot, float seconds, DrivingState *state)
{
    const Gait *gait = &driving->gaits[state->now];
    const Character *character = &driving->character;
    take_seen(driving, state, 0, &driving->now);
    set_down(character, state->spot, &driving->now);
    float share = gait->driven->head->kind == DRIVEN_TURNS_ROUND ? 1 : 1 - expf(-seconds / kCarries);  // that begins and ends slowly by itself
    int first = state->stands_on >= 0 ? state->stands_on : gait->turns < 0 ? 1 : 0;  // turning left they turn on the right
    for (int i = 0; i < 2 && on_a_foot; i++) {
        int side = i ? 1 - first : first;
        if (!state->feet.foot[side].down || !is_down(gait, state->seconds, side))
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
    float off = still_to_turn(driving, state);
    if (head->kind == DRIVEN_TURNS_BACK || head->kind == DRIVEN_TURNS_ROUND) {
        float gone = turn_at(gait, state->seconds) / gait->turns, next = turn_at(gait, state->seconds + seconds * state->quick) / gait->turns;
        if (next < 0.999f && head->kind == DRIVEN_TURNS_ROUND) {  // it takes them further round, or less far
            turn_by(driving, off * between(0, (next - gone) / (1 - gone), 1), true, seconds, state);
            return;
        }
        // Braking before they turn back they stand on both feet: turned further, one of them would be dragged.
        if (next < 0.999f || (head->kind == DRIVEN_TURNS_BACK && is_down(gait, state->seconds, 0) && is_down(gait, state->seconds, 1)))
            return;
    }
    if (fabsf(off) < 1e-6f && fabsf(state->turning) < 1e-6f && along(state->carried, state->carried) < 1e-8f)
        return;
    bool sets_off = head->kind == DRIVEN_SETS_OFF && state->seconds < kSettingOff;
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

static void hold_feet(Driving *driving, float seconds, DrivingState *state)
{
    const Character *character = &driving->character;
    const Gait *gait = &driving->gaits[state->now];
    take_seen(driving, state, 0, &driving->now);
    take_pose(driving, gait, state->seconds, &driving->here);
    set_down(character, state->spot, &driving->now);
    set_down(character, state->spot, &driving->here);
    bool turns_round = gait->driven->head->kind == DRIVEN_TURNS_ROUND, rests = at_rest(gait, state);
    Tread treads[2];
    for (int side = 0; side < 2; side++) {
        float soon = 0;
        while (soon < kLandsSoon && !is_down(gait, state->seconds + soon, side))
            soon += kMoment;
        treads[side] = (Tread){
            .stands = is_down(gait, state->seconds, side),
            .lands = soon < kLandsSoon,
            .turns = turns_round && !rests && side == (gait->turns < 0 ? 1 : 0),
            .ball = feet_ball(character, &driving->here, side),
        };
        if (treads[side].stands || !treads[side].lands)
            continue;
        take_pose(driving, gait, state->seconds + soon, &driving->there);
        pose_shift(character, goes(gait, state->seconds, state->seconds + soon), &driving->there);
        set_down(character, state->spot, &driving->there);
        treads[side].ball = feet_ball(character, &driving->there, side);
    }
    feet_pass(character, &driving->now, treads, rests && state->since >= state->fade, seconds, &state->feet);
    const Foot *left = &state->feet.foot[0], *right = &state->feet.foot[1];
    if (rests && left->down && right->down) {  // they come to stand over their feet, and not their feet under them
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
    state->quick += (quick_for(driving, state) - state->quick) * (1 - expf(-seconds / kQuickens));
    float length = end_of(gait), next = state->seconds + seconds * state->quick;
    Vector way = turned(turn_about_up(state->spot.turned), goes(gait, state->seconds, next));
    state->spot.turned = way_round(state->spot.turned + turn_at(gait, next) - turn_at(gait, state->seconds));
    state->spot.x += way.x;
    state->spot.z += way.z;
    state->seconds = next;
    if (gait->clip->head->goes_round && next >= length) {
        state->seconds -= length;
        state->round++;
        state->at -= (int32_t)gait->driven->head->poses;
    }
    state->since += seconds;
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
    return is_down(&driving->gaits[state->now], state->seconds, side) && state->feet.foot[side].stepping < 0;
}

Moment driving_moment(const Driving *driving, const DrivingState *state)
{
    const Gait *gait = &driving->gaits[state->now];
    return (Moment){gait->clip, between(0, state->seconds, end_of(gait)), state->round};
}
