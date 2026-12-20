#include "game_data.h"

#include <windows.h>

#include <stdio.h>
#include <string.h>

// The project's own folder for game data. Too long a name ends up cut off, and so is not found.
static void own_assets(char *folder, size_t size)
{
    char program[MAX_PATH] = "";
    GetModuleFileNameA(nullptr, program, sizeof program);
    char *name = strrchr(program, '\\');
    if (name)
        *name = 0;
    snprintf(folder, size, "%s\\..\\assets", program);
}

GameData game_data_find(const char *assets)
{
    char given[MAX_PATH + 16], folder[MAX_PATH], wanted[MAX_PATH + 32];
    if (assets)
        snprintf(given, sizeof given, "%s", assets);
    else
        own_assets(given, sizeof given);
    DWORD length = GetFullPathNameA(given, sizeof folder, folder, nullptr);
    if (!length || length >= sizeof folder)
        snprintf(folder, sizeof folder, "%.200s", given);
    snprintf(wanted, sizeof wanted, "%s\\characters\\*.character", folder);

    GameData data = {};
    WIN32_FIND_DATAA file;
    HANDLE search = FindFirstFileA(wanted, &file);
    if (search != INVALID_HANDLE_VALUE) {
        data.found = true;
        FindClose(search);
        return data;
    }
    snprintf(data.told, sizeof data.told,
        "Nobody can come on stage without a character's data file. Looked for:\n%s\n"
        "Such files are made from your own copy of Zenless Zone Zero. They belong to HoYoverse and do not come with the "
        "viewer.\n"
        "How to make them: README.md, under \"Game data\".",
        wanted);
    return data;
}
