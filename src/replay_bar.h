// The bar along the lower edge, in which the owner pauses, slows and steps a character's time and looks back: where each part of it is,
// and its picture. What its buttons do is the viewer's business.
#pragma once

#include "key.h"
#include "paper.h"
#include "replay.h"

typedef enum BarPart {
    BAR_NOWHERE,
    BAR_BETWEEN,  // its parts
    BAR_BACKWARDS,
    BAR_PAUSE,
    BAR_ONE_BACK,
    BAR_ONE_ON,
    BAR_SPEED,
    BAR_TRACK,  // all of the while that is recorded, from its left end to its right
    BAR_LIVE,
    BAR_PARTS,
} BarPart;

// What of a replay is seen on it.
typedef struct BarShown {
    Key pause;  // the key for that, which it names
    bool looking, plays, backwards;
    int speed, ago;  // in hundredths of a second
    int knob;        // pixels along the track
} BarShown;

typedef struct ReplayBar {
    Area area;  // in the window; empty while there is no room for it, or it is not to be seen
    Area parts[BAR_PARTS];
    Area time, hint;  // empty if there is no room for one
    float scale;
    BarPart under;  // the mouse
    BarShown painted;
    BarPart painted_under;
    Picture picture;
    unsigned version;  // another whenever the picture is another
} ReplayBar;

void replay_bar_free(ReplayBar *bar);

// Finds a place for it along the lower edge, between those two pixels from the left.
void replay_bar_lay_out(ReplayBar *bar, int left, int right, int height, float scale);

BarPart replay_bar_at(const ReplayBar *bar, int x, int y);
float replay_bar_share(const ReplayBar *bar, int x);  // how far along the track that pixel is: 0 to 1
bool replay_bar_is_on(const Replay *replay, BarPart part);  // whether what it does is so now
void replay_bar_paint(ReplayBar *bar, const Replay *replay, Key pause);  // anew, if it looks different from before
void replay_bar_report(const ReplayBar *bar, const Replay *replay, FILE *out);
