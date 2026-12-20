#include "feet.h"

static const float kFurthest = 0.22f;       // metres that a foot is kept from where the pose has it: then it comes along
static const float kFurthestTurned = 0.8f;  // radians, the same for how it lies
static const float kOnTheGround = 0.05f;    // metres: no higher is the ball of a foot that stands
static const float kNearTheGround = 0.09f;  // and below this one that comes down astray begins to step
static const float kComesDownIn = 0.004f;   // metres above the lowest in which a foot that goes lower is slowed
static const float kStepsUp = 0.2f, kLowestStep = 0.04f, kHighestStep = 0.06f;  // how high a step goes, for each metre it goes
static const float kSettled = 0.6f;         // of a step, from which on it is settled where it ends
static const float kSinks = 0.05f;          // seconds in which the hips get most of the way to giving way
static const float kDeepest = 0.05f;        // metres by which they give way at most
static const float kAstrayAtRest = 0.015f, kTurnedAtRest = 0.1f;
static const float kStraight = 0.999f;      // of a leg's length: it reaches no further, as straight as in any clip
static const float kHalfRound = 3.14159265f;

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

static float length_of(Vector a) { return sqrtf(along(a, a)); }
static float way_round(float radians) { return remainderf(radians, 2 * kHalfRound); }
static float between(float least, float value, float most) { return fminf(fmaxf(value, least), most); }

// Which way a foot lies as seen from above; only how that changes means anything. It goes by what the foot tips about as it rolls off: that
// stays level, also when the toes point straight down.
static float lies(Quaternion foot)
{
    Vector across = turned(foot, (Vector){0, 0, 1});
    return atan2f(across.x, across.z);
}

// How far the hips have to come down for the leg to reach there with its ankle; not above 0 if it does.
static float falls_short(const Leg *leg, Vector ankle)
{
    Vector down = from_to(ankle, leg->thigh.position);
    float length = kStraight * (length_of(from_to(leg->thigh.position, leg->calf.position)) +
                                length_of(from_to(leg->calf.position, leg->foot.position)));
    float aside = hypotf(down.x, down.z);
    return aside < length ? down.y - sqrtf(length * length - aside * aside) : 0;
}

// Has the ankle go there, or as near as it reaches: the knee bends until the leg is as long as it has to be, then all of it swings there.
static void put_leg(const Character *character, int side, const Leg *leg, Vector ankle, Quaternion foot, Pose *pose)
{
    const uint32_t *bones = character->driving->legs[side];
    Vector hip = leg->thigh.position, knee = leg->calf.position, down = from_to(knee, leg->foot.position);
    float thigh = length_of(from_to(hip, knee)), calf = length_of(down);
    float far = between(0.3f * (thigh + calf), length_of(from_to(hip, ankle)), kStraight * (thigh + calf));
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
        feet.foot[side] = (Foot){.down = ball.y < kOnTheGround, .stepping = -1, .x = ball.x, .z = ball.z,
            .turned = lies(leg.foot.rotation)};
    }
    return feet;
}

Vector feet_ball(const Character *character, const Pose *pose, int side)
{
    return pose_bone(character, pose, character->driving->legs[side][BALL]).position;
}

static void begin_step(Foot *foot, float astray)
{
    foot->stepping = 0;
    foot->from_x = foot->x;
    foot->from_z = foot->z;
    foot->from_turned = foot->turned;
    foot->from_going_x = foot->going_x;
    foot->from_going_z = foot->going_z;
    foot->high = between(kLowestStep, kStepsUp * astray, kHighestStep);
    foot->down = false;
}

