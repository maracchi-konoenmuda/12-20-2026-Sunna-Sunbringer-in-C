#include "feet.h"

// What goes by their body is in their data (character.h, DrivingHead).
static const float kStepsUp = 0.2f;         // how high a step goes, for each metre it goes
static const float kLowAtRest = 0.25f;    // of the lowest step otherwise: so low is one at rest, when little is to be put right
static const float kLongerAtRest = 1.6f;  // and it takes so many times as long
static const float kGlidesFor = 0.5f;     // seconds that one at rest takes to glide to its place, which is near enough not to be lifted for it
static const float kGlidesRound = 3.5f;   // times what one at rest may be turned by: up to there it turns on its ball instead
static const float kInPlace = 0.001f, kInPlaceRound = 0.01f;  // metres and radians: one at rest that is no further off is where it belongs
static const float kSettled = 0.6f;         // of a step, from which on it is settled where it ends
static const float kSinks = 0.05f;          // seconds in which the hips get most of the way to giving way
static const float kStraight = 0.999f;      // of a leg's length: it reaches no further, unless the clip itself has it straighter

// The joints of a leg on the stage, and how its bones are turned there.
typedef struct Leg {
    Quaternion parent;  // what the thigh hangs on
    Placement thigh, calf, foot, ball;
} Leg;

enum { THIGH, CALF, FOOT, BALL };

static Leg leg_of(const Character *character, const Pose *pose, int side)
{
    const uint32_t *bones = character->driving->legs[side];
    Placement thigh = pose_bone(character, pose, bones[THIGH]), at[4] = {thigh};
    for (int i = CALF; i <= BALL; i++) {
        const Placement *own = &pose->placed[bones[i]];
        at[i] = (Placement){sum(at[i - 1].position, turned(at[i - 1].rotation, own->position)), both(at[i - 1].rotation, own->rotation), own->scale};
    }
    return (Leg){both(thigh.rotation, back(pose->placed[bones[THIGH]].rotation)), thigh, at[CALF], at[FOOT], at[BALL]};
}

// Which way a foot lies as seen from above; only how that changes means anything. It goes by what the foot tips about as it rolls off: that
// stays level, also when the toes point straight down.
static float lies(Quaternion foot)
{
    Vector across = turned(foot, (Vector){0, 0, 1});
    return atan2f(across.x, across.z);
}

// How far a leg reaches.
static float reach_of(const Leg *leg)
{
    float whole = length_of(from_to(leg->thigh.position, leg->calf.position)) + length_of(from_to(leg->calf.position, leg->foot.position));
    return fmaxf(kStraight * whole, length_of(from_to(leg->thigh.position, leg->foot.position)));
}

// How far the hips have to come down for the leg to reach there with its ankle; not above 0 if it does.
static float falls_short(const Leg *leg, Vector ankle)
{
    Vector down = from_to(ankle, leg->thigh.position);
    float length = reach_of(leg), aside = hypotf(down.x, down.z);
    return aside < length ? down.y - sqrtf(length * length - aside * aside) : 0;
}

// Has the ankle go there, or as near as it reaches: the knee bends until the leg is as long as it has to be, then all of it swings there.
static void put_leg(const Character *character, int side, const Leg *leg, Vector ankle, Quaternion foot, Pose *pose)
{
    const uint32_t *bones = character->driving->legs[side];
    Vector hip = leg->thigh.position, knee = leg->calf.position, down = from_to(knee, leg->foot.position);
    float thigh = length_of(from_to(hip, knee)), calf = length_of(down);
    float far = between(0.3f * (thigh + calf), length_of(from_to(hip, ankle)), reach_of(leg));
    float bent = kHalfRound - acosf(between(-1, (thigh * thigh + calf * calf - far * far) / (2 * thigh * calf), 1));
    // All clips bend a knee about its own z alone, 0 being straight. Going by that and not by how the leg lies, a knee that two clips
    // together have all but straight does not snap the other way.
    Quaternion now = pose->placed[bones[CALF]].rotation;
    Vector axis = turned(leg->calf.rotation, (Vector){0, 0, 1});
    Quaternion bends = turn_about(scaled(axis, bent - way_round(2 * atan2f(now.z, now.w))));
    Vector from = normalized(from_to(hip, sum(knee, turned(bends, down)))), to = normalized(from_to(hip, ankle));
    Vector across = cross(from, to);
    Quaternion swings = whole((Quaternion){across.x, across.y, across.z, 1 + along(from, to)});
    Quaternion thigh_turned = both(swings, leg->thigh.rotation), calf_turned = both(swings, both(bends, leg->calf.rotation));
    pose->placed[bones[THIGH]].rotation = whole(both(back(leg->parent), thigh_turned));
    pose->placed[bones[CALF]].rotation = whole(both(back(thigh_turned), calf_turned));
    pose->placed[bones[FOOT]].rotation = whole(both(back(calf_turned), foot));
}

