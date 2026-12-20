// The game data on this machine: whether it is there, and if not, what is missing and how to get it.
#pragma once

typedef struct GameData {
    bool found;
    char told[1536];  // for the owner, if it is missing
} GameData;

// Looks in that folder, or for null in "assets" of the project, one up from the folder the viewer lies in.
GameData game_data_find(const char *assets);
