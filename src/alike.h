// Which clip of a character in one outfit is which in another. It goes by which each is in the default outfit, as the outfits' files say
// (character.h). Two forms share no clip: there it goes by what the owner reads of them.
#pragma once

#include "character.h"

// Null for null, or if the other has none. Of another form it is the one for the same that is called the same, such as her own happy face.
const Clip *alike_clip(const Character *from, const Character *to, const Clip *clip);
