// The keys of the keyboard that the viewer knows. One that writes is what it writes, a letter as a capital: 'A', '1', ' ', ','.
#pragma once

typedef int Key;

enum {
    KEY_NONE = 0,
    KEY_BACKSPACE = 8,  // belongs to a text as well
    KEY_ESCAPE = 256,
    KEY_ENTER,
    KEY_UP,
    KEY_DOWN,
    KEY_PAGE_UP,
    KEY_PAGE_DOWN,
    KEY_F1,
    KEY_F2,
    KEY_F3,
    KEY_F4,
    KEY_F5,
    KEY_F6,
    KEY_F7,
    KEY_F11,
    KEY_F12,
    KEY_END,
    KEY_HOME,
    KEY_SHIFT,
    KEY_CONTROL,
    KEY_TAB,
    KEY_LEFT_MOUSE,  // the buttons of the mouse, while it is caught in combat: they are pressed and held as keys are
    KEY_RIGHT_MOUSE,
};

// What is to be read of a key: its name, or the letter or digit it is, for which there has to be room.
const char *key_name(Key key, char letter[2]);

// The same as the owner reads it on a button.
const char *key_label(Key key, char letter[2]);

Key key_named(const char *name);  // KEY_NONE if there is none of that name

// Whether it writes something, and so belongs to a text while one is being typed.
static inline bool key_writes(Key key) { return key > KEY_NONE && key < KEY_ESCAPE; }

static inline bool key_is_of_mouse(Key key) { return key == KEY_LEFT_MOUSE || key == KEY_RIGHT_MOUSE; }