// From where it was, and as fast as it was going, to where the clip has it: off the ground before it gets anywhere. Before it comes down
// it is settled where that is, however they turn meanwhile.
static void go_on_stepping(Foot *foot, const Tread *tread, float own, float takes, float seconds)
{
    foot->stepping += seconds;
    float gone = fminf(foot->stepping / takes, 1), cubed = gone * gone * gone;
    if (gone < kSettled || foot->stepping == seconds) {
        foot->to_x = tread->ball.x;
        foot->to_z = tread->ball.z;
        foot->to_turned = own;
    }
    float share = cubed * (10 + gone * (6 * gone - 15)), goes_on = takes * (gone - cubed * (6 + gone * (3 * gone - 8)));
    foot->x = foot->from_x + (foot->to_x - foot->from_x) * share + foot->from_going_x * goes_on;
    foot->z = foot->from_z + (foot->to_z - foot->from_z) * share + foot->from_going_z * goes_on;
    foot->turned = foot->from_turned + way_round(foot->to_turned - foot->from_turned) * share;
    foot->up = foot->high * 4 * gone * (1 - gone);
    if (gone == 1) {
        foot->stepping = -1;
        foot->down = tread->stands;
    }
}

// Has it be no further from where the pose has it than it may be.
static void measure_off(Foot *foot, Vector ball, float own)
{
    foot->off_x = foot->x - ball.x;
    foot->off_z = foot->z - ball.z;
    float far = hypotf(foot->off_x, foot->off_z), share = far > kFurthest ? kFurthest / far : 1;
    foot->off_x *= share;
    foot->off_z *= share;
    foot->off_turned = between(-kFurthestTurned, way_round(foot->turned - own), kFurthestTurned);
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
        foot->lifted = gives_way(fmaxf(numbers->lowest_ball - ball.y, numbers->lowest_ankle - leg.foot.position.y), kComesDownIn);
        if (foot->stepping < 0 && !foot->down) {  // else it stays where it was seen to come down
            foot->x = ball.x + foot->off_x;
            foot->z = ball.z + foot->off_z;
        }
        if (foot->stepping < 0 && (!foot->down || tread->turns))
            foot->turned = own + foot->off_turned;
        float astray = hypotf(tread->ball.x - foot->x, tread->ball.z - foot->z);
        // One that is down and is to come down again in a moment, as another clip has it, is not lifted for that.
        bool stands = tread->stands || (foot->down && tread->lands && ball.y < kOnTheGround);
        bool other_steps = feet->foot[1 - side].stepping >= 0;
        bool too_far = astray > (!foot->down ? numbers->astray : other_steps ? numbers->left_far : numbers->left_behind);
        if (at_rest && foot->down && !other_steps)
            too_far = astray > kAstrayAtRest || fabsf(way_round(foot->turned - own)) > kTurnedAtRest;
        if (foot->stepping >= 0) {
            // It goes on to its end, even if the clip has the foot up meanwhile.
        } else if ((foot->down ? stands : tread->lands && ball.y < kNearTheGround) && too_far) {
            begin_step(foot, astray);
        } else if (!stands || (!foot->down && ball.y >= kOnTheGround)) {
            foot->down = false;  // or not yet down, as it was higher in the clip before
        } else {
            foot->down = true;
        }

        if (foot->stepping >= 0) {
            go_on_stepping(foot, tread, own, numbers->step_takes, seconds);
        } else if (foot->down) {
            foot->up *= left;
        } else {
            foot->up *= left;
            foot->x = ball.x + foot->off_x * left;
            foot->z = ball.z + foot->off_z * left;
            foot->turned = own + foot->off_turned * left;
        }
        measure_off(foot, ball, own);
        if (foot->down) {  // how far the hips have to come down for it
            Vector to_ankle = turned(turn_about_up(foot->off_turned), from_to(ball, leg.foot.position));
            sinks = fmaxf(sinks, falls_short(&leg, sum((Vector){foot->x, ball.y, foot->z}, to_ankle)));
        }
        foot->going_x = (foot->x - was_x) / seconds;
        foot->going_z = (foot->z - was_z) / seconds;
    }
    feet->sunk += (fminf(sinks, kDeepest) - feet->sunk) * (1 - expf(-seconds / kSinks));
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