// By how much something gives way that is so far past where it may go. It begins to so much before, so that nothing jerks there.
static float gives_way(float past, float before)
{
    if (past <= -before)
        return 0;
    return past >= before ? past : (past + before) * (past + before) / (4 * before);
}

Feet feet_begin(const Character *character, const Pose *pose)
{
    Feet feet = {};
    for (int side = 0; side < 2; side++) {
        Leg leg = leg_of(character, pose, side);
        Vector ball = leg.ball.position;
        feet.foot[side] = (Foot){.down = ball.y < character->driving->on_the_ground, .stepping = -1, .x = ball.x, .z = ball.z,
            .turned = lies(leg.foot.rotation)};
    }
    return feet;
}

Vector feet_ball(const Character *character, const Pose *pose, int side)
{
    return pose_bone(character, pose, character->driving->legs[side][BALL]).position;
}

float feet_lies(const Character *character, const Pose *pose, int side) { return lies(leg_of(character, pose, side).foot.rotation); }

float feet_may_lie_off(const DrivingHead *numbers) { return kGlidesRound * numbers->turned_at_rest; }

bool foot_is_lifted(const Foot *foot) { return foot->stepping >= 0 && foot->high > 0; }

static void begin_step(const DrivingHead *numbers, float astray, bool at_rest, bool glides, Foot *foot)
{
    foot->stepping = 0;
    foot->from_x = foot->x;
    foot->from_z = foot->z;
    foot->from_turned = foot->turned;
    foot->from_going_x = glides ? 0 : foot->going_x;  // one that glides has come down, and sets out from there
    foot->from_going_z = glides ? 0 : foot->going_z;
    foot->high = glides    ? 0
                 : at_rest ? fminf(kLowAtRest * numbers->lowest_step + kStepsUp * astray, numbers->highest_step)
                           : between(numbers->lowest_step, kStepsUp * astray, numbers->highest_step);
    foot->takes = glides ? kGlidesFor : at_rest ? kLongerAtRest * numbers->step_takes : numbers->step_takes;
    foot->down = false;
}

// From where it was, and as fast as it was going, to where the clip has it: off the ground before it gets anywhere. Before it comes down
// it is settled where that is, however they turn meanwhile.
static void go_on_stepping(Foot *foot, const Tread *tread, float own, bool at_rest, float seconds)
{
    float takes = foot->takes;
    foot->stepping += seconds;
    float gone = fminf(foot->stepping / takes, 1), cubed = gone * gone * gone;
    if (gone < kSettled || at_rest || foot->stepping == seconds) {
        foot->to_x = tread->ball.x;
        foot->to_z = tread->ball.z;
        foot->to_turned = own;
    }
    float share = cubed * (10 + gone * (6 * gone - 15)), goes_on = takes * (gone - cubed * (6 + gone * (3 * gone - 8)));
    foot->x = foot->from_x + (foot->to_x - foot->from_x) * share + foot->from_going_x * goes_on;
    foot->z = foot->from_z + (foot->to_z - foot->from_z) * share + foot->from_going_z * goes_on;
    foot->turned = foot->from_turned + way_round(foot->to_turned - foot->from_turned) * share;
    foot->up = foot->high * 16 * gone * gone * (1 - gone) * (1 - gone);
    if (gone == 1) {
        foot->stepping = -1;
        foot->down = tread->stands;
    }
}

// Has it be no further from where the pose has it than it may be.
static void measure_off(const DrivingHead *numbers, Vector ball, float own, Foot *foot)
{
    foot->off_x = foot->x - ball.x;
    foot->off_z = foot->z - ball.z;
    float far = hypotf(foot->off_x, foot->off_z), share = far > numbers->furthest ? numbers->furthest / far : 1;
    foot->off_x *= share;
    foot->off_z *= share;
    foot->off_turned = between(-numbers->furthest_turned, way_round(foot->turned - own), numbers->furthest_turned);
    foot->x = ball.x + foot->off_x;
    foot->z = ball.z + foot->off_z;
    foot->turned = own + foot->off_turned;
}

