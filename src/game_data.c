#include "game_data.h"

#include <windows.h>

#include <stdio.h>
#include <string.h>

// The folder the viewer lies in. Gives the name it has there.
static const char *own_program(char program[MAX_PATH])
{
    *program = 0;
    GetModuleFileNameA(nullptr, program, MAX_PATH);
    char *name = strrchr(program, '\\');
    if (!name)
        return "";
    *name = 0;
    return name + 1;
}

// The project's own folder for game data. Too long a name ends up cut off, and so is not found.
static void own_assets(char *folder, size_t size)
{
    char program[MAX_PATH];
    own_program(program);
    snprintf(folder, size, "%s\\..\\assets", program);
}

// The first of the files that fit, in the order of their names. Too long a name is passed over.
static void find_first(const char *folder, const char *wanted, GameData *data)
{
    WIN32_FIND_DATAA file;
    char first[MAX_PATH] = "";
    HANDLE search = FindFirstFileA(wanted, &file);
    if (search == INVALID_HANDLE_VALUE)
        return;
    do {
        bool earlier = !*first || _stricmp(file.cFileName, first) < 0;
        if (earlier && !(file.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) &&
            strlen(folder) + strlen(file.cFileName) + sizeof "\\characters\\" <= sizeof data->file)
            strcpy(first, file.cFileName);
    } while (FindNextFileA(search, &file));
    FindClose(search);
    if (*first) {
        snprintf(data->file, sizeof data->file, "%s\\characters\\%s", folder, first);
        data->found = true;
    }
}

GameData game_data_find(const char *assets, const char *character)
{
    char given[MAX_PATH + 16], folder[MAX_PATH], wanted[2 * MAX_PATH + 32], program[MAX_PATH], whose[MAX_PATH];
    if (assets)
        snprintf(given, sizeof given, "%s", assets);
    else
        own_assets(given, sizeof given);
    DWORD length = GetFullPathNameA(given, sizeof folder, folder, nullptr);
    if (!length || length >= sizeof folder)
        snprintf(folder, sizeof folder, "%.200s", given);
    GameData data = {};
    snprintf(whose, sizeof whose, "%s", own_program(program));  // "NAME_viewer.exe"
    whose[strcspn(whose, "_.")] = 0;
    snprintf(wanted, sizeof wanted, "%s\\characters\\%.200s.character", folder, character ? character : whose);
    find_first(folder, wanted, &data);
    if (!data.found && !character) {
        snprintf(wanted, sizeof wanted, "%s\\characters\\*.character", folder);
        find_first(folder, wanted, &data);
    }
    if (data.found)
        return data;
    snprintf(data.told, sizeof data.told,
        "Nobody can come on stage without a character's data file. Looked for:\n%s\n"
        "Such files are made from your own copy of Zenless Zone Zero. They belong to HoYoverse and do not come with the "
        "viewer.\n"
        "How to make them: README.md, under \"Game data\".",
        wanted);
    return data;
}

void game_data_refuse(GameData *data, const char *why)
{
    data->found = false;
    snprintf(data->told, sizeof data->told,
        "This character's data file cannot be used:\n%s\n"
        "What is wrong: %.1000s\n"
        "How to make it anew: README.md, under \"Game data\".",
        data->file, why);
}

// Those are called an outfit or a form, and the first of them, which is that file's own, the default one or their own.
static int find_beside(const char *whose, const char *called, const char *first, int most, char files[][LONGEST_FILE], Reason *left_out)
{
    char wanted[LONGEST_FILE + 16];
    int folder = (int)(strrchr(whose, '\\') + 1 - whose), stem = (int)(strrchr(whose, '.') - whose), count = 0;
    snprintf(wanted, sizeof wanted, "%.*s.*.%s", stem, whose, called);
    WIN32_FIND_DATAA file;
    HANDLE search = FindFirstFileA(wanted, &file);
    if (search == INVALID_HANDLE_VALUE)
        return 0;
    do {
        const char *rest = file.cFileName + stem - folder + 1;
        if (file.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY || strchr(rest, '.') != strrchr(rest, '.'))  // that is of one of their forms
            continue;
        if (folder + strlen(file.cFileName) >= LONGEST_FILE) {
            tell_more(left_out, "The %s in %s is left out: with its folder that name is too long, by %d letters.", called, file.cFileName,
                folder + (int)strlen(file.cFileName) - LONGEST_FILE + 1);
            continue;
        }
        if (count == most) {
            tell_more(left_out, "The %s in %s is left out: there is room for no more than %d %ss besides %s one.", called, file.cFileName, most, called, first);
            continue;
        }
        int at = count++;
        for (; at && _stricmp(files[at - 1] + folder, file.cFileName) > 0; at--)
            strcpy(files[at], files[at - 1]);
        snprintf(files[at], LONGEST_FILE, "%.*s%s", folder, whose, file.cFileName);
    } while (FindNextFileA(search, &file));
    FindClose(search);
    return count;
}

int game_data_outfits(const char *whose, char files[MOST_OUTFITS][LONGEST_FILE], Reason *left_out)
{
    return find_beside(whose, "outfit", "the default", MOST_OUTFITS, files, left_out);
}

int game_data_forms(const char *whose, char files[MOST_FORMS - 1][LONGEST_FILE], Reason *left_out)
{
    return find_beside(whose, "form", "their own", MOST_FORMS - 1, files, left_out);
}
