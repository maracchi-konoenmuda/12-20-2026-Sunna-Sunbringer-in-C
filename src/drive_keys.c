#include "drive_keys.h"

static const Key kKeys[] = {'W', 'A', 'S', 'D', KEY_SHIFT, KEY_CONTROL};
enum { WAYS = 4 };  // the first of them

static uint32_t bit_of(Key key)
{
    for (uint32_t i = 0; i < sizeof kKeys / sizeof *kKeys; i++)
        if (kKeys[i] == key)
            return 1u << i;
    return 0;
}

bool drive_keys_press(DriveKeys *keys, Key key, float looks)
{
    uint32_t bit = bit_of(key);
    keys->down |= bit;
    if (bit && bit < 1u << WAYS) {
        keys->counts = true;
        keys->looks = looks;
    }
    return bit;
}

void drive_keys_touch(DriveKeys *keys, Key key, float looks)
{
    keys->touched = key;
    keys->counts = true;
    keys->looks = looks;
}

void drive_keys_evade(DriveKeys *keys, Key key) { keys->evades = key; }

void drive_keys_attack(DriveKeys *keys, Key key) { keys->attacks = key; }

void drive_keys_end_fight(DriveKeys *keys) { keys->evades = keys->attacks = KEY_NONE; }

bool drive_keys_release(DriveKeys *keys, Key key)
{
    uint32_t bit = bit_of(key);
    bool evaded = key && key == keys->evades, attacked = key && key == keys->attacks;
    keys->evades = evaded ? KEY_NONE : keys->evades;
    keys->attacks = attacked ? KEY_NONE : keys->attacks;
    keys->down &= ~bit;
    return bit || evaded || attacked;
}

bool drive_keys_hold(const DriveKeys *keys, Key key)
{
    return keys->counts && (keys->down & bit_of(key) || (key && keys->touched == key));
}

Asked drive_keys_ask(const DriveKeys *keys)
{
    int ahead = drive_keys_hold(keys, 'W') - drive_keys_hold(keys, 'S');
    int right = drive_keys_hold(keys, 'D') - drive_keys_hold(keys, 'A');
    bool sprints = keys->evades || keys->down & bit_of(KEY_SHIFT), walks = keys->down & bit_of(KEY_CONTROL);
    return (Asked){
        .goes = ahead || right,
        .way = keys->looks + atan2f((float)right, (float)ahead),
        .pace = sprints ? PACE_SPRINT : walks ? PACE_WALK : PACE_RUN,
        .holds = sprints,
        .holds_attack = keys->attacks,
    };
}
