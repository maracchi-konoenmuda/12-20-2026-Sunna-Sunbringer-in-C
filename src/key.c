#include "key.h"

#include <stddef.h>
#include <string.h>

static const struct {
    const char *name;
    Key key;
} kNamedKeys[] = {{"Escape", KEY_ESCAPE}, {"Enter", KEY_ENTER}, {"Up", KEY_UP}, {"Down", KEY_DOWN}, {"PageUp", KEY_PAGE_UP},
    {"PageDown", KEY_PAGE_DOWN}, {"F1", KEY_F1}, {"F2", KEY_F2}, {"F3", KEY_F3}, {"F4", KEY_F4}, {"F5", KEY_F5}, {"F6", KEY_F6}, {"F7", KEY_F7},
    {"F11", KEY_F11}, {"F12", KEY_F12},
    {"Space", ' '}, {"Backspace", KEY_BACKSPACE}, {"Comma", ','}, {"Period", '.'}, {"Minus", '-'}, {"Equals", '='}, {"End", KEY_END}, {"Home", KEY_HOME},
    {"Shift", KEY_SHIFT}, {"Ctrl", KEY_CONTROL}, {"Tab", KEY_TAB}, {"LeftMouse", KEY_LEFT_MOUSE}, {"RightMouse", KEY_RIGHT_MOUSE}};

Key key_named(const char *name)
{
    if (!name[1] && ((*name >= '0' && *name <= '9') || (*name >= 'A' && *name <= 'Z')))
        return *name;
    for (size_t i = 0; i < sizeof kNamedKeys / sizeof *kNamedKeys; i++)
        if (!strcmp(name, kNamedKeys[i].name))
            return kNamedKeys[i].key;
    return KEY_NONE;
}

const char *key_label(Key key, char letter[2])
{
    return key == KEY_LEFT_MOUSE ? "Left button" : key == KEY_RIGHT_MOUSE ? "Right button" : key_name(key, letter);
}

const char *key_name(Key key, char letter[2])
{
    for (size_t i = 0; i < sizeof kNamedKeys / sizeof *kNamedKeys; i++)
        if (key == kNamedKeys[i].key)
            return kNamedKeys[i].name;
    letter[0] = (char)key;
    letter[1] = 0;
    return letter;
}
