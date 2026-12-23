// The keys that ask something of whoever is driven once, each time one is pressed: to attack, or to evade. Each has a button, and some a
// button of the mouse, which counts while the owner looks round with it. What comes of it is in the character's data (character.h, Crossing);
// so whoever adds one adds a line here and what it asks for to Press.
#pragma once

#include "character.h"
#include "key.h"

typedef struct ActKey {
    Press press;
    Key key;
    const char *label;  // of its button
    int mouse;          // the button of the mouse that does the same (Button in viewer.h), or -1
} ActKey;

extern const ActKey kActKeys[];
extern const int kActKeyCount;

Press act_key_asks(Key key);  // what that key asks for, or 0
Press act_mouse_asks(int button);  // and that button of the mouse
