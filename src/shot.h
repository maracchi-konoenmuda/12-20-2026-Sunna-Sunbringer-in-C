// The game's own camera, for as long as they are driven by a clip that has one, such as the beginning of an ultimate (TRACK_CAMERA in character.h).
// It counts from where they stood, and the way they faced, as that clip began: so it goes by what they are doing alone, live or looked back at.
#pragma once

#include "playing.h"
#include "sight.h"

typedef struct Shot {
    Sight sight;
    bool dark;  // the game shows nothing of its place meanwhile
} Shot;

bool shot_take(const Playing *playing, Shot *shot);  // false if they are not seen through it now: it may leave off before the clip is over
float shot_enlarges(float shape);                      // what is behind them, so that it fills a window that is so many times as wide as high
bool shot_has_camera(const Clip *clip);                // whoever is driven by it is seen through its own,
bool shot_looks(const Doing *doing);                   // and whether that looks at who does this now
