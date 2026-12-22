#include "cat_file.h"

#include <windows.h>

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static_assert(sizeof(CatHead) == 12 && sizeof(CatCall) == 160 && sizeof(CatLeave) == 16);

enum { MOST_CALLS = 256 };
static const float kFurthest = 100;     // metres from them
static const float kLatest = 10000;     // of their clip's frames, or seconds
static const float kLongestBlend = 10;  // seconds

// Where it is to be: false if the character's file does not lie where those do.
static bool find(const char *character_file, char *path, size_t size)
{
    const char *name = strrchr(character_file, '\\'), *ending = name ? strrchr(name, '.') : nullptr, *folder = name;
    while (folder && folder > character_file && folder[-1] != '\\')
        folder--;
    if (!ending || folder == character_file)
        return false;
    int length = snprintf(path, size, "%.*scats\\%.*s.cat", (int)(folder - character_file), character_file, (int)(ending - name - 1), name + 1);
    return length > 0 && (size_t)length < size;
}

static bool is_there(const char *path)
{
    wchar_t wide[MAX_PATH];
    return MultiByteToWideChar(CP_UTF8, 0, path, -1, wide, MAX_PATH) && GetFileAttributesW(wide) != INVALID_FILE_ATTRIBUTES;
}

static bool within(float number, float least, float most) { return number >= least && number <= most; }  // false for what is no number

static bool good_call(const CatCall *call, const Character *cat)
{
    return call->clip.text[0] && memchr(call->clip.text, 0, WORDS_SIZE) && call->when <= CALL_AFTER && within(call->moment, 0, kLatest) &&
           within(call->unseen_from, 0, kLatest) && within(call->right, -kFurthest, kFurthest) && within(call->ahead, -kFurthest, kFurthest) &&
           within(call->turned, -kFurthest, kFurthest) && call->does < cat->clip_count && cat->clips[call->does].head->frames &&
           within(call->into, 0, cat->clips[call->does].head->length);
}

// It goes on into another clip only later than it came into this one: so it never goes from clip to clip without end.
static bool good_leave(const CatLeave *leave, const Character *cat)
{
    return leave->from < cat->clip_count && leave->to < cat->clip_count && cat->clips[leave->from].head->frames && cat->clips[leave->to].head->frames &&
           leave->at > 0.001f && within(leave->at, 0, cat->clips[leave->from].head->length) && within(leave->blend, 0, kLongestBlend);
}

static bool read_rules(CatFile *cat, Reason *why)
{
    for (uint32_t i = 0; i < cat->head->calls; i++)
        if (!good_call(&cat->calls[i], &cat->character))
            return refuse(why, "when it comes makes no sense, in number %u.", i);
    for (uint32_t i = 0; i < cat->head->leaves; i++)
        if (!good_leave(&cat->leaves[i], &cat->character))
            return refuse(why, "how its clips follow one another makes no sense, in number %u.", i);
    return true;
}

static bool read_cat(CatFile *cat, size_t size, Reason *why)
{
    const uint8_t *next = (const uint8_t *)cat->file + sizeof(FileHead), *end = (const uint8_t *)cat->file + size;
    const CatHead *head = cat->head = (const CatHead *)next;
    if ((size_t)(end - next) < sizeof *head)
        return refuse(why, "it ends in the middle of its first numbers.");
    next += sizeof *head;
    if (head->calls > MOST_CALLS || head->leaves > MOST_CALLS || !within(head->fades, 0, kLongestBlend) ||
        (size_t)(end - next) < head->calls * sizeof(CatCall) + head->leaves * sizeof(CatLeave))
        return refuse(why, "its first numbers make no sense.");
    cat->calls = (const CatCall *)next;
    cat->leaves = (const CatLeave *)(cat->calls + head->calls);
    next = (const uint8_t *)(cat->leaves + head->leaves);
    return character_take(next, (size_t)(end - next), &cat->character, why) && read_rules(cat, why);
}

bool cat_file_load(const char *character_file, CatFile *cat, Reason *why)
{
    *cat = (CatFile){};
    char path[sizeof cat->path] = "";
    if ((cat->missing = !find(character_file, path, sizeof path)))
        return refuse(why, "it can be nowhere beside that file.");
    memcpy(cat->path, path, sizeof path);
    if ((cat->missing = !is_there(path)))
        return refuse(why, "it is not there.");
    size_t size = 0;
    if (!(cat->file = read_data_file(path, &(DataKind){"CAT FILE", CAT_VERSION, "a cat's"}, &size, why)))
        return false;
    if (read_cat(cat, size, why))
        return true;
    cat_file_free(cat);
    memcpy(cat->path, path, sizeof path);
    return false;
}

void cat_file_free(CatFile *cat)
{
    character_free(&cat->character);
    free(cat->file);
    *cat = (CatFile){};
}
