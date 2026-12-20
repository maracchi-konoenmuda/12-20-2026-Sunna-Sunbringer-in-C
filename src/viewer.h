// What the owner asked for and what comes of it: time, the size of the picture, keys, the camera. It knows neither the window
// nor how anything is drawn, so a script can do with it all the owner can.
#pragma once

#include "backdrop.h"
#include "camera.h"
#include "choices.h"
#include "clip_list.h"
#include "controls.h"
#include "drawing.h"
#include "framing.h"
#include "game_data.h"
#include "outside.h"
#include "playing.h"
#include "replay.h"
#include "replay_bar.h"
#include "drive_keys.h"

#include <stdint.h>
#include <stdio.h>

typedef enum Button {
    BUTTON_LEFT,   // dragged with it, the camera goes round whoever is on the stage
    BUTTON_RIGHT,  // and with this one it goes up and down
} Button;

typedef enum Stage {
    STAGE_DREAM_WORLD,  // the plain bright one
    STAGE_ULTIMATE,     // the background of their ultimate, standing still
    STAGES,             // how many
} Stage;

// A few words for the owner over the stage, for a while.
typedef struct Card {
    const char *title;
    Reason text;
    int64_t until;  // that time it is seen
    Picture picture;
    unsigned version;
    int width;  // of the room it was written for
} Card;

typedef struct Viewer {
    int64_t time;  // since the start, in microseconds
    int width, height;
    float scale;       // of letters and buttons: 1 on a screen of 96 dots to the inch
    bool full_screen;  // asked for by the owner; whoever runs the viewer sees to it and gives the new size

    Camera camera;  // as the owner wants it
    Frames frames;  // how each view has whoever is on the stage
    Outside outside;  // of them the camera stays,
    Sight sight;      // and so is here,
    float distance;   // so far from the point it looks at

    GameData game_data;
    Character character;  // who is on the stage; without bones if nobody is
    Playing playing;      // what they do
    Replay replay;        // how their time passes, and what is looked back at
    const Playing *seen;  // what they do in what is seen: that above, or what they did then
    Pose pose;            // how they are in what is seen
    Stage stage;          // where they are
    Backdrop backdrop;    // theirs; without a file if there is none
    Reason no_backdrop;   // why, if it cannot be used
    bool without_glow;

    Controls controls;  // without any if nobody is there to be controlled
    ClipList list;
    ReplayBar bar;
    bool hidden;           // the buttons, the list and the bar
    Choices choices;       // to be remembered
    int mouse_x, mouse_y;  // in the picture; -1 for nowhere
    Key held;              // the key that holds what it has begun
    bool touching;         // the mouse does so
    bool scrubbing;        // it has hold of the knob of the bar
    DriveKeys drive_keys;     // the keys that drive whoever is there
    bool takes_mouse;      // the owner looks round with it: whoever runs the viewer hides it, and says how far it goes

    Picture notice;  // what the owner is to read, if anything
    unsigned notice_version;

    const char *pictures;  // the folder the owner's pictures are saved in; null for none. It stays for as long as the viewer does
    bool picture_asked;    // for one of what is seen now: saved_picture.h, for whoever runs the viewer, sees to it
    bool picture_saved;    // what came of it last,
    Reason about_picture;  // and where it is, or why there is none
    Card card;             // which says so, or what else there is to be told
} Viewer;

// With the game data of that folder, or of the project's own for null, and of it that character, or the first for null. What the owner
// chooses is remembered in that file, and taken up again from it; for null it is not. The viewer stays where it is from then on.
void viewer_create(Viewer *viewer, const char *assets, const char *character, const char *choices);
void viewer_free(Viewer *viewer);

void viewer_wait(Viewer *viewer, int64_t microseconds);
void viewer_resize(Viewer *viewer, int width, int height, float scale);

// A key goes down, and up again. While the owner types, what writes a letter does nothing else: that letter is then given to
// viewer_type, by its number in Unicode.
void viewer_press(Viewer *viewer, Key key);
void viewer_release(Viewer *viewer, Key key);
void viewer_type(Viewer *viewer, uint32_t letter);
bool viewer_is_typing(const Viewer *viewer);

// Where they stand. One that is not there is not chosen; DO_STAGE goes on to the next that is.
bool viewer_has_stage(const Viewer *viewer, Stage stage);
void viewer_choose_stage(Viewer *viewer, Stage stage);

Key key_named(const char *name);  // KEY_NONE if there is none of that name

// The mouse is at that pixel, or with -1 nowhere; its left button goes down there, and up again. False if there is nothing
// to be pressed there: then a drag may begin.
void viewer_point(Viewer *viewer, int x, int y);
bool viewer_touch(Viewer *viewer, int x, int y);
void viewer_lift(Viewer *viewer);    // the button goes up: what it held is let go, not what a key holds
void viewer_let_go(Viewer *viewer);  // of whatever is held, by key or mouse
void viewer_look_away(Viewer *viewer);  // the owner has gone to another window: all is let go, and the mouse given back

// The mouse: moved by so many pixels, right and down, while a button is held; and its wheel, forwards and back.
void viewer_drag(Viewer *viewer, Button button, float right, float down);
void viewer_scroll(Viewer *viewer, float notches);
void viewer_look(Viewer *viewer, float right, float down);  // it has gone so many of its own counts while it is taken

// Where in their clip whoever is on the stage is now. Sound that is to go with a clip goes by this.
Moment viewer_moment(const Viewer *viewer);

// What came of the picture that was asked for: where it is, or why there is none. The owner sees it on a card for a while.
void viewer_tell_of_picture(Viewer *viewer, bool saved, const char *about);

Frame viewer_frame(const Viewer *viewer);             // what is to be seen now
void viewer_report(const Viewer *viewer, FILE *out);  // what is so now, "name: value" on each line

// One line of where whoever is there is: seconds; clip, seconds into it; place (x, z), the way they face in degrees; and for the left and the
// right foot the place of its ball (x, y, z), the height of its ankle, and whether the clip has it down and staying, and it takes no quick step of its own (1 or 0);
// their hips.
void viewer_watch(const Viewer *viewer, FILE *out);
