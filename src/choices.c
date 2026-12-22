#include "choices.h"

#include <windows.h>

#include <shlobj.h>
#include <stdio.h>
#include <string.h>

void choices_own_file(char *path, int size)
{
    wchar_t *folder = nullptr;
    char name[MAX_PATH * 3] = "";
    *path = 0;
    if (SUCCEEDED(SHGetKnownFolderPath(&FOLDERID_LocalAppData, 0, nullptr, &folder)) &&
        WideCharToMultiByte(CP_UTF8, 0, folder, -1, name, sizeof name, nullptr, nullptr)) {
        char own[sizeof name + 32];
        snprintf(own, sizeof own, "%s\\Sunna in C", name);
        CreateDirectoryA(own, nullptr);  // it may be there already
        if (snprintf(path, (size_t)size, "%s\\choices.txt", own) >= size)
            *path = 0;
    }
    CoTaskMemFree(folder);
}

static Choice *find(Choices *choices, const char *name)
{
    for (int i = 0; i < choices->count; i++)
        if (!strcmp(choices->all[i].name, name))
            return &choices->all[i];
    return nullptr;
}

// False if there is no room for it.
static bool put(Choices *choices, const char *name, const char *value)
{
    Choice *choice = find(choices, name);
    if (!choice) {
        if (choices->count == MOST_CHOICES || strlen(name) >= CHOICE_SIZE)
            return false;
        choice = &choices->all[choices->count++];
        strcpy(choice->name, name);
    }
    snprintf(choice->value, sizeof choice->value, "%s", value);
    return true;
}

// False if it cannot be read, or is not there.
static bool read_file(Choices *choices)
{
    FILE *from = fopen(choices->file, "rb");
    if (!from)
        return false;
    char line[2 * CHOICE_SIZE];
    while (fgets(line, sizeof line, from)) {
        line[strcspn(line, "\r\n")] = 0;
        char *value = strstr(line, ": ");
        if (!value || value == line)
            continue;
        *value = 0;
        put(choices, line, value + 2);
    }
    fclose(from);
    return true;
}

void choices_read(const char *file, Choices *choices)
{
    *choices = (Choices){};
    if (!file || !*file || strlen(file) >= sizeof choices->file - sizeof ".unfinished")
        return;
    strcpy(choices->file, file);
    read_file(choices);
}

const char *choices_get(const Choices *choices, const char *name)
{
    for (int i = 0; i < choices->count; i++)
        if (!strcmp(choices->all[i].name, name))
            return choices->all[i].value;
    return "";
}

// Beside the old file first, so that one which cannot be written to its end leaves that as it was.
static void write_file(const Choices *choices)
{
    char unfinished[sizeof choices->file + 16];
    snprintf(unfinished, sizeof unfinished, "%s.unfinished", choices->file);
    FILE *to = fopen(unfinished, "wb");
    if (!to)
        return;
    for (int i = 0; i < choices->count; i++)
        fprintf(to, "%s: %s\n", choices->all[i].name, choices->all[i].value);
    bool written = !ferror(to);
    if (fclose(to) || !written || !MoveFileExA(unfinished, choices->file, MOVEFILE_REPLACE_EXISTING))
        DeleteFileA(unfinished);
}

void choices_set(Choices *choices, const char *name, const char *value)
{
    if (!strcmp(choices_get(choices, name), value) || !put(choices, name, value) || !*choices->file)
        return;
    Choices now = {};  // another viewer may have written there since
    strcpy(now.file, choices->file);
    if (!read_file(&now))
        now = *choices;
    if (put(&now, name, value))
        write_file(&now);
}
