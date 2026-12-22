#include "cat_file.h"

#include <windows.h>

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static_assert(sizeof(CatHead) == 196 && sizeof(CatCall) == 160 && sizeof(CatState) == 68 && sizeof(CatWay) == 32);

enum { MOST_OF_A_KIND = 256 };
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

static bool good_time(float seconds) { return within(seconds, 0, kLatest); }
static bool good_state(const CatFile *cat, uint32_t state) { return state < cat->head->states; }
static const Clip *clip_of(const CatFile *cat, uint32_t state) { return &cat->character.clips[cat->states[state].clip]; }

static bool good_call(const CatFile *cat, const CatCall *call)
{
    return call->clip.text[0] && memchr(call->clip.text, 0, WORDS_SIZE) && call->when <= CALL_AFTER && good_time(call->moment) && good_time(call->unseen_from) &&
           within(call->right, -kFurthest, kFurthest) && within(call->ahead, -kFurthest, kFurthest) && within(call->turned, -kFurthest, kFurthest) &&
           good_state(cat, call->state) && within(call->into, 0, clip_of(cat, call->state)->head->length);
}

// It goes on into another only later than it came into this one: so it never goes from one to the next without end.
static bool good_way(const CatFile *cat, const CatWay *way)
{
    return good_state(cat, way->from) && good_state(cat, way->to) && way->when <= WAY_TOO_FAR && within(way->blend, 0, kLongestBlend) &&
           (way->when != WAY_AT || (way->at > 0.001f && within(way->at, 0, clip_of(cat, way->from)->head->length))) &&
           within(way->into, 0, clip_of(cat, way->to)->head->length) && way->in_step <= 1 && way->with <= 1;
}

static bool good_curve(const CatCurve *curve)
{
    for (int i = 0; i < CAT_BENDS; i++)
        if (!within(curve->at[i], i ? curve->at[i - 1] : -kFurthest, kFurthest) || !within(curve->gives[i], -kFurthest, kFurthest))
            return false;
    return true;
}

static bool good_follows(const CatFollows *follows)
{
    const float *times[] = {&follows->aside_after, &follows->around_after, &follows->walks_least, &follows->walks_most, &follows->waits_least, &follows->waits_most,
        &follows->too_far_for, &follows->not_again_for, &follows->fades, &follows->looks_ahead};
    const float *lengths[] = {&follows->around_from, &follows->runs_from, &follows->stands_to, &follows->walks_from, &follows->walks_to, &follows->up_to,
        &follows->aside_runs_from, &follows->around_least, &follows->around_most, &follows->around_to, &follows->too_far, &follows->quickly, &follows->at_most,
        &follows->clear, &follows->aside_at_most};
    for (size_t i = 0; i < sizeof times / sizeof *times; i++)
        if (!good_time(*times[i]))
            return false;
    for (size_t i = 0; i < sizeof lengths / sizeof *lengths; i++)
        if (!within(*lengths[i], 0, kFurthest))
            return false;
    return good_curve(&follows->sidewards) && good_curve(&follows->onwards) && within(follows->right, -kFurthest, kFurthest) && within(follows->ahead, -kFurthest, kFurthest);
}

static bool read_rules(CatFile *cat, Reason *why)
{
    for (uint32_t i = 0; i < cat->head->states; i++)
        if (!memchr(cat->states[i].name.text, 0, NAME_SIZE) || cat->states[i].clip >= cat->character.clip_count || !clip_of(cat, i)->head->frames)
            return refuse(why, "what it does makes no sense, in number %u.", i);
    if (cat->head->body >= cat->character.bone_count)
        return refuse(why, "it has no such bone in the middle of it.");
    for (uint32_t i = 0; i < cat->head->calls; i++)
        if (!good_call(cat, &cat->calls[i]))
            return refuse(why, "when it comes makes no sense, in number %u.", i);
    for (uint32_t i = 0; i < cat->head->ways; i++) {
        const CatWay *way = &cat->ways[i];
        if (!good_way(cat, way))
            return refuse(why, "how its clips follow one another makes no sense, in number %u.", i);
        cat->can_follow |= way->when == WAY_WALKS || way->when == WAY_RUNS;
    }
    for (uint32_t i = 0; i < cat->head->moves; i++)
        if (!memchr(cat->moves[i].text, 0, NAME_SIZE))
            return refuse(why, "when they move makes no sense, in number %u.", i);
    return good_follows(&cat->head->follows) || refuse(why, "how it goes along with them makes no sense.");
}

static bool read_cat(CatFile *cat, size_t size, Reason *why)
{
    const uint8_t *next = (const uint8_t *)cat->file + sizeof(FileHead), *end = (const uint8_t *)cat->file + size;
    const CatHead *head = cat->head = (const CatHead *)next;
    if ((size_t)(end - next) < sizeof *head)
        return refuse(why, "it ends in the middle of its first numbers.");
    next += sizeof *head;
    if (head->calls > MOST_OF_A_KIND || head->states > MOST_OF_A_KIND || head->ways > MOST_OF_A_KIND || head->moves > MOST_OF_A_KIND || !within(head->fades, 0, kLongestBlend) ||
        (size_t)(end - next) < head->calls * sizeof(CatCall) + head->states * sizeof(CatState) + head->ways * sizeof(CatWay) + head->moves * sizeof(Name))
        return refuse(why, "its first numbers make no sense.");
    cat->calls = (const CatCall *)next;
    cat->states = (const CatState *)(cat->calls + head->calls);
    cat->ways = (const CatWay *)(cat->states + head->states);
    cat->moves = (const Name *)(cat->ways + head->ways);
    next = (const uint8_t *)(cat->moves + head->moves);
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
