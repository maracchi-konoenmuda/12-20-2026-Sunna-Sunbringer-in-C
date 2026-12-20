// A few words for the owner, written on a small light card.
#pragma once

#include "picture.h"

// The card as a picture, to be laid over one of that width. Its paragraphs are parted by line breaks.
// Without pixels if there is no room for it, or no memory.
Picture notice_write(const char *title, const char *text, int width_of_view, float scale);
