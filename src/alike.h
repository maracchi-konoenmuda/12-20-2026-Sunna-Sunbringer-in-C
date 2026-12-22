// Which clip of a character in one outfit is which in another. It goes by which each is in the default outfit, as the outfits' files say
// (character.h).
#pragma once

#include "character.h"

// Null for null, or if the other has none.
const Clip *alike_clip(const Character *from, const Character *to, const Clip *clip);
