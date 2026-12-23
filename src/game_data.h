// The game data on this machine: whether it is there, and if not, what is missing and how to get it.
#pragma once

#include "reason.h"

enum { MOST_OUTFITS = 8, MOST_FORMS = 4, LONGEST_FILE = 260 };

typedef struct GameData {
    bool found;
    char file[LONGEST_FILE];   // the character's data file, if it is there
    char told[2048];  // for the owner, if it is not, or cannot be used
} GameData;

// Looks in that folder, or for null in "assets" of the project, one up from the folder the viewer lies in. There it looks for the
// character of that name. For null it is the one the viewer is called after, NAME_viewer.exe, or without such a file the first of all in the
// order of their names.
GameData game_data_find(const char *assets, const char *character);

// Says in told that the file that was found cannot be used, and why.
void game_data_refuse(GameData *data, const char *why);

// The files that lie beside a character's, in the order of their names; gives how many there are. Those for which there is no room are left out, and that says which
// and why. NAME.FORM.form is another form of theirs; NAME.OUTFIT.outfit another outfit, and NAME.FORM.OUTFIT.outfit one of that form.
int game_data_outfits(const char *whose, char files[MOST_OUTFITS][LONGEST_FILE], Reason *left_out);  // the file of a character, or of a form
int game_data_forms(const char *whose, char files[MOST_FORMS - 1][LONGEST_FILE], Reason *left_out);
