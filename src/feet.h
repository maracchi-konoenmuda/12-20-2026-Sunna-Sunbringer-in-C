// Keeps a foot of somebody who is driven where it came down while the rest of them turns over it or passes into another clip: the leg
// reaches for it, and the hips give way a little. A foot that would have to be too far from where the clip has it is not dragged: it takes
// a quick step. Nor does a foot go through the ground, as it can between two clips that never have it there. Once they are at rest, a foot
// that is only a little off glides to where the clip has it and is not lifted for that: it would bend the knee of a leg that is all but straight.
//
// It changes what it must and no more, and that goes away once the foot is up.
#pragma once

#include "pose.h"

typedef struct Foot {
    bool down;        // it stands, and stays
    float stepping;   // seconds into a quick step, or into gliding; below 0 for none
    float x, z, turned;             // where its ball is on the stage, and which way it lies,
    float off_x, off_z, off_turned; // how far that is from where the pose has it,
    float going_x, going_z;         // and how fast it goes, to the second
    float from_x, from_z, from_turned, from_going_x, from_going_z, high, takes;  // as the quick step began, how high it goes (0: it glides) and for how long,
    float to_x, to_z, to_turned;    // and where it is to end
    float up, lifted;               // metres: for that step, and to stay out of the ground
} Foot;

typedef struct Feet {
    Foot foot[2];  // the left, the right
    float sunk;    // metres by which the hips give way
} Feet;

// What the clip has a foot do.
typedef struct Tread {
    bool stands;
    bool lands;   // or will in a moment
    bool turns;   // also while it stands: the clip turns it on its ball
    Vector ball;  // where the clip alone has it on the stage, or will as it lands
} Tread;

Feet feet_begin(const Character *character, const Pose *pose);  // as that pose has them on the stage
bool foot_is_lifted(const Foot *foot);  // for a quick step

// The ball of a foot in a pose: its left for 0, its right for 1.
Vector feet_ball(const Character *character, const Pose *pose, int side);
// Which way it lies there, in radians: only how that changes means anything. And how far from where a clip has it one may lie that stands and stays there.
float feet_lies(const Character *character, const Pose *pose, int side);
float feet_may_lie_off(const DrivingHead *numbers);

// So many seconds have passed, and they are in that pose on the stage. At rest, a foot goes to where the clip has it much sooner.
void feet_pass(const Character *character, const Pose *pose, const Tread treads[2], bool at_rest, float seconds, Feet *feet);

// Puts the feet of that pose where they are kept.
void feet_place(const Character *character, const Feet *feet, Pose *pose);
