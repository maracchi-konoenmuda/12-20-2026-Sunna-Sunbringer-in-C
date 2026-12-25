// The keys by which the owner drives somebody, as in a game: which of them are down, and what they ask for.
#pragma once

#include "driving.h"
#include "key.h"

typedef struct DriveKeys {
    uint32_t down;  // a bit for each of the keys
    Key evades;     // the key that was pressed to evade and is still down
    Key attacks;    // and so the one to attack
    Key touched;    // the way whose button the mouse holds down
    bool counts;    // since something else was picked, one of the ways has been asked for
    float looks;    // the way over the stage that is ahead, in radians from the front
} DriveKeys;

// A key goes down or up; false if it is none of these. One that says a way means it as the camera looks then, over the stage, in radians from
// the front, and goes on meaning that wherever the camera glides by itself; until another is pressed, or the owner turns the camera
// (then that sets looks). So does a button that the mouse holds down.
bool drive_keys_press(DriveKeys *keys, Key key, float looks);
void drive_keys_touch(DriveKeys *keys, Key key, float looks);
bool drive_keys_release(DriveKeys *keys, Key key);

void drive_keys_evade(DriveKeys *keys, Key key);  // it was pressed to evade: until it goes up it is held, as in the game, and has them sprint as Shift does
void drive_keys_attack(DriveKeys *keys, Key key);  // the same of one to attack: held, it asks for more than pressed
void drive_keys_end_fight(DriveKeys *keys);  // neither is held any more, though it may still be down

// What they ask for: to run, unless told to walk or sprint. Two keys that ask for opposite ways ask for nothing.
Asked drive_keys_ask(const DriveKeys *keys);
bool drive_keys_hold(const DriveKeys *keys, Key key);  // whether that key, or its button, is held
