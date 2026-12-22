#include "backdrop.h"

#include "reader.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// Where it is to be: false if the character's file does not lie where those do.
static bool find(const char *character_file, char *path, size_t size)
{
    static const char kFolder[] = "\\characters\\", kEnding[] = ".character";
    const char *name = strrchr(character_file, '\\');
    const char *ending = name ? strrchr(name, '.') : nullptr;
    if (!ending || _stricmp(ending, kEnding))
        return false;
    const char *folder = name + 1 - strlen(kFolder);
    if (folder < character_file || _strnicmp(folder, kFolder, strlen(kFolder)))
        return false;
    int length = snprintf(path, size, "%.*s\\stages\\%.*s.stage", (int)(folder - character_file), character_file,
        (int)(ending - name - 1), name + 1);
    return length > 0 && (size_t)length < size;
}

bool backdrop_load(const char *character_file, Backdrop *backdrop, Reason *why)
{
    *backdrop = (Backdrop){};
    char path[sizeof backdrop->path];
    if (!find(character_file, path, sizeof path) || !file_is_there(path))
        return true;
    memcpy(backdrop->path, path, sizeof path);
    size_t size = 0;
    uint8_t *file = read_data_file(path, &(DataKind){"BACKDROP", BACKDROP_VERSION, "a stage's"}, &size, why);
    if (!file)
        return false;
    const uint8_t *next = file + sizeof(FileHead), *end = file + size;
    if (size >= sizeof(FileHead) + sizeof backdrop->high) {
        memcpy(&backdrop->high, next, sizeof backdrop->high);
        next += sizeof backdrop->high;
    }
    if (!(backdrop->high > 0 && backdrop->high < 100)) {
        free(file);
        return refuse(why, "it has no size.");
    }
    const TextureHead *head = (const TextureHead *)next;
    size_t room = (size_t)(end - next);
    if (room < sizeof *head || head->format != TEXTURE_RGBA_AS_SEEN || !head->size || size_of_texture(head) != head->size ||
        room - sizeof *head != head->size) {
        free(file);
        return refuse(why, "there is no picture in it that can be shown.");
    }
    backdrop->file = file;
    backdrop->texture = (Texture){head, next + sizeof *head};
    return true;
}

void backdrop_free(Backdrop *backdrop)
{
    free(backdrop->file);
    *backdrop = (Backdrop){};
}
