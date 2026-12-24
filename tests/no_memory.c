// Put into the viewer by test_no_memory.py, before functions of its own (the linker's --wrap): once time passes there is no memory for a pose any more, and
// nothing of an effects file that was given back is left as it was.
#include "../src/effects.h"

#include <malloc.h>
#include <string.h>

bool __real_pose_create(const Character *character, Pose *pose);
bool __wrap_pose_create(const Character *character, Pose *pose);
void __real_effects_wait(Effects *effects, Playing *playing, int64_t microseconds);
void __wrap_effects_wait(Effects *effects, Playing *playing, int64_t microseconds);
void __real_effects_unload(EffectsFile *effects);
void __wrap_effects_unload(EffectsFile *effects);

static bool time_passes;

bool __wrap_pose_create(const Character *character, Pose *pose) { return !time_passes && __real_pose_create(character, pose); }

void __wrap_effects_wait(Effects *effects, Playing *playing, int64_t microseconds)
{
    time_passes = true;
    __real_effects_wait(effects, playing, microseconds);
}

void __wrap_effects_unload(EffectsFile *effects)
{
    if (effects->file)
        memset(effects->file, 0xdd, _msize(effects->file));
    __real_effects_unload(effects);
}
