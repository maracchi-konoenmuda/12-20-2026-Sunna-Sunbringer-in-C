#include "clip.h"

Moment clip_moment(const Clip *clip, int64_t microseconds)
{
    if (!clip)
        return (Moment){};
    double all = (double)microseconds / 1e6, length = clip->head->length, seconds = fmod(all, length);
    return (Moment){.clip = clip, .seconds = seconds, .round = llround((all - seconds) / length) + 1};
}

const Clip *clip_find(const Character *character, ClipUse use, uint32_t before)
{
    for (uint32_t i = 0; i < character->clip_count; i++)
        if (character->clips[i].head->use == use && !before--)
            return &character->clips[i];
    return nullptr;
}
