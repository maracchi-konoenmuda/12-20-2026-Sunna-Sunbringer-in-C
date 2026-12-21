// What of a character in one outfit is what of them in another: bones, shapes and clips. It goes by what each is in the default outfit, as
// the outfits' files say (character.h).
#pragma once

#include "character.h"

typedef struct Alike {
    const Character *from, *to;
    int32_t bones[MOST_BONES], shapes[MOST_SHAPES];  // for each of the one they go over to, which it is of the other; -1 for none
} Alike;

void alike_find(const Character *from, const Character *to, Alike *alike);

// The same clip in the outfit they go over to; null for null, or if that has none.
const Clip *alike_clip(const Character *from, const Character *to, const Clip *clip);
