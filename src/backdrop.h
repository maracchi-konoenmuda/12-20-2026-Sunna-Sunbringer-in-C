// The second stage: the picture the game shows behind a character as their ultimate begins, standing still. It is as
// tools/extract_character/Backdrop.cs puts it together, in a file of its own beside the character's: ...\characters\NAME.character has
// ...\stages\NAME.stage. There may be none. It is laid out as a character's file is (character.h):
//     FileHead, of kind "BACKDROP"
//     float: half as high as it is, at a distance of 1 from the game's camera, before which it is held
//     TextureHead, its bytes
// The texture is of TEXTURE_RGBA_AS_SEEN, its first row at the top. Its alpha says how much of it glows: 255 none, 0 all (glow.hlsl).
#pragma once

#include "character.h"

enum { BACKDROP_VERSION = 2 };

typedef struct Backdrop {
    void *file;       // null if there is none
    float high;       // half of its height at a distance of 1 from the game's camera
    Texture texture;  // lies in it
    char path[260];   // where it is, or the one that cannot be used; empty if there is none
} Backdrop;

// Of the character of that file. False if there is one that cannot be used, and why; if there is none that is no fault.
bool backdrop_load(const char *character_file, Backdrop *backdrop, Reason *why);
void backdrop_free(Backdrop *backdrop);
