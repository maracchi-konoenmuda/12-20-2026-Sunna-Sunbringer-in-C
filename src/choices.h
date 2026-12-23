// What the owner chose last, kept in a small file of their own: "name: value" on each line. A choice nobody here knows is kept as it
// is. What cannot be read or written is as if nothing had been chosen, as none of it is worth a message. Several viewers may be open at once,
// with one file: each changes only the lines of what is chosen in it.
#pragma once

enum { MOST_CHOICES = 64, CHOICE_SIZE = 192 };

typedef struct Choice {
    char name[CHOICE_SIZE], value[CHOICE_SIZE];
} Choice;

typedef struct Choices {
    char file[1024];  // empty for none: then they are forgotten at the end
    Choice all[MOST_CHOICES];
    int count;
} Choices;

// The file in which the owner's are kept; empty if Windows has no place for it.
void choices_own_file(char *path, int size);

void choices_read(const char *file, Choices *choices);  // null for none
const char *choices_get(const Choices *choices, const char *name);  // "" if there is no such choice
void choices_set(Choices *choices, const char *name, const char *value);  // and writes the file, if that is something new
