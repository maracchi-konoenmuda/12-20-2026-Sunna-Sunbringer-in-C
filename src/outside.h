// How far a camera has to stay from the point it looks at so as not to be inside of whoever it looks at, whatever of them is there now:
// it goes by every triangle that is drawn, but for those of a weapon: swung past the camera it would have that leap out and back.
//
// It stays beyond all that lies on its way out from that point, and beside it by as much. What comes from aside, such as an arm, moves it
// before it is there, and the more the nearer it comes: so it never jumps. That depends on nothing but how they are at that moment.
//
// The owner may also have moved the camera past them, and have it look at a point beyond which they are not. Then it stays before all of them by as much.
#pragma once

#include "pose.h"

typedef struct Outside {
    const Character *character;
    Vector *places;    // on the stage, of the vertices of all that is seen
    Vertex *shifted;   // to work with: room for the vertices of any part that has shapes
    Vector middle;     // of all these
    bool known;        // whether the places are those of now
} Outside;

bool outside_create(const Character *character, Outside *outside);  // false if there is no memory for it
void outside_free(Outside *outside);

void outside_moved(Outside *outside);  // they are no longer as they were

// How far that way from the point it has to be. That is not less than wanted, unless it is to be between the point and them: then it is not more.
float outside_distance(Outside *outside, const Pose *pose, Vector point, Vector way, float wanted);
