// Where a picture is seen from, and which ways are ahead, to the right and up in it.
#pragma once

#include "vector.h"

typedef struct Sight {
    Vector position, target;
    Vector up;             // a way that goes up in the picture: straight up, unless the camera leans over
    float height_of_view;  // the angle from the lower to the upper edge, in radians
} Sight;

typedef struct Eye {  // who looks: from where, and which ways are ahead, to the right and up for them; each one long
    Vector at, ahead, right, up;
} Eye;

static inline Eye eye_of(const Sight *sight)
{
    Vector ahead = normalized(from_to(sight->position, sight->target)), right = normalized(cross(sight->up, ahead));
    return (Eye){sight->position, ahead, right, cross(ahead, right)};
}
