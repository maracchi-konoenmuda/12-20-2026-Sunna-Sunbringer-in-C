#include "alike.h"

// In the default outfit itself nothing is said of it: there each is itself.
static int32_t in_default(const int32_t *all, uint32_t number) { return all ? all[number] : (int32_t)number; }

const Clip *alike_clip(const Character *from, const Character *to, const Clip *clip)
{
    if (!clip)
        return nullptr;
    int32_t which = in_default(from->clip_in_default, (uint32_t)(clip - from->clips));
    for (uint32_t i = 0; which >= 0 && i < to->clip_count; i++)
        if (in_default(to->clip_in_default, i) == which)
            return &to->clips[i];
    return nullptr;
}
