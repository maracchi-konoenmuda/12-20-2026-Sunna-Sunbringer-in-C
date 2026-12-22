#include "somebody.h"

#include <stdio.h>
#include <string.h>

static void outfit_free(Outfit *outfit)
{
    playing_free(&outfit->playing);
    pose_free(&outfit->pose);
    frames_free(&outfit->frames);
    outside_free(&outfit->outside);
    character_free(&outfit->character);
}

// Null for defaults makes the default outfit.
static bool outfit_create(const char *file, const Character *defaults, Outfit *outfit)
{
    outfit->file = file;
    if (!character_load(file, defaults, &outfit->character, &outfit->why_not))
        return false;
    const Character *own = &outfit->character;
    snprintf(outfit->name.text, NAME_SIZE, "%s", own->outfit);
    if (playing_create(own, &outfit->playing) && pose_create(own, &outfit->pose) && frames_create(own, &outfit->frames) &&
        outside_create(own, &outfit->outside))
        return true;
    outfit_free(outfit);
    return refuse(&outfit->why_not, "there is no memory for it.");
}

// What "NAME.Some-Dress.outfit" has is called "Some Dress".
static void name_by_file(Outfit *outfit, size_t stem)
{
    const char *name = outfit->file + stem + 1;
    int length = (int)(strrchr(name, '.') - name);
    snprintf(outfit->name.text, NAME_SIZE, "%.*s", length, name);
    for (char *letter = outfit->name.text; *letter; letter++)
        *letter = *letter == '-' ? ' ' : *letter;
}

bool somebody_create(const char *assets, const char *character, Somebody *them)
{
    *them = (Somebody){.worn = them->outfits, .shown = them->outfits, .outfit_count = 1, .seen = &them->outfits[0].playing, .game_data = game_data_find(assets, character)};
    if (!them->game_data.found)
        return false;
    Outfit *defaults = &them->outfits[0];
    if (!outfit_create(them->game_data.file, nullptr, defaults)) {
        Reason why = defaults->why_not;
        somebody_refuse(them, why.text);
        return false;
    }
    size_t largest = recording_size(&defaults->character);
    int files = game_data_outfits(&them->game_data, them->outfit_files, &them->left_out);
    for (int i = 0; i < files; i++) {
        Outfit *outfit = &them->outfits[them->outfit_count++];
        if (!outfit_create(them->outfit_files[i], &defaults->character, outfit)) {
            name_by_file(outfit, strlen(them->game_data.file) - strlen(".character"));
            continue;
        }
        playing_join(&defaults->playing, &outfit->playing);
        if (recording_size(&outfit->character) > largest)
            largest = recording_size(&outfit->character);
    }
    if (!replay_create(largest, &them->replay)) {
        somebody_refuse(them, "there is no memory for it.");
        return false;
    }
    backdrop_load(them->game_data.file, &them->backdrop, &them->no_backdrop);
    cat_create(them->game_data.file, &them->cat);
    return true;
}

void somebody_free(Somebody *them)
{
    cat_free(&them->cat);
    backdrop_free(&them->backdrop);
    replay_free(&them->replay);
    for (int i = them->outfit_count; i-- > 0;)  // the default one last, as the others have much of it
        outfit_free(&them->outfits[i]);
}

void somebody_refuse(Somebody *them, const char *why)
{
    Reason kept = {};
    refuse(&kept, "%s", why);
    somebody_free(them);
    game_data_refuse(&them->game_data, kept.text);
}

Outfit *somebody_next_outfit(Somebody *them)
{
    int now = (int)(them->worn - them->outfits), next = now;
    do
        next = (next + 1) % them->outfit_count;
    while (!outfit_can_be_worn(&them->outfits[next]));
    return &them->outfits[next];
}

Outfit *somebody_outfit_named(Somebody *them, const char *name)
{
    for (int i = 0; i < them->outfit_count; i++)
        if (!strcmp(them->outfits[i].name.text, name))
            return &them->outfits[i];
    return nullptr;
}

void somebody_wear(Somebody *them, Outfit *outfit)
{
    if (outfit != them->worn)
        playing_dress(&them->worn->playing, &outfit->playing);
    them->worn = outfit;
    somebody_show(them);
}

static Outfit *outfit_of(Somebody *them, const Character *character)
{
    Outfit *outfit = them->outfits;
    while (&outfit->character != character)
        outfit++;
    return outfit;
}

uint32_t somebody_seen_too(const Somebody *them)
{
    return (playing_fights(them->seen) ? SEEN_IN_FIGHT : 0) | (playing_shows_cat(them->seen) && cat_can_come(&them->cat) ? SEEN_CAT : 0);
}

void somebody_show(Somebody *them)
{
    Replay *replay = &them->replay;
    if (replay->looking) {
        them->shown = outfit_of(them, recording_outfit(&replay->recording, replay->at));
        them->seen = recording_take(&replay->recording, replay->at, &them->shown->pose);
    } else {
        them->shown = them->worn;
        them->seen = &them->worn->playing;
        playing_take(&them->worn->playing, &them->worn->pose);
    }
    outside_moved(&them->shown->outside);
}
