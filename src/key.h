// The keys of the keyboard that the viewer knows. A letter or a digit is itself, as a capital: 'A', '1'.
#pragma once

typedef int Key;

enum {
    KEY_NONE = 0,
    KEY_ESCAPE = 256,
    KEY_ENTER,
    KEY_UP,
    KEY_DOWN,
    KEY_PAGE_UP,
    KEY_PAGE_DOWN,
    KEY_F11,
    KEY_SHIFT,
    KEY_CONTROL,
    KEY_TAB,
};

// Whether it writes something, and so belongs to a text while one is being typed.
static inline bool key_writes(Key key) { return key > KEY_NONE && key < KEY_ESCAPE; }
