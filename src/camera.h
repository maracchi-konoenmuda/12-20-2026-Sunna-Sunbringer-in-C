// A camera that goes round a point and always looks at it. To begin with that is above the place on the ground where whoever is there
// stands; once a view was picked it is a point of them. With that it goes. It glides and follows by its own time, whatever becomes of theirs.
#pragma once

#include "vector.h"

#include <stdint.h>

typedef enum View {
    VIEW_STAGE,  // as at the start: wherever they go, but not as they move there
    VIEW_WHOLE,  // all of them, from the front
    VIEW_UPPER,  // from the waist up
    VIEW_FACE,
    VIEW_BACK,   // all of them, from behind
    VIEWS,       // how many
} View;

// Where a view has the camera as they are now.
typedef struct Framing {
    Vector at;       // the point looked at
    float round;     // as below
    float above;
    float distance;
    bool closely;    // it falls hardly behind that, however fast it goes
    bool rises;      // it goes up with them as they leap
    float leap;      // how high they are in one, in metres; below 0 if they are in none
} Framing;

typedef struct Camera {
    float round;     // degrees round the point: 0 is before whoever stands there, 90 at their right
    float above;     // degrees above it
    float distance;  // metres from it, if nothing is in the way
    View view;       // whose point it looks at
    Vector at;       // that point, less shaken than they are
    Vector there;    // where it was when it was looked at last
    float leap;      // and how high they were
    float lift;      // the owner looks so much higher than that, in metres
    bool moved;      // by the owner, since the view was picked

    int64_t gliding;  // microseconds until it has come to the view
    Framing from, to;
} Camera;

Camera camera_create(void);  // all of whoever stands there is seen, from the front

void camera_pick(Camera *camera, View view, const Framing *now);  // it begins to glide there
void camera_cut(Camera *camera, View view, const Framing *now);   // it is there at once, and may be put otherwise from there, as if by the owner
int64_t camera_glides(const Camera *camera);                      // for so many microseconds yet
// Time passes, at the end of which the view it has would be there. In one go no longer than it glides, or beyond that.
void camera_wait(Camera *camera, int64_t microseconds, const Framing *now);

// A drag of the mouse, in heights of the picture, to the right and downwards: what is seen comes along with it.
void camera_orbit(Camera *camera, float right, float down);
void camera_raise(Camera *camera, float down);  // the camera goes up, without turning, as it is dragged down

void camera_come_closer(Camera *camera, float notches);  // of the mouse's wheel; back if there are less than none
void camera_keep_away(Camera *camera, float distance);   // it goes back if it is nearer than that

Vector camera_eye(const Camera *camera);      // where it is
Vector camera_target(const Camera *camera);   // the point it looks at
Vector camera_towards(const Camera *camera);  // the way from that to it, 1 long
float camera_looks(const Camera *camera);     // which way that is over the ground, in radians from the front, seen from above to the right
float camera_height_of_view(void);            // the angle from the lower to the upper edge, in radians
