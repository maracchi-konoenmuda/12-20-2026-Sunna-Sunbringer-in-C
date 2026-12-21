#include "alike.h"

// What a thing is in the default outfit. In that itself nothing is said of it: there each is itself.
static int32_t in_default(const int32_t *all, uint32_t number) { return all ? all[number] : (int32_t)number; }

static void find(const int32_t *from, uint32_t from_count, const int32_t *to, uint32_t to_count, int32_t *found)
{
    for (uint32_t i = 0; i < to_count; i++) {
        int32_t which = in_default(to, i);
        found[i] = -1;
        for (uint32_t k = 0; which >= 0 && k < from_count && found[i] < 0; k++)
            if (in_default(from, k) == which)
                found[i] = (int32_t)k;
    }
}

void alike_find(const Character *from, const Character *to, Alike *alike)
{
    alike->from = from;
    alike->to = to;
    find(from->bone_in_default, from->bone_count, to->bone_in_default, to->bone_count, alike->bones);
    find(from->shape_in_default, from->shape_count, to->shape_in_default, to->shape_count, alike->shapes);
}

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
