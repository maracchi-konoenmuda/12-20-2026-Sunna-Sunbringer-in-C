#include "energy.h"

#include "driving.h"

#include <math.h>

static const double kOne = 1e8;

static int64_t so_much(float amount) { return llround((double)amount * kOne); }

static void give(const Character *character, int64_t amount, Energy *energy)
{
    int64_t most = so_much(character->energy->most), has = energy->has + amount;
    energy->has = has < 0 ? 0 : has > most ? most : has;
}

float energy_of(const Energy *energy) { return (float)((double)energy->has / kOne); }

void energy_begin(const Character *character, Energy *energy)
{
    if (!energy_is_known(character) || energy->next > 0)
        return;
    give(character, so_much(character->energy->at_first), energy);
    energy->next = llround((double)character->energy->again_after * 1e6);
}

void energy_wait(const Character *character, bool in_fight, int64_t microseconds, Energy *energy)
{
    energy->next = energy->next > microseconds ? energy->next - microseconds : 0;
    if (energy->shuts > microseconds) {
        energy->shuts -= microseconds;
    } else if (energy->shuts) {
        energy->shuts = 0;
        energy->open = 0;
    }
    if (energy_is_known(character) && in_fight)
        give(character, llround((double)character->energy->a_second * (double)microseconds * kOne / 1e6), energy);
}

void energy_pass(const Character *character, uint32_t driven, float from, float to, Energy *energy)
{
    for (uint32_t i = 0; energy_is_known(character) && i < character->energy->changes; i++) {
        const EnergyChange *change = &character->energy_changes[i];
        if (change->driven != driven || change->seconds < from || change->seconds >= to)
            continue;
        give(character, so_much(change->by), energy);
        energy->open = (energy->open | change->opens) & ~change->shuts;
        if (change->opens || change->shuts)
            energy->shuts = llround((double)change->opens_for * 1e6);
    }
}

Press energy_asks(const Character *character, const Energy *energy)
{
    if (!energy_is_known(character))
        return PRESS_SPECIAL;
    if (energy->open & character->energy->open_for && driving_answers(character, PRESS_SECOND_EX_SPECIAL))
        return PRESS_SECOND_EX_SPECIAL;
    return energy->has >= so_much(character->energy->needs) && driving_answers(character, PRESS_EX_SPECIAL) ? PRESS_EX_SPECIAL : PRESS_SPECIAL;
}
