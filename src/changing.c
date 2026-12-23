#include "changing.h"

// Between two keys whose weights count it is a Bezier curve, of which the time is one cubic and the value another. Which part of it is at that
// time is found by halving.
static float weighed(const CurveKey *a, const CurveKey *b, float share)
{
    float span = b->at - a->at;
    float after = a->bends & 2 ? a->weight_after : 1 / 3.0f, before = b->bends & 1 ? b->weight_before : 1 / 3.0f;
    float low = 0, high = 1, part = share;
    for (int i = 0; i < 24; i++) {
        float rest = 1 - part;
        float time = 3 * rest * rest * part * after + 3 * rest * part * part * (1 - before) + part * part * part;
        if (time < share)
            low = part;
        else
            high = part;
        part = (low + high) / 2;
    }
    float rest = 1 - part;
    return rest * rest * rest * a->value + 3 * rest * rest * part * (a->value + after * a->slope_after * span) +
           3 * rest * part * part * (b->value - before * b->slope_before * span) + part * part * part * b->value;
}

float curve_at(const EffectsFile *effects, Curve curve, float at)
{
    if (!curve.count)
        return 0;
    const CurveKey *keys = effects->keys + curve.first, *last = keys + curve.count - 1;
    if (at <= keys->at)
        return keys->value;
    if (at >= last->at)
        return last->value;
    const CurveKey *b = keys + 1;
    while (b->at <= at)
        b++;
    const CurveKey *a = b - 1;
    if (a->bends & 4)
        return a->value;
    float span = b->at - a->at, t = (at - a->at) / span, t2 = t * t, t3 = t2 * t;
    if (a->bends & 2 || b->bends & 1)
        return weighed(a, b, t);
    return (2 * t3 - 3 * t2 + 1) * a->value + (t3 - 2 * t2 + t) * a->slope_after * span + (3 * t2 - 2 * t3) * b->value +
           (t3 - t2) * b->slope_before * span;
}

float changing_at(const EffectsFile *effects, const Changing *changing, float at, float lot)
{
    switch (changing->by) {
    case CHANGES_ALONG:
        return changing->most * curve_at(effects, changing->high, at);
    case CHANGES_BETWEEN_CURVES:
        return mixed(changing->least * curve_at(effects, changing->low, at), changing->most * curve_at(effects, changing->high, at), lot);
    case CHANGES_BETWEEN:
        return mixed(changing->least, changing->most, lot);
    default:
        return changing->most;
    }
}

// Oklab, and back: how a gradient that blends as it is seen mixes two colours (Unity's "perceptual blend").
static Vector to_oklab(const float *c)
{
    float l = cbrtf(0.4122214708f * c[0] + 0.5363325363f * c[1] + 0.0514459929f * c[2]);
    float m = cbrtf(0.2119034982f * c[0] + 0.6806995451f * c[1] + 0.1073969566f * c[2]);
    float s = cbrtf(0.0883024619f * c[0] + 0.2817188376f * c[1] + 0.6299787005f * c[2]);
    return (Vector){0.2104542553f * l + 0.7936177850f * m - 0.0040720468f * s, 1.9779984951f * l - 2.4285922050f * m + 0.4505937099f * s,
        0.0259040371f * l + 0.7827717662f * m - 0.8086757660f * s};
}

static Vector from_oklab(Vector c)
{
    float l = c.x + 0.3963377774f * c.y + 0.2158037573f * c.z, m = c.x - 0.1055613458f * c.y - 0.0638541728f * c.z;
    float s = c.x - 0.0894841775f * c.y - 1.2914855480f * c.z;
    l *= l * l;
    m *= m * m;
    s *= s * s;
    return (Vector){4.0767416621f * l - 3.3077115913f * m + 0.2309699292f * s, -1.2684380046f * l + 2.6097574011f * m - 0.3413193965f * s,
        -0.0041960863f * l - 0.7034186147f * m + 1.7076147010f * s};
}

static float share_of(uint32_t kind, float from, float to, float at)
{
    return kind == GRADIENT_STEPS || to <= from ? 1 : between(0, (at - from) / (to - from), 1);
}

static Tinge gradient_at(const EffectsFile *effects, const Gradient *gradient, float at)
{
    Tinge colour = {{1, 1, 1, 1}};
    if (gradient->colours) {
        const ColourKey *first = effects->colour_keys + gradient->first_colour, *last = first + gradient->colours - 1, *b = first;
        while (b < last && b->at < at)
            b++;
        const ColourKey *a = b > first ? b - 1 : b;
        float share = share_of(gradient->kind, a->at, b->at, at);
        if (gradient->kind == GRADIENT_AS_SEEN) {
            Vector from = to_oklab(a->colour), to = to_oklab(b->colour);
            Vector now = from_oklab(sum(from, scaled(from_to(from, to), share)));
            colour = (Tinge){{now.x, now.y, now.z, 1}};
        } else {
            for (int i = 0; i < 3; i++)
                colour.part[i] = mixed(a->colour[i], b->colour[i], share);
        }
    }
    if (gradient->alphas) {
        const AlphaKey *first = effects->alpha_keys + gradient->first_alpha, *last = first + gradient->alphas - 1, *b = first;
        while (b < last && b->at < at)
            b++;
        const AlphaKey *a = b > first ? b - 1 : b;
        colour.part[3] = mixed(a->alpha, b->alpha, share_of(gradient->kind, a->at, b->at, at));
    }
    return colour;
}

static Tinge mixed_colours(Tinge from, Tinge to, float share)
{
    for (int i = 0; i < 4; i++)
        from.part[i] = mixed(from.part[i], to.part[i], share);
    return from;
}

Tinge tint_at(const EffectsFile *effects, const Tint *tint, float at, float lot)
{
    Tinge from = {{tint->from[0], tint->from[1], tint->from[2], tint->from[3]}}, to = {{tint->to[0], tint->to[1], tint->to[2], tint->to[3]}};
    switch (tint->by) {
    case TINT_ALONG:
        return gradient_at(effects, &tint->high, at);
    case TINT_BETWEEN:
        return mixed_colours(from, to, lot);
    case TINT_BETWEEN_GRADIENTS:
        return mixed_colours(gradient_at(effects, &tint->low, at), gradient_at(effects, &tint->high, at), lot);
    case TINT_ANY_OF:
        return gradient_at(effects, &tint->high, lot);
    default:
        return to;
    }
}
