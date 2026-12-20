// The keys by which the owner drives somebody, as in a game: which of them are down, and what they ask for.
#pragma once

#include "driving.h"
#include "key.h"

typedef struct Steering {
    uint32_t down;  // a bit for each of the keys
    Key touched;    // the way whose button the mouse holds down
    bool counts;    // since something else was picked, one of the ways has been asked for
    float looks;    // the way over the stage that is ahead, in radians from the front
} Steering;

// A key goes down or up; false if it is none of these. One that says a way means it as the camera looks then, over the stage, in radians from
// the front, and goes on meaning that wherever the camera glides by itself; until another is pressed, or the owner turns the camera
// (looks). So does a button (touch).
bool steering_press(Steering *steering, Key key, float looks);
void steering_touch(Steering *steering, Key key, float looks);
bool steering_release(Steering *steering, Key key);

// What they ask for: to run, unless told to walk or sprint. Two keys that ask for opposite ways ask for nothing.
Asked steering_asks(const Steering *steering);
bool steering_goes(const Steering *steering, Key key);  // whether that key, or its button, is held
