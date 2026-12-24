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

// Those of that clip, if it has any.
static const AfterImages *of_clip(const EffectsFile *effects, const char *figure, const Clip *clip)
{
    for (uint32_t i = 0; effects->file && clip && i < effects->head->after_images; i++) {
        const AfterImages *of = &effects->after_images[i];
        if (!strcmp(of->figure.text, figure) && !strcmp(effects->clips[of->clip].text, clip->head->name.text))
            return of;
    }
    return nullptr;
}

typedef struct Leaving {  // when they leave them, in their time
    int64_t first, end, every;
} Leaving;

static Leaving leaving(const AfterImages *of, const Doing *doing)
{
    int64_t clip_began = doing->since - in_microseconds(doing->from / doing->clip->head->rate), every = in_microseconds(of->every);
    return (Leaving){clip_began + in_microseconds(of->from), clip_began + in_microseconds(of->until), every > 0 ? every : 1};
}

int64_t after_images_due_in(const EffectsFile *effects, const char *figure, const Doing *doing, int64_t time, int64_t most)
{
    const AfterImages *of = of_clip(effects, figure, doing->clip);
    if (!of)
        return most;
    Leaving when = leaving(of, doing);
    int64_t next = time < when.first ? when.first : when.first + ((time - when.first) / when.every + 1) * when.every;
    return next < when.end && next - time < most ? next - time : most;
}

size_t after_images_at(const EffectsFile *effects, const char *figure, const Doing *doing, int64_t time, AfterImage images[MOST_AFTER_IMAGES])
{
    const AfterImages *of = of_clip(effects, figure, doing->clip);
    if (!of)
        return 0;
    Leaving when = leaving(of, doing);
    int64_t lasts = in_microseconds(of->lasts), last = time < when.end ? time : when.end - 1;
    if (last < when.first)
        return 0;
    size_t count = 0;
    for (int64_t at = when.first + (last - when.first) / when.every * when.every; count < of->most && at >= when.first && at >= doing->since && time - at < lasts; at -= when.every)
        images[count++] = (AfterImage){at, between(0, curve_at(effects, of->shows, (float)(time - at) / (float)lasts), 1)};
    return count;
}
