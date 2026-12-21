#include "somebody.h"

bool somebody_create(const char *assets, const char *character, Somebody *them)
{
    *them = (Somebody){.seen = &them->playing, .game_data = game_data_find(assets, character)};
    if (!them->game_data.found)
        return false;
    Reason why = {};
    if (!character_load(them->game_data.file, &them->character, &why)) {
        somebody_refuse(them, why.text);
        return false;
    }
    const Character *own = &them->character;
    if (!playing_create(own, &them->playing) || !replay_create(own, &them->replay) || !pose_create(own, &them->pose) ||
        !frames_create(own, &them->frames) || !outside_create(own, &them->outside)) {
        somebody_refuse(them, "there is no memory for it.");
        return false;
    }
    backdrop_load(them->game_data.file, &them->backdrop, &them->no_backdrop);
    return true;
}

void somebody_free(Somebody *them)
{
    backdrop_free(&them->backdrop);
    replay_free(&them->replay);
    playing_free(&them->playing);
    pose_free(&them->pose);
    frames_free(&them->frames);
    outside_free(&them->outside);
    character_free(&them->character);
}

void somebody_refuse(Somebody *them, const char *why)
{
    somebody_free(them);
    game_data_refuse(&them->game_data, why);
}
