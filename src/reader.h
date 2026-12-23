// Reads a data file from its beginning to its end, one list of things after the other, and refuses what makes no sense.
#pragma once

#include "character.h"

// What of the file has been read, and what it says is wrong.
typedef struct Reader {
    const uint8_t *next;
    size_t left;
    Reason *why;
} Reader;

// The next so many things, or null if the file ends before.
const void *take(Reader *reader, size_t count, size_t size, const char *what);

bool read_texture(Reader *reader, uint32_t number, Texture *texture);  // that is the next; the number is for who is told

// Whether these are all numbers, and none further from 0 than that.
bool within(const float *numbers, size_t count, float most);

// Words are to be shown and written down: they end, and have no line breaks or the like in them. A name is not empty either.
bool good_words(const char *text, size_t size);
bool good_name(const Name *name);

bool file_is_there(const char *path);
