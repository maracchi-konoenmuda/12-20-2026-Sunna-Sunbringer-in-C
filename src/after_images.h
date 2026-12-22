// What somebody leaves behind of themselves in some of their clips: how they were a moment ago, where they were, which fades. Which there are at a
// time comes of the clip they are in alone (AfterImages); how they were then is in what is recorded of them.
#pragma once

#include "effects_file.h"
#include "playing.h"

typedef struct AfterImage {
    int64_t at;   // when they were like that, in their time
    float shows;  // how much of it there is now, from 0 to 1
} AfterImage;

bool after_images_of(const EffectsFile *effects, const char *figure);  // whether there ever are any of them

// Those there are of that figure at that time, the latest first. Gives how many.
size_t after_images_at(const EffectsFile *effects, const char *figure, const Doing *doing, int64_t time, AfterImage images[MOST_AFTER_IMAGES]);
