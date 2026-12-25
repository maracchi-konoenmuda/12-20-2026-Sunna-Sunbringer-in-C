// A camera that goes round a point and always looks at it. To begin with that is above the place on the ground where whoever is there
// stands; once a view was picked it is a point of them. With that it goes. The owner may move it away from there, along any of its own axes, and
// then it goes with them all the same, so far beside. It glides and follows by its own time, whatever becomes of theirs.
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
    float lean;      // none of a view does, but from where it glides there it may
    bool closely;    // it falls hardly behind that, however fast it goes
    bool rises;      // it goes up with them as they leap
    float leap;      // how high they are in one, in metres; below 0 if they are in none
} Framing;

typedef struct Camera {
    float round;     // degrees round the point: 0 is before whoever stands there, 90 at their right
    float above;     // degrees above it: from 90 to 270 it is beyond the top, and upside down
    float lean;      // degrees that it leans over to its own right
    float distance;  // metres from it, if nothing is in the way
    View view;       // whose point it looks at
    Vector at;       // that point, less shaken than they are
    Vector there;    // where it was when it was looked at last
    float leap;      // and how high they were
    Vector shift;    // the owner looks so far beside that, in metres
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
void camera_orbit(Camera *camera, float right, float down);       // also over the top
void camera_look_round(Camera *camera, float right, float down);  // the same, but as in a game it stops before the top
void camera_shift(Camera *camera, float right, float down);       // without turning

// Notches of the mouse's wheel; the other way if there are less than none.
void camera_come_closer(Camera *camera, float notches);  // to the point looked at, and never beyond it
void camera_go_ahead(Camera *camera, float notches);     // the way it looks, past whatever is there
void camera_lean(Camera *camera, float notches);         // to its own right

// For where it may not be. The first two are for a copy of what the owner wants, which the third then has them want.
void camera_keep_away(Camera *camera, float distance);  // it goes back if it is nearer than that
void camera_make_way(Camera *camera, float ahead);      // it goes so many metres the way it looks
void camera_be_at(Camera *camera, const Camera *is);    // the owner moves it from there

Vector camera_eye(const Camera *camera);      // where it is
Vector camera_target(const Camera *camera);   // the point it looks at
Vector camera_towards(const Camera *camera);  // the way from that to it, 1 long
Vector camera_up(const Camera *camera);       // a way that goes up in the picture (sight.h)
float camera_looks(const Camera *camera);     // which way that is over the ground, in radians from the front, seen from above to the right
float camera_height_of_view(void);            // the angle from the lower to the upper edge, in radians
