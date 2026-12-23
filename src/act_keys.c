#include "act_keys.h"

#include "viewer.h"

enum { NO_BUTTON = -1 };

const ActKey kActKeys[] = {
    {PRESS_ATTACK, 'F', "Attack", BUTTON_LEFT},
    {PRESS_EVADE, 'X', "Evade", BUTTON_RIGHT},
    {PRESS_SPECIAL, 'E', "Special", NO_BUTTON},
    {PRESS_EX_SPECIAL, 'Z', "EX special 1", NO_BUTTON},
    {PRESS_SECOND_EX_SPECIAL, 'K', "EX special 2", NO_BUTTON},
    {PRESS_COUNTER, '8', "Counter", NO_BUTTON},
    {PRESS_ULTIMATE, 'Q', "Ultimate", NO_BUTTON},
    {PRESS_CHAIN_ATTACK, 'M', "Chain attack", NO_BUTTON},
};
const int kActKeyCount = sizeof kActKeys / sizeof *kActKeys;

Press act_key_asks(Key key)
{
    for (int i = 0; i < kActKeyCount; i++)
        if (kActKeys[i].key == key)
            return kActKeys[i].press;
    return 0;
}

Press act_mouse_asks(int button)
{
    for (int i = 0; i < kActKeyCount; i++)
        if (kActKeys[i].mouse == button)
            return kActKeys[i].press;
    return 0;
}
