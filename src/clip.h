// Which clip is which, and where in one a moment lies. A clip goes by this alone: nothing is counted from picture to picture, so it
// is the same however many pictures there are, and whatever is to keep time with it can ask for the same moment.
#pragma once

#include "character.h"

// Where in a clip somebody is.
typedef struct Moment {
    const Clip *clip;  // null for none
    double seconds;    // from its beginning: less than its length, or if it does not go round, no more than that
    int64_t round;     // how many times it has begun: 1 the first time
    const Driven *driven;  // the state of the controller that plays it, as they are driven; null for none
} Moment;

// So many microseconds after the clip was begun; before that, as it begins.
Moment clip_moment(const Clip *clip, int64_t microseconds);

// What a track has at so many frames from the beginning of its clip: as many numbers as it has to a key. A turn in them is not quite 1 long.
void track_take(const Track *track, double frame, float *value);

int64_t clip_length(const Clip *clip);  // in microseconds
bool clip_can_be_played(const Clip *clip);
const Clip *clip_after(const Character *character, const Clip *clip);  // null if nothing is to follow it

// The character's clip for that, with so many for the same before it in the file; null if there is none. Only such as can be played.
const Clip *clip_find(const Character *character, ClipUse use, uint32_t before);
