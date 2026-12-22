#include "somebody.h"

#include <stdio.h>
#include <string.h>

static void outfit_free(Outfit *outfit)
{
    playing_free(&outfit->playing);
    for (int i = 0; i < MOST_AFTER_IMAGES; i++)
        pose_free(&outfit->before[i]);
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

static bool make_room_for_after_images(size_t largest, Somebody *them)
{
    if (!effects_can_be_seen(&them->effects) || !after_images_of(&them->effects.file, them->effects.figure.text))
        return true;
    if (!recording_create(largest, &them->left))
        return false;
    for (int i = 0; i < them->outfit_count; i++)
        for (int k = 0; outfit_can_be_worn(&them->outfits[i]) && k < MOST_AFTER_IMAGES; k++)
            if (!pose_create(&them->outfits[i].character, &them->outfits[i].before[k]))
                return false;
    return true;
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
    cat_create(them->game_data.file, &defaults->character, &them->cat);
    if (cat_can_come(&them->cat) && !pose_create(&them->cat.file.character, &them->cat_then)) {
        somebody_refuse(them, "there is no memory for it.");
        return false;
    }
    const Character *cat = cat_can_come(&them->cat) ? &them->cat.file.character : nullptr;
    size_t largest = recording_size(&defaults->character, cat);
    int files = game_data_outfits(&them->game_data, them->outfit_files, &them->left_out);
    for (int i = 0; i < files; i++) {
        Outfit *outfit = &them->outfits[them->outfit_count++];
        if (!outfit_create(them->outfit_files[i], &defaults->character, outfit)) {
            name_by_file(outfit, strlen(them->game_data.file) - strlen(".character"));
            continue;
        }
        playing_join(&defaults->playing, &outfit->playing);
        if (recording_size(&outfit->character, cat) > largest)
            largest = recording_size(&outfit->character, cat);
    }
    if (!replay_create(largest, &them->replay)) {
        somebody_refuse(them, "there is no memory for it.");
        return false;
    }
    backdrop_load(them->game_data.file, &them->backdrop, &them->no_backdrop);
    effects_create(them->game_data.file, &defaults->character, &them->effects);
    if (cat)
        effects_create_beside(&them->effects, cat, &them->cat_effects);
    if (!make_room_for_after_images(largest, them)) {
        somebody_refuse(them, "there is no memory for it.");
        return false;
    }
    return true;
}

void somebody_free(Somebody *them)
{
    seen_free(&them->effects_seen);
    effects_free(&them->cat_effects);
    effects_free(&them->effects);
    pose_free(&them->cat_then);
    cat_free(&them->cat);
    backdrop_free(&them->backdrop);
    recording_free(&them->left);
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
    return (playing_fights(them->seen) ? SEEN_IN_FIGHT : 0) | (playing_shows_cat(them->seen) && cat_can_come(&them->cat) && !them->cat.hidden ? SEEN_CAT : 0);
}

const Pose *somebody_cat(const Somebody *them)
{
    if (them->cat.hidden || !cat_seen(&them->cat_seen))
        return nullptr;
    return them->replay.looking ? &them->cat_then : &them->cat.pose;
}

static Acts cat_acts(const Cat *cat, const CatNow *now, const Pose *pose, int64_t time)
{
    Acts acts = {.time = time, .character = &cat->file.character, .came = now->came, .seen = cat_seen(now)};
    if (now->there) {
        acts.doing = now->doing;
        acts.spot = now->spot;
        acts.places = pose->places;
    }
    return acts;
}

static void tell_cat_effects(Somebody *them)
{
    cat_wait(&them->cat, &them->worn->playing);
    Acts acts = cat_acts(&them->cat, &them->cat.now, &them->cat.pose, them->worn->playing.time);
    effects_note(&them->cat_effects, &acts);
}

// Keeps how they are now if they leave an after-image just now, or did since they were asked last: at most a step ago, as they went into a clip that begins with one.
static void leave_after_image(Somebody *them)
{
    static const Cat kNoCat = {};
    const Playing *playing = &them->worn->playing;
    Doing doing = playing_doing(playing);
    AfterImage images[MOST_AFTER_IMAGES];
    if (!them->left.moments || !after_images_at(&them->effects.file, them->effects.figure.text, &doing, playing->time, images))
        return;
    if (playing->time - images[0].at > SWING_STEP || (them->left.count && recording_last(&them->left) >= images[0].at))
        return;
    playing_take(&them->worn->playing, &them->worn->pose);
    recording_add(&them->left, playing, &them->worn->pose, &kNoCat);
}

// So long may pass until that is to be asked again.
static int64_t after_image_due_in(const Somebody *them, int64_t most)
{
    const Playing *playing = &them->worn->playing;
    if (!them->left.moments)
        return most;
    Doing doing = playing_doing(playing);
    return after_images_due_in(&them->effects.file, them->effects.figure.text, &doing, playing->time, playing_stays_for(playing, most));
}

// The viewer was held up for long: after so many microseconds what they were at is over, and before the last so many nothing began that is still seen.
static const int64_t kSettled = 21 * 1000000;

void somebody_wait(Somebody *them, int64_t microseconds)
{
    Playing *playing = &them->worn->playing;
    int64_t passed = 0;
    tell_cat_effects(them);  // something else may have been asked of them
    leave_after_image(them);
    do {
        int64_t left = microseconds - passed, now = after_image_due_in(them, effects_due_in(&them->cat_effects, cat_due_in(&them->cat, playing, left)));
        if (passed > kSettled && left > 2 * kSettled)
            now = left - kSettled;
        effects_wait(&them->effects, playing, now);
        tell_cat_effects(them);
        leave_after_image(them);
        passed += now;
    } while (passed < microseconds);
}

const EffectsSeen *somebody_show_effects(Somebody *them, const Eye *eye, float larger)
{
    const Replay *replay = &them->replay;
    Acts acts = effects_acts(them->seen, &them->shown->pose);
    acts.time = replay->looking ? replay->at : acts.time;
    seen_forget(&them->effects_seen);
    effects_show(&them->effects, &acts, eye, larger, &them->effects_seen);
    acts = cat_acts(&them->cat, &them->cat_seen, replay->looking ? &them->cat_then : &them->cat.pose, acts.time);
    if (acts.places)
        acts.seen *= 1 - cat_left_out(&them->cat.file.character, replay->looking ? &them->cat_then : &them->cat.pose, false, eye->at);
    them->cat_effects.off = them->effects.off || them->cat.hidden;
    effects_show(&them->cat_effects, &acts, eye, larger, &them->effects_seen);
    seen_put_in_order(&them->effects_seen);
    return &them->effects_seen;
}

void somebody_show_after_images(Somebody *them)
{
    const Replay *replay = &them->replay;
    AfterImage images[MOST_AFTER_IMAGES];
    Doing doing = playing_doing(them->seen);
    size_t count = effects_can_be_seen(&them->effects) && !them->effects.off
        ? after_images_at(&them->effects.file, them->effects.figure.text, &doing, replay->looking ? replay->at : them->seen->time, images) : 0;
    them->after_image_count = 0;
    for (size_t i = 0; i < count; i++)
        if (recording_take_pose(&them->left, images[i].at, &them->shown->character, &them->shown->before[them->after_image_count]))
            them->after_images[them->after_image_count++] = images[i];
}

void somebody_show(Somebody *them)
{
    Replay *replay = &them->replay;
    if (replay->looking) {
        them->shown = outfit_of(them, recording_outfit(&replay->recording, replay->at));
        them->seen = recording_take(&replay->recording, replay->at, &them->shown->pose);
        them->cat_seen = recording_take_cat(&replay->recording, replay->at, &them->cat.file.character, &them->cat_then);
    } else {
        them->shown = them->worn;
        them->seen = &them->worn->playing;
        playing_take(&them->worn->playing, &them->worn->pose);
        cat_wait(&them->cat, &them->worn->playing);  // what is asked of them may have it go, though no time has passed
        them->cat_seen = them->cat.now;
    }
    outside_moved(&them->shown->outside);
}
