// The numbers and colours of an effect that change as it goes on. at is from 0 to 1, or seconds, as what they belong to has it; lot is what was
// drawn by lot for it, from 0 to 1.
#pragma once

#include "effects_file.h"

float curve_at(const EffectsFile *effects, Curve curve, float at);
float changing_at(const EffectsFile *effects, const Changing *changing, float at, float lot);

typedef struct Tinge {
    float part[4];  // red, green, blue, alpha
} Tinge;

Tinge tint_at(const EffectsFile *effects, const Tint *tint, float at, float lot);

static inline float mixed(float from, float to, float share) { return from + (to - from) * share; }
