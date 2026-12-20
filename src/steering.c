#include "steering.h"

static const Key kKeys[] = {'W', 'A', 'S', 'D', KEY_SHIFT, KEY_CONTROL};
enum { WAYS = 4 };  // the first of them

static uint32_t bit_of(Key key)
{
    for (uint32_t i = 0; i < sizeof kKeys / sizeof *kKeys; i++)
        if (kKeys[i] == key)
            return 1u << i;
    return 0;
}

bool steering_press(Steering *steering, Key key, float looks)
{
    uint32_t bit = bit_of(key);
    steering->down |= bit;
    if (bit && bit < 1u << WAYS) {
        steering->counts = true;
        steering->looks = looks;
    }
    return bit;
}

void steering_touch(Steering *steering, Key key, float looks)
{
    steering->touched = key;
    steering->counts = true;
    steering->looks = looks;
}

bool steering_release(Steering *steering, Key key)
{
    uint32_t bit = bit_of(key);
    steering->down &= ~bit;
    return bit;
}

bool steering_goes(const Steering *steering, Key key)
{
    return steering->counts && (steering->down & bit_of(key) || (key && steering->touched == key));
}

Asked steering_asks(const Steering *steering)
{
    int ahead = steering_goes(steering, 'W') - steering_goes(steering, 'S');
    int right = steering_goes(steering, 'D') - steering_goes(steering, 'A');
    bool sprints = steering->down & bit_of(KEY_SHIFT), walks = steering->down & bit_of(KEY_CONTROL);
    return (Asked){
        .goes = ahead || right,
        .way = steering->looks + atan2f((float)right, (float)ahead),
        .pace = sprints ? PACE_SPRINT : walks ? PACE_WALK : PACE_RUN,
    };
}
