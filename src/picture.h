// A picture in memory, and saving it as a PNG.
#pragma once

#include "reason.h"

#include <stdint.h>

typedef struct Picture {
    int width, height;
    uint8_t *pixels;  // blue, green, red, alpha (not multiplied in); rows from the top, without gaps
} Picture;

Picture picture_create(int width, int height);  // clear throughout; without pixels if there is no memory
void picture_free(Picture *picture);
bool picture_save_png(const Picture *picture, const char *path, Reason *why);  // without its alpha
