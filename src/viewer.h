// What the owner asked for and what comes of it: time, the size of the picture, keys, the camera. It knows neither the window
// nor how anything is drawn, so a script can do with it all the owner can.
#pragma once

#include "camera.h"
#include "drawing.h"
#include "game_data.h"

#include <stdint.h>
#include <stdio.h>

typedef enum Key {
    KEY_NONE,
    KEY_ESCAPE,
    KEY_F11,
} Key;

typedef enum Button {
    BUTTON_LEFT,   // dragged with it, the camera goes round whoever is on the stage
    BUTTON_RIGHT,  // and with this one it goes up and down
} Button;

typedef struct Viewer {
    int64_t time;  // since the start, in microseconds
    int width, height;
    float scale;       // of letters and buttons: 1 on a screen of 96 dots to the inch
    bool full_screen;  // asked for by the owner; whoever runs the viewer sees to it and gives the new size

    Camera camera;

    GameData game_data;
    Character character;  // who is on the stage; without bones if nobody is
    Matrix *places;       // of those bones
    Picture notice;  // what the owner is to read, if anything
    unsigned notice_version;
} Viewer;

// With the game data of that folder, or of the project's own for null, and of it that character, or the first for null.
Viewer viewer_create(const char *assets, const char *character);
void viewer_free(Viewer *viewer);

void viewer_wait(Viewer *viewer, int64_t microseconds);
void viewer_resize(Viewer *viewer, int width, int height, float scale);
void viewer_press(Viewer *viewer, Key key);
Key key_named(const char *name);  // KEY_NONE if there is none of that name

// The mouse: moved by so many pixels, right and down, while a button is held; and its wheel, forwards and back.
void viewer_drag(Viewer *viewer, Button button, float right, float down);
void viewer_scroll(Viewer *viewer, float notches);

Frame viewer_frame(const Viewer *viewer);             // what is to be seen now
void viewer_report(const Viewer *viewer, FILE *out);  // what is so now, "name: value" on each line
