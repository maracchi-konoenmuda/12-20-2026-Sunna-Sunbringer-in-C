// What the owner asked for and what comes of it: time, the size of the picture, keys, the camera. It knows neither the window
// nor how anything is drawn, so a script can do with it all the owner can.
#pragma once

#include "camera.h"
#include "choices.h"
#include "clip_list.h"
#include "controls.h"
#include "drawing.h"
#include "replay_bar.h"
#include "somebody.h"
#include "drive_keys.h"

#include <stdint.h>
#include <stdio.h>

typedef enum Button {
    BUTTON_LEFT,   // turns the camera: dragged with it, that goes round whoever is on the stage; and the wheel has it lean over
    BUTTON_RIGHT,  // moves it, without turning: dragged with it, to all sides; and the wheel ahead and back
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
    bool of_stage;  // the owner asked for the second stage, and this answers it
    Picture picture;
    unsigned version;
    int width;  // of the room it was written for
} Card;

enum { MOST_FIGURES = MOST_WORN + 1 };  // everybody in each outfit, and the cat

typedef struct Viewer {
    int64_t time;  // since the start, in microseconds
    int width, height;
    float scale;       // of letters and buttons: 1 on a screen of 96 dots to the inch
    bool full_screen;  // asked for by the owner; whoever runs the viewer sees to it and gives the new size

    Camera camera;  // as the owner wants it
    const Form *framed;  // whom of their forms its view was made for; null for nobody yet
    Sight sight;    // and as it is: it stays outside of whoever is on the stage,
    Camera kept;     // which is this one;
    bool in_shot;       // but the sight is that of the game's own camera (shot.h),
    bool dark;          // and all behind them is dark for it,
    bool shot_is_over;  // which has just left off

    Somebody them;  // who is on the stage
    Figure figures[MOST_FIGURES];  // all of them, as they were given to be drawn last
    Figure after_images[MOST_AFTER_IMAGES];  // and how one of them was a moment ago
    Stage stage;    // where they are
    bool without_glow;
    bool light_on_stage;  // where it is on the stage, and not as seen from the camera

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
    bool shift;            // is down, whoever is there
    bool in_combat;        // the combat keys count, and not the town keys. They are never on at once
    bool takes_mouse;      // the owner looks round with it, always in combat but after they have gone to another window: whoever runs the viewer hides it, and says how far it goes

    Picture notice;  // what the owner is to read, if anything
    unsigned notice_version;

    const char *pictures;  // the folder the owner's pictures are saved in; null for none. It stays for as long as the viewer does
    bool picture_asked;    // for one of what is seen now: saved_picture.h, for whoever runs the viewer, sees to it
    bool picture_saved;    // what came of it last,
    int refused;  // of the effects' materials, by the graphics card, as far as the owner has been told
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
// viewer_type, by its number in Unicode. The buttons of the mouse are keys as well, but only while the owner looks round with it: otherwise they do nothing here.
void viewer_press(Viewer *viewer, Key key);
void viewer_release(Viewer *viewer, Key key);

// The key by which the owner does that now, by the town keys or the combat keys; KEY_NONE if there is none.
Key viewer_key_to(const Viewer *viewer, Deed deed);

// Asks that of them in combat without a key, whatever it takes: so a script has one of the special attacks that share a key.
void viewer_ask(Viewer *viewer, Press press);
void viewer_type(Viewer *viewer, uint32_t letter);
bool viewer_is_typing(const Viewer *viewer);

// Where they stand. One that is not there is not chosen; DO_STAGE goes on to the next that is.
const char *stage_name(Stage stage);
bool viewer_has_stage(const Viewer *viewer, Stage stage);
void viewer_choose_stage(Viewer *viewer, Stage stage);

// The mouse is at that pixel, or with -1 nowhere; its left button goes down there, and up again. False if there is nothing
// to be pressed there: then a drag may begin. In combat that catches the mouse again.
void viewer_point(Viewer *viewer, int x, int y);
bool viewer_touch(Viewer *viewer, int x, int y);
void viewer_lift(Viewer *viewer);    // the button goes up: what it held is let go, not what a key holds
void viewer_let_go(Viewer *viewer);  // of whatever is held, by key or mouse
void viewer_look_away(Viewer *viewer);  // the owner has gone to another window: all is let go, and the mouse given back. Combat goes on

// The mouse: moved by so many pixels, right and down, while a button is held; and its wheel, forwards and back.
void viewer_drag(Viewer *viewer, Button button, float right, float down);
void viewer_scroll(Viewer *viewer, float notches);
void viewer_scroll_held(Viewer *viewer, Button button, float notches);  // while that button is held
void viewer_look(Viewer *viewer, float right, float down);  // it has gone so many of its own counts while it is taken

// Where in their clip whoever is on the stage is now. Sound that is to go with a clip goes by this.
Moment viewer_moment(const Viewer *viewer);

// So many seconds of the dance of three are over, and it goes on as fast as it is: its song is to be heard from there. Below 0 while it is not to be.
double viewer_performs_for(const Viewer *viewer);

// What came of the picture that was asked for: where it is, or why there is none. The owner sees it on a card for a while.
void viewer_tell_of_picture(Viewer *viewer, bool saved, const char *about);

// The graphics card does not take so many of the effects' materials; that is told once.
void viewer_tell_of_refused(Viewer *viewer, int refused, const Reason *why);

Area viewer_card_area(const Viewer *viewer);  // where the card is in the picture; empty while it is not seen
Frame viewer_frame(Viewer *viewer);           // what is to be seen now; it stays until this is asked for again

// What is so now, "name: value" on each line (viewer_report.c).
void viewer_report(const Viewer *viewer, FILE *out);

// One line of where whoever is there is: seconds; clip, seconds into it; place (x, z), the way they face in degrees; and for the left and the
// right foot the place of its ball (x, y, z), the height of its ankle, and whether the clip has it down and staying, and it takes no quick step of its own (1 or 0);
// their hips; and whether a pose that is held is mixed in, as one crossing came before the mixing of another was over (1 or 0).
void viewer_watch(const Viewer *viewer, FILE *out);
