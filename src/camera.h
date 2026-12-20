// A camera that goes round a point above whoever is on the stage, and always looks at it.
#pragma once

#include "vector.h"

typedef struct Camera {
    float round;     // degrees round the point, 0 to 360: 0 is before whoever stands there, 90 at their right
    float above;     // degrees above it
    float distance;  // metres from it
    float height;    // of the point above the ground, in metres
    Vector over, behind, followed;  // the place on the ground that it is over, what that goes after, and what that goes after in turn
} Camera;

Camera camera_create(void);  // all of whoever stands there is seen, from the front

// A drag of the mouse, in heights of the picture, to the right and downwards: what is seen comes along with it.
void camera_orbit(Camera *camera, float right, float down);
void camera_raise(Camera *camera, float down);  // the camera goes up, without turning, as it is dragged down

void camera_come_closer(Camera *camera, float notches);  // of the mouse's wheel; back if there are less than none

// Goes after whoever moves over the ground, softly, and comes to rest where they do; from near it keeps up more closely.
void camera_follow(Camera *camera, Vector where, float seconds);

float camera_looks(const Camera *camera);    // which way over the ground, in radians from the front, seen from above to the right
Vector camera_eye(const Camera *camera);     // where it is
Vector camera_target(const Camera *camera);  // the point it looks at
float camera_height_of_view(void);           // the angle from the lower to the upper edge, in radians
