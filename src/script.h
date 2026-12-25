// Runs the viewer by a script of what the owner does, with nothing to be seen on the screen. One thing on each line:
//
//     # a comment
//     resize 1280 720        the window's size, which is 1280 x 720 to begin with; not while it is full screen
//     resize 1920 1080 1.5   the same, on a screen on which Windows makes letters so much larger; not in the window
//     wait 2.5               seconds
//     play 2.5               the same, but by the clock, with as many pictures as there can be; the report says how many came late. Only in the
//                            real window, and never the same twice
//     press F11              a key, by its name in viewer.c: a letter, a digit, F11, Escape, Enter ...
//     press Attack           the key for that, as long as there is one: Evade, Special, ExSpecial, SecondExSpecial, Counter, HeavyBlow, Ultimate and ChainAttack, for which
//                            the three special attacks come whatever they cost, and press E is what the owner does. For all of these
//                            combat begins first, if it has not; and Pause, Cat and Form, by the town keys or the combat keys, whichever count
//     press Combat           goes into combat if they are in town, and "press Town" back
//     hold 3                 the same, but it stays down
//     let go                 of that key, or of the mouse's button
//     let go W               of that one key, when several are down
//     look away              to another window, with all that is held
//     type walk              writes into what is being typed
//     send 0x7A              any key, by the number Windows has for it; only to the real window
//     point 40 100           the mouse is moved there: so many pixels from the left and from the top
//     click 40 100           there, with its left button
//     touch 40 100           the same, but the button stays down
//     drag 300 -20           the mouse, with its left button held: so many pixels to the right and down
//     drag right 0 100       the same with its right button
//     look 200 -40           the mouse goes so many of its own counts to the right and down, while it is taken to look round
//     scroll 3               the mouse's wheel, so many notches forwards; back if less than 0
//     scroll right 3         the same, with its right button held; or with its left one
//     picture NAME.png       saves what is to be seen at this moment
//     figure NAME.character 0.5 -1    has somebody else stand there in the pictures, as they were built: so many metres
//                            to their right and ahead of the middle, as they face. The viewer knows nothing of them. A second time moves them
//     hide NAME.character    no longer; "figure" shows them again
//     report NAME.txt        writes down what is so at this moment
//     watch 2.5 NAME.txt     waits so many seconds, and 60 times in each adds a line to that file: where whoever is there is (viewer.h)
//
// No clock and no screen has a part in it, so the same script gives the same each time; on another graphics card a pixel may differ
// by a little, but not on the processor alone. Full screen is as on a screen of 1920 x 1080.
//
// In the window, all this goes by way of the viewer's real window (window.h), which is never shown, and the report has a few lines
// more about it. It has a smallest size, as for the owner.
// Full screen is then as large as the screen there is, as a program that knows nothing of scaling sees it.
#pragma once

#include "viewer.h"

// Reads all of the script before doing any of it.
bool script_run(const char *path, Viewer *viewer, bool in_window, bool on_processor, Reason *why);
