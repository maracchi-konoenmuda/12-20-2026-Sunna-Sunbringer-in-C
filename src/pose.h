// How a character is at a moment of a clip: where the bones are, and with them all that hangs on them, and what the face does. They
// stay over the middle of the stage, wherever the clip goes.
#pragma once

#include "clip.h"

typedef struct Pose {
    Matrix *places;     // of each bone on the stage
    float *shapes;      // how much of each shape there is, from 0 to 1
    float *seen;        // of each part, how much of it the clip has seen now, from 0 to 1
    Placement *placed;  // of each bone as seen from its parent: what places are made of
    float blink;        // how far the eyes are shut by a blink, from 0 to 1
    Vector way;         // where the clip has gone to, which is taken off placed
    float turn;         // how far it has turned them round as a whole, in radians, seen from above to the right; placed has that in it
} Pose;

bool pose_create(const Character *character, Pose *pose);  // false if there is no memory for it
void pose_free(Pose *pose);

// All of it but places, and what is seen. Between two frames they are in between. Without a clip they are as they were built.
void pose_take(const Character *character, const Moment *moment, Pose *pose);
void pose_take_shapes(const Moment *moment, Pose *pose);  // of the shapes that the clip moves, how much there is then; all else stays as it is
void pose_see(const Character *character, const Moment *moment, Pose *pose);  // that alone: from a pose's beginning all is seen
void pose_copy(const Character *character, const Pose *from, Pose *to);  // all of it but places

// Turns them round as a whole, in placed, and gives the places that come of placed.
void pose_turn(const Character *character, float radians, Pose *pose);
void pose_place(const Character *character, Pose *pose);

// Puts away, in placed, what is seen in a fight alone, as the clips of one do: outside of it a clip has it at any size.
void pose_put_away(const Character *character, Pose *pose);

// Has the cat in their own model be as it is there, in placed.
void pose_take_cat(const Character *character, const Pose *there, Pose *pose);

// What becomes of the weapon that hangs on a bone, as they go from one pose into another. If only one of the two shows it, it is where that one has it: it
// does not come flying from where it lay unseen, nor go there.
typedef enum Weapon {
    WEAPON_IN_BOTH,  // or in neither; or none hangs on that bone
    WEAPON_COMES,
    WEAPON_GOES,
} Weapon;

bool pose_lacks_weapon(const Character *character, const Pose *pose, uint32_t bone);  // one hangs on it, and is not there: by what is seen, and by the places
Weapon pose_weapon(const Character *character, const Pose *from, const Pose *to, uint32_t bone);
void pose_hold_weapon(Weapon weapon, Placement *from, Placement *to);  // the place and the turn of its bone; its size goes over as all does

// Moves them as a whole, in placed.
void pose_shift(const Character *character, Vector by, Pose *pose);

// Where a bone is, and how it is turned, by placed alone; its scale is its own.
Placement pose_bone(const Character *character, const Pose *pose, uint32_t bone);

// Where on the stage a vertex of a part is.
Vector pose_point(const Pose *pose, const Part *part, const Vertex *vertex);

// Whether the bones that a part hangs on leave it any size now. One that is there in some clips alone, such as a weapon, is built without size, and has it in those.
bool pose_has_size(const Pose *pose, const Part *part);

typedef struct Box {
    Vector low, high;
} Box;

// The smallest box that holds all that is seen of a part, with these seen too (SeenToo). False if that is nothing or nowhere, or there
// is no memory to find out.
bool pose_box(const Character *character, const Pose *pose, uint32_t part, uint32_t too, Box *box);
bool pose_box_without(const Character *character, const Pose *pose, uint32_t part, uint32_t too, const bool *bones, Box *box);  // but for what hangs on any of those
Box box_round(const Box *a, const Box *b);  // the smallest that holds both