void feet_pass(const Character *character, const Pose *pose, const Tread treads[2], bool at_rest, float seconds, Feet *feet)
{
    const DrivingHead *numbers = character->driving;
    float sinks = 0, left = expf(-seconds / numbers->lets_go);
    for (int side = 0; side < 2; side++) {
        Leg leg = leg_of(character, pose, side);
        Vector ball = leg.ball.position;
        Foot *foot = &feet->foot[side];
        const Tread *tread = &treads[side];
        float own = lies(leg.foot.rotation), was_x = foot->x, was_z = foot->z;
        if (foot->stepping >= 0 && !foot_is_lifted(foot) && !at_rest) {  // they are off again: it glides no further
            foot->stepping = -1;
            foot->down = tread->stands;
        }
        foot->lifted = gives_way(fmaxf(numbers->lowest_ball - ball.y, numbers->lowest_ankle - leg.foot.position.y), numbers->comes_down_in);
        if (foot->stepping < 0 && !foot->down) {  // else it stays where it was seen to come down
            foot->x = ball.x + foot->off_x;
            foot->z = ball.z + foot->off_z;
        }
        if (foot->stepping < 0 && (!foot->down || tread->turns))
            foot->turned = own + foot->off_turned;
        // One that is up still has a way to go with the clip until it lands: it is off by as much as it is now.
        float astray = foot->down ? hypotf(tread->ball.x - foot->x, tread->ball.z - foot->z) : hypotf(foot->off_x, foot->off_z);
        // One that is down and is to come down again in a moment, as another clip has it, is not lifted for that.
        bool stands = tread->stands || (foot->down && tread->lands && ball.y < numbers->on_the_ground);
        const Foot *other = &feet->foot[1 - side];
        bool other_steps = other->stepping >= 0, glides = false;
        bool too_far = astray > (!foot->down ? numbers->astray : other_steps ? numbers->left_far : numbers->left_behind);
        if (at_rest && foot->down && !foot_is_lifted(other)) {
            float round = fabsf(way_round(foot->turned - own));
            glides = astray <= numbers->astray_at_rest && round <= feet_may_lie_off(numbers);
            too_far = glides ? astray > kInPlace || round > kInPlaceRound : !other_steps;
        }
        if (foot->stepping >= 0) {
            // It goes on to its end, even if the clip has the foot up meanwhile.
        } else if ((foot->down ? stands : tread->lands && ball.y < numbers->near_the_ground) && too_far) {
            begin_step(numbers, astray, at_rest, glides, foot);
        } else if (!stands || (!foot->down && ball.y >= numbers->on_the_ground)) {
            foot->down = false;  // or not yet down, as it was higher in the clip before
        } else {
            foot->down = true;
        }

        if (foot->stepping >= 0) {
            go_on_stepping(foot, tread, own, at_rest, seconds);
        } else if (foot->down) {
            foot->up *= left;
        } else {
            foot->up *= left;
            foot->x = ball.x + foot->off_x * left;
            foot->z = ball.z + foot->off_z * left;
            foot->turned = own + foot->off_turned * left;
        }
        measure_off(numbers, ball, own, foot);
        if (foot->down) {  // how far the hips have to come down for it
            Vector to_ankle = turned(turn_about_up(foot->off_turned), from_to(ball, leg.foot.position));
            sinks = fmaxf(sinks, falls_short(&leg, sum((Vector){foot->x, ball.y, foot->z}, to_ankle)));
        }
        foot->going_x = (foot->x - was_x) / seconds;
        foot->going_z = (foot->z - was_z) / seconds;
    }
    feet->sunk += (fminf(sinks, numbers->deepest) - feet->sunk) * (1 - expf(-seconds / kSinks));
}

void feet_place(const Character *character, const Feet *feet, Pose *pose)
{
    pose_shift(character, (Vector){0, -feet->sunk, 0}, pose);
    for (int side = 0; side < 2; side++) {
        const Foot *foot = &feet->foot[side];
        // Also where there is nothing to change: two clips together may have a knee bent the wrong way, and where this began or ended
        // to see to it, it would jump. The foot turns about its ball, and goes back up by what the hips came down.
        Leg leg = leg_of(character, pose, side);
        Quaternion round = turn_about_up(foot->off_turned);
        Vector ball = sum(leg.ball.position, (Vector){foot->off_x, feet->sunk + foot->lifted + foot->up, foot->off_z});
        Vector ankle = sum(ball, turned(round, from_to(leg.ball.position, leg.foot.position)));
        put_leg(character, side, &leg, ankle, both(round, leg.foot.rotation), pose);
    }
}
