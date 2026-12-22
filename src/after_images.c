#include "after_images.h"

#include "changing.h"

#include <string.h>

bool after_images_of(const EffectsFile *effects, const char *figure)
{
    for (uint32_t i = 0; effects->file && i < effects->head->after_images; i++)
        if (!strcmp(effects->after_images[i].figure.text, figure))
            return true;
    return false;
}

static int64_t in_microseconds(float seconds) { return llroundf(seconds * 1e6f); }

static size_t left_by(const EffectsFile *effects, const AfterImages *of, const Doing *doing, int64_t time, AfterImage images[MOST_AFTER_IMAGES])
{
    int64_t clip_began = doing->since - in_microseconds(doing->from / doing->clip->head->rate);
    int64_t first = clip_began + in_microseconds(of->from), end = clip_began + in_microseconds(of->until);
    int64_t every = in_microseconds(of->every), lasts = in_microseconds(of->lasts), last = time < end ? time : end - 1;
    if (last < first || every <= 0)
        return 0;
    size_t count = 0;
    for (int64_t at = first + (last - first) / every * every; count < of->most && at >= first && at >= doing->since && time - at < lasts; at -= every)
        images[count++] = (AfterImage){at, between(0, curve_at(effects, of->shows, (float)(time - at) / (float)lasts), 1)};
    return count;
}

size_t after_images_at(const EffectsFile *effects, const char *figure, const Doing *doing, int64_t time, AfterImage images[MOST_AFTER_IMAGES])
{
    for (uint32_t i = 0; effects->file && doing->clip && i < effects->head->after_images; i++) {
        const AfterImages *of = &effects->after_images[i];
        if (!strcmp(of->figure.text, figure) && !strcmp(effects->clips[of->clip].text, doing->clip->head->name.text))
            return left_by(effects, of, doing, time, images);
    }
    return 0;
}
