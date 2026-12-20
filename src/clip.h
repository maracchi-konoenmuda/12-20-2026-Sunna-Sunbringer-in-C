// Which clip is which, and where in one a moment lies. A clip goes by this alone: nothing is counted from picture to picture, so it
// is the same however many pictures there are, and whatever is to keep time with it can ask for the same moment.
#pragma once

#include "character.h"

// Where in a clip somebody is.
typedef struct Moment {
    const Clip *clip;  // null for none
    double seconds;    // from its beginning, less than its length
    int64_t round;     // how many times it has begun: 1 the first time
} Moment;

// So many microseconds after the clip was begun.
Moment clip_moment(const Clip *clip, int64_t microseconds);

// The character's clip for that, with so many for the same before it in the file; null if there is none.
const Clip *clip_find(const Character *character, ClipUse use, uint32_t before);
