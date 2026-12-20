// Runs the viewer without its window, by a script of what the owner does. One thing on each line:
//
//     # a comment
//     resize 1280 720        the window's size, which is 1280 x 720 to begin with
//     wait 2.5               seconds
//     press F11              a key, by its name in viewer.c
//     picture NAME.png       saves what is to be seen at this moment
//     report NAME.txt        writes down what is so at this moment
//
// No clock and no screen has a part in it, so the same script gives the same each time; on another graphics card a pixel may differ
// by a little, but not on the processor alone. Full screen is as on a screen of 1920 x 1080.
#pragma once

#include "viewer.h"

// Reads all of the script before doing any of it.
bool script_run(const char *path, Viewer *viewer, bool on_processor, Reason *why);
