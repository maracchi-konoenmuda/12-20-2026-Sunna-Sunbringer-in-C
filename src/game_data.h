// The game data on this machine: whether it is there, and if not, what is missing and how to get it.
#pragma once

typedef struct GameData {
    bool found;
    char file[260];   // the character's data file, if it is there
    char told[2048];  // for the owner, if it is not, or cannot be used
} GameData;

// Looks in that folder, or for null in "assets" of the project, one up from the folder the viewer lies in. There it looks for the
// character of that name, or for null for the first of all in the order of their names.
GameData game_data_find(const char *assets, const char *character);

// Says in told that the file that was found cannot be used, and why.
void game_data_refuse(GameData *data, const char *why);
