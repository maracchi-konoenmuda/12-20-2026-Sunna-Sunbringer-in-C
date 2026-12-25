// The song of the dance of three (somebody_perform). It is a file beside the characters, and is not in this repository; without it they dance to nothing.
#pragma once

#include <stdint.h>

// It is to be heard from so many seconds on; below 0 it is to be still. Asked again with each picture: only if it has drifted away from that is it set anew.
// When it began says one beginning from the next: begun anew at another place it is set at once, however near that is.
void song_follow(double seconds, int64_t began);
