// The keys by which the owner drives somebody, as in a game: which of them are down, and what they ask for.
#pragma once

#include "driving.h"
#include "key.h"

typedef struct Steering {
    uint32_t down;  // a bit for each of the keys
    Key touched;    // the way whose button the mouse holds down
    bool counts;    // since something else was picked, one of the ways has been asked for
} Steering;

// A key goes down or up; false if it is none of these.
bool steering_press(Steering *steering, Key key);
bool steering_release(Steering *steering, Key key);

// What they ask for, when the camera looks that way over the stage, in radians from the front: run, unless told to walk or sprint. Two
// keys that ask for opposite ways ask for nothing.
Asked steering_asks(const Steering *steering, float looks);
bool steering_goes(const Steering *steering, Key key);  // whether that key, or its button, is held
