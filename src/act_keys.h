// The combat keys that ask something of whoever is driven once, each time one is pressed: to attack, or to evade. In town none of them does. Each has a button. What comes of it is
// in the character's data (character.h, Crossing); so whoever adds one adds a line here and what it asks for to Press.
#pragma once

#include "character.h"
#include "key.h"

typedef struct ActKey {
    Press press;
    Key key;
    const char *label;  // of its button
} ActKey;

extern const ActKey kActKeys[];  // two keys may ask for the same
extern const int kActKeyCount;

Press act_key_asks(Key key);  // what that key asks for, or 0
Key act_key_for(Press press);  // the first that asks for it
