// The game's own camera, for as long as they are driven by a clip that has one, such as the beginning of an ultimate (TRACK_CAMERA in character.h).
// It counts from where they stood, and the way they faced, as that clip began: so it goes by what they are doing alone, live or looked back at.
#pragma once

#include "playing.h"
#include "sight.h"

bool shot_take(const Playing *playing, Sight *sight);  // false if they are not seen through it now
