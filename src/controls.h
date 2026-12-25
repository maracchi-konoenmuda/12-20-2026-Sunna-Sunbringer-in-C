// The small buttons over the stage, in groups down its left edge: where each one is, and their picture. What a button does is the
// viewer's business. Who adds one gives it a name, a key and a deed in viewer.c.
#pragma once

#include "character.h"
#include "key.h"
#include "paper.h"

enum { MOST_CONTROLS = 64 };

typedef enum Deed {
    DO_STAND,
    DO_PLAY,  // the control's clip, for as long as it is held
    DO_LOOK,  // has them look at the camera, or no longer
    DO_STAGE,  // the next stage there is
    DO_OUTFIT,  // the next outfit they have
    DO_FORM,  // the next form they have; by the town keys, with Shift the one before
    DO_FORM_BEFORE,
    DO_PAUSE,
    DO_PERFORM,  // all three forms dance together
    DO_PART,  // the same from the next part of the song, or with Shift from the beginning of this one or the one before
    DO_SEE_WHOLE,  // from here on the views, in the order of View
    DO_SEE_UPPER,
    DO_SEE_FACE,
    DO_SEE_BACK,
    DO_RESET,    // brings the camera back to where it was at the start
    DO_PICTURE,  // saves what is seen
    DO_LIST,  // opens the list of clips, or shuts it
    DO_HIDE,  // the buttons, or shows them again
    DO_GO,    // the way of the control's key, for as long as it is held
    DO_ACT,   // what the control's key asks for once it is pressed: an attack, or to evade
    DO_COMBAT,  // the combat keys count instead of the town keys, or no longer
    DO_CAT,   // hides the cat, or shows it again
    DO_EFFECTS,  // of their clips are seen, or no longer
    DO_LOOK_ROUND,  // with the mouse, which is taken for it, or given back: for who cannot fight
} Deed;

typedef struct Control {
    Name label;
    const char *group;  // what stands over it and those after it; null for nothing
    Key key;
    Deed deed;
    const Clip *clip;
    bool on;    // what it does is so now
    Area area;  // in the window; empty while it is not to be seen
} Control;

typedef struct Controls {
    Control all[MOST_CONTROLS];
    int count;
    const char *noted;  // the group
    Name note;          // over which this stands as well
    int under;  // the one under the mouse; -1 for none
    float scale;
    int heading;  // how high one is,
    int inside;   // and how wide a column
    bool without_keys;  // there is no room to say which key each has
    bool hidden;
    bool near;  // the mouse is where they are, or would be
    Area area;
    Picture picture;
    unsigned version;  // another whenever the picture is another
    uint64_t painted_on;
    Name painted_note;
    int painted_under;
} Controls;

void controls_add(Controls *controls, const char *group, const char *label, Key key, Deed deed, const Clip *clip);
void controls_clear(Controls *controls);  // of all buttons; they are laid out anew once others are added
void controls_free(Controls *controls);

// Finds a place for all, or while they are hidden for that one alone which shows them again. It is then seen only while the mouse is
// where they were.
void controls_lay_out(Controls *controls, int width, int height, float scale, bool hidden);

void controls_point(Controls *controls, int x, int y);   // the mouse is there
bool controls_are_seen(const Controls *controls);
Control *controls_at(Controls *controls, int x, int y);  // null if there is none
Control *controls_by_key(Controls *controls, Key key);
Control *controls_by_deed(Controls *controls, Deed deed);  // the first of them
void controls_note(Controls *controls, const char *group, const char *note);  // beside the name of that group, until another is; none for an empty one
void controls_paint(Controls *controls);  // anew, if any of them looks different from before
