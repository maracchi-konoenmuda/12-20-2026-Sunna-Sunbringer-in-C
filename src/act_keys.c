#include "act_keys.h"

#include "viewer.h"

const ActKey kActKeys[] = {
    {PRESS_ATTACK, 'F', "Attack", BUTTON_LEFT},
    {PRESS_EVADE, 'X', "Evade", BUTTON_RIGHT},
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
