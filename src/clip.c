#include "clip.h"

Moment clip_moment(const Clip *clip, int64_t microseconds)
{
    if (!clip)
        return (Moment){};
    double all = (double)(microseconds > 0 ? microseconds : 0) / 1e6, length = clip->head->length;
    if (!clip->head->goes_round)
        return (Moment){.clip = clip, .seconds = fmin(all, length), .round = 1};
    double seconds = fmod(all, length);
    return (Moment){.clip = clip, .seconds = seconds, .round = llround((all - seconds) / length) + 1};
}

int64_t clip_length(const Clip *clip) { return llround((double)clip->head->length * 1e6); }

bool clip_can_be_played(const Clip *clip) { return !*clip->head->why_not.text; }

const Clip *clip_after(const Character *character, const Clip *clip)
{
    return clip->head->then < 0 ? nullptr : &character->clips[clip->head->then];
}

const Clip *clip_find(const Character *character, ClipUse use, uint32_t before)
{
    for (uint32_t i = 0; i < character->clip_count; i++)
        if (character->clips[i].head->use == use && clip_can_be_played(&character->clips[i]) && !before--)
            return &character->clips[i];
    return nullptr;
}
