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

void track_take(const Track *track, double frame, float *value)
{
    uint32_t last = track->head->keys - 1, numbers = numbers_in_key(track->head->moves);
    uint32_t before = frame < last ? (uint32_t)frame : last, after = before < last ? before + 1 : last;
    float share = before < last ? (float)(frame - before) : 0;
    const float *from = &track->keys[(size_t)before * numbers], *to = &track->keys[(size_t)after * numbers];

    // A turn can be written down in two ways, each the other times -1. From one to the next it goes the short way round.
    uint32_t turn = numbers == 4 ? 0 : 3;  // where it begins, if there is one
    float along_it = 0;
    for (uint32_t i = turn; i < turn + 4 && numbers >= 4; i++)
        along_it += from[i] * to[i];
    for (uint32_t i = 0; i < numbers; i++)
        value[i] = from[i] + ((along_it < 0 && i >= turn && i < turn + 4 ? -1.0f : 1.0f) * to[i] - from[i]) * share;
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
