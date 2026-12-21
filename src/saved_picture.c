#include "saved_picture.h"

#include <windows.h>

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void saved_pictures_own_folder(char *path, int size)
{
    char program[MAX_PATH] = "";
    GetModuleFileNameA(nullptr, program, sizeof program);
    char *name = strrchr(program, '\\');
    if (name)
        *name = 0;
    snprintf(path, (size_t)size, "%s\\..\\pictures", program);
}

// A name for the next one after all there are: "NAME 1.png", "NAME 2.png". Too long a one is refused by Windows.
static bool find_name(const char *folder, const char *whose, char path[MAX_PATH], Reason *why)
{
    char given[NAME_SIZE], full[MAX_PATH], wanted[MAX_PATH + NAME_SIZE + 8];
    snprintf(given, sizeof given, "%s", whose && *whose ? whose : "Stage");
    for (char *letter = given; *letter; letter++)
        if ((unsigned char)*letter < ' ' || strchr("\\/:*?\"<>|", *letter))  // what a file's name cannot have
            *letter = '-';
    DWORD length = GetFullPathNameA(folder, sizeof full, full, nullptr);
    if (!length || length >= sizeof full)
        return refuse(why, "The folder's name is too long: %.300s", folder);
    CreateDirectoryA(full, nullptr);  // it may be there already
    snprintf(wanted, sizeof wanted, "%s\\%s *.png", full, given);

    unsigned long last = 0;
    WIN32_FIND_DATAA file;
    HANDLE search = FindFirstFileA(wanted, &file);
    if (search != INVALID_HANDLE_VALUE) {
        do {
            unsigned long number = strtoul(file.cFileName + strlen(given), nullptr, 10);
            last = number > last && number < ULONG_MAX ? number : last;
        } while (FindNextFileA(search, &file));
        FindClose(search);
    }
    if (snprintf(path, MAX_PATH, "%s\\%s %lu.png", full, given, last + 1) >= MAX_PATH)
        return refuse(why, "The folder's name is too long: %.300s", full);
    return true;
}

static bool save(const Viewer *viewer, Drawing *drawing, const char *path, Reason *why)
{
    Frame frame = viewer_frame(viewer);
    for (size_t i = 0; i < MOST_OVERLAYS; i++)
        frame.overlays[i] = (Overlay){};
    Picture picture = {};
    bool saved = drawing_draw(drawing, &frame, why) && drawing_read(drawing, &picture, why);
    if (saved && !picture_save_png(&picture, path, why)) {
        saved = false;
        DeleteFileA(path);  // the name was free before: what there is now is no whole picture
    }
    picture_free(&picture);
    return saved;
}

void saved_picture_if_asked(Viewer *viewer, Drawing *drawing)
{
    if (!viewer->picture_asked)
        return;
    viewer->picture_asked = false;
    char path[MAX_PATH] = "";
    Reason why = {};
    bool saved = viewer->pictures
                     ? find_name(viewer->pictures, viewer->them.worn->character.name, path, &why) && save(viewer, drawing, path, &why)
                     : refuse(&why, "A script has to say where its pictures go: --pictures FOLDER");
    viewer_tell_of_picture(viewer, saved, saved ? path : why.text);
}
