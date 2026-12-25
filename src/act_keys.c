#include "act_keys.h"

// The game's own, as far as it has one: nobody attacks them here, and there is no team, so a blow to be met and a chain attack are asked for by a key.
const ActKey kActKeys[] = {
    {PRESS_ATTACK, KEY_LEFT_MOUSE, "Attack"},
    {PRESS_EVADE, KEY_SHIFT, "Evade"},
    {PRESS_EVADE, KEY_RIGHT_MOUSE, "Evade"},
    {PRESS_WHICHEVER_SPECIAL, 'E', "Special"},
    {PRESS_ULTIMATE, 'Q', "Ultimate"},
    {PRESS_COUNTER, '8', "Counter"},
    {PRESS_HEAVY_BLOW, '9', "Heavy blow"},
    {PRESS_CHAIN_ATTACK, 'M', "Chain attack"},
};
const int kActKeyCount = sizeof kActKeys / sizeof *kActKeys;

Press act_key_asks(Key key)
{
    for (int i = 0; i < kActKeyCount; i++)
        if (kActKeys[i].key == key)
            return kActKeys[i].press;
    return 0;
}

Key act_key_for(Press press)
{
    for (int i = 0; i < kActKeyCount; i++)
        if (kActKeys[i].press == press)
            return kActKeys[i].key;
    return KEY_NONE;
}
