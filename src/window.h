// The viewer in a window of its own.
#pragma once

#include "viewer.h"

// For as long as the owner keeps it open.
bool window_run(Viewer *viewer, bool on_processor, Reason *why);

// The same window, done with by a script instead of by the owner: it is never shown, and no clock runs. Where these fail they
// leave the reason in the why given to window_open, which has to last as long as the window.
typedef struct Window Window;

Window *window_open(Viewer *viewer, bool by_script, bool on_processor, Reason *why);  // null if that fails
void window_close(Window *window);

bool window_resize(Window *window, int width, int height);  // what is inside its frame
bool window_play(Window *window, int64_t microseconds);     // by the clock after all: as many pictures as there can be
bool window_hold(Window *window, Key key);     // the key goes down
bool window_release(Window *window, Key key);  // and up
bool window_type(Window *window, unsigned letter);
bool window_point(Window *window, int x, int y);   // the mouse goes there
bool window_touch(Window *window, int x, int y);   // its left button goes down there
bool window_let_go(Window *window, int x, int y);  // and up
bool window_send(Window *window, unsigned code);  // a key by the number Windows has for it, as if it was pressed
bool window_drag(Window *window, Button button, int right, int down);  // from the middle of it, by so many pixels
bool window_scroll(Window *window, float notches);
bool window_scroll_held(Window *window, Button button, float notches);  // while that button is held in the middle of it
bool window_look_away(Window *window);  // the owner goes to another window
Drawing *window_drawing(Window *window);
void window_report(const Window *window, FILE *out);  // what Windows says of it, "name: value" on each line
