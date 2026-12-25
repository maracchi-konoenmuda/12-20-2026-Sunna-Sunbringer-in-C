#include "somebody.h"

#include "alike.h"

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
static void name_by_file(const char *file, Name *called)
{
    const char *end = strrchr(file, '.'), *name = end;
    while (name[-1] != '.')
        name--;
    snprintf(called->text, NAME_SIZE, "%.*s", (int)(end - name), name);
    for (char *letter = called->text; *letter; letter++)
        *letter = *letter == '-' ? ' ' : *letter;
}

// One more form, with all her outfits. False if she cannot be used; her default outfit then says why.
static bool form_create(const char *file, Somebody *them)
{
    Form *form = &them->forms[them->form_count++];
    Outfit *defaults = form->outfits = &them->outfits[them->outfit_count++];
    form->outfit_count = 1;
    defaults->form = form;
    if (!outfit_create(file, nullptr, defaults))
        return false;
    snprintf(form->name.text, NAME_SIZE, "%s", defaults->character.name);
    int files = game_data_outfits(file, form->outfit_files, &them->left_out);
    for (int i = 0; i < files; i++) {
        Outfit *outfit = &form->outfits[form->outfit_count++];
        them->outfit_count++;
        if (outfit_create(form->outfit_files[i], &defaults->character, outfit))
            playing_join(&defaults->playing, &outfit->playing);
        else
            name_by_file(form->outfit_files[i], &outfit->name);
        outfit->form = form;
    }
    return true;
}

static float height_of(const Form *form) { return form->outfits->frames.whole.height; }  // 0 for one who cannot be used

static void put_in_turn(Somebody *them)
{
    for (int i = 0; i < them->form_count; i++) {
        int at = i;
        for (; at > 1 && height_of(them->in_turn[at - 1]) < height_of(&them->forms[i]); at--)
            them->in_turn[at] = them->in_turn[at - 1];
        them->in_turn[at] = &them->forms[i];
    }
}

static bool make_room_for_after_images(size_t largest, Somebody *them)
{
    bool any = false;
    for (int i = 0; i < them->form_count; i++)
        any = any || (effects_can_be_seen(&them->forms[i].effects) && after_images_of(&them->forms[i].effects.file, them->forms[i].effects.figure.text));
    if (!any)
        return true;
    if (!recording_create(largest, &them->left))
        return false;
    for (int i = 0; i < them->outfit_count; i++)
        for (int k = 0; outfit_can_be_worn(&them->outfits[i]) && k < MOST_AFTER_IMAGES; k++)
            if (!pose_create(&them->outfits[i].character, &them->outfits[i].before[k]))
                return false;
    return true;
}

// Opens every way out to a form that is there and has the state.
static void open_ways_out(Somebody *them)
{
    for (int i = 0; i < them->form_count; i++) {
        const Character *character = &them->forms[i].outfits->character;
        for (uint32_t k = 0; outfit_can_be_worn(them->forms[i].outfits) && k < character->driving->ways_out; k++) {
            const Outfit *other = somebody_form_named(them, character->ways_out[k].form.text);
            if (other && other->form != &them->forms[i] && outfit_can_be_worn(other) && driving_has_state(&other->character, character->ways_out[k].state.text))
                playing_open(&them->forms[i].outfits->playing, k);
        }
    }
}

// Some ways out are only to her who was there before them. If nobody was, it is as if the first of the others had been.
static void know_who_was_before(Somebody *them)
{
    const Outfit *outfit = them->worn;
    const Form *before = them->before;
    for (int i = 0; !before && i < them->form_count; i++)
        if (&them->forms[i] != outfit->form && outfit_can_be_worn(them->forms[i].outfits))
            before = &them->forms[i];
    uint32_t which = 0;
    for (uint32_t k = 0; before && k < outfit->character.driving->ways_out; k++)
        which |= (uint32_t)!strcmp(outfit->character.ways_out[k].form.text, before->name.text) << k;
    playing_came_after(&them->worn->playing, which);
}

// They are another form from now on.
static void come_as(Somebody *them, Outfit *outfit)
{
    if (outfit->form != them->worn->form)
        them->before = them->worn->form;
    them->worn = outfit;
    know_who_was_before(them);
}

// A time in the song, in seconds and before that end; -1 if it is none.
static int64_t song_time(double seconds, int64_t end) { return seconds >= 0 && seconds * 1e6 < (double)end ? llround(seconds * 1e6) : -1; }

// "song DANCED_FROM LENGTH" or "part FROM NAME", in seconds: the song first, its parts one after the other. False if it is neither.
static bool read_of_song(const char *line, Song *song)
{
    static const int64_t kLongest = 3600 * (int64_t)1000000;
    double from, length;
    int name = 0;
    if (sscanf(line, "song %lf %lf", &from, &length) == 2) {
        song->length = song_time(length, kLongest);
        song->danced_from = song_time(from, song->length);
        return !song->part_count && song->danced_from >= 0;
    }
    if (sscanf(line, "part %lf %n", &from, &name) != 1 || !name || !line[name] || strlen(line + name) >= NAME_SIZE || song->part_count == MOST_SONG_PARTS)
        return false;
    struct SongPart *part = &song->parts[song->part_count];
    part->from = song_time(from, song->length);
    strcpy(part->name.text, line + name);
    return part->from >= 0 && (!song->part_count++ || part->from > part[-1].from);
}

static const Clip *dance_of(const Character *character);

// A line for each: "RIGHT FORWARDS NAME", the one in the middle first; and those of the song. Without that file, or if anything is wrong with it, nobody dances together.
static void read_dancers(Somebody *them)
{
    const char *character = them->game_data.file, *ending = strrchr(character, '.');
    char path[LONGEST_FILE + sizeof ".together"];
    snprintf(path, sizeof path, "%.*s.together", (int)(ending ? ending - character : (ptrdiff_t)strlen(character)), character);
    FILE *from = fopen(path, "rb");
    if (!from)
        return;
    char line[2 * NAME_SIZE];
    int count = 0;
    bool good = true;
    while (good && fgets(line, sizeof line, from)) {
        Vector at = {};
        int name = 0;
        line[strcspn(line, "\r\n")] = 0;
        if (!strncmp(line, "song ", 5) || !strncmp(line, "part ", 5)) {
            good = read_of_song(line, &them->song);
            continue;
        }
        good = count < 1 + MOST_BESIDE && sscanf(line, "%f %f %n", &at.x, &at.z, &name) == 2 && name && line[name] && strlen(line + name) < NAME_SIZE && fabsf(at.x) < 100 && fabsf(at.z) < 100;
        if (good) {
            them->dancers[count].at = at;
            strcpy(them->dancers[count++].form.text, line + name);
        }
    }
    fclose(from);
    them->dancer_count = good ? count : 0;
    const Outfit *middle = somebody_in_the_middle(them);
    if (middle && !them->song.length)
        them->song.length = clip_length(dance_of(&middle->character));
}

bool somebody_create(const char *assets, const char *character, Somebody *them)
{
    memset(them, 0, sizeof *them);  // it is too large to be made elsewhere first
    them->worn = them->shown = them->outfits;
    them->seen = &them->outfits[0].playing;
    them->game_data = game_data_find(assets, character);
    if (!them->game_data.found)
        return false;
    if (!form_create(them->game_data.file, them)) {
        Reason why = them->outfits[0].why_not;
        somebody_refuse(them, why.text);
        return false;
    }
    int files = game_data_forms(them->game_data.file, them->form_files, &them->left_out);
    for (int i = 0; i < files; i++)
        if (!form_create(them->form_files[i], them))
            name_by_file(them->form_files[i], &them->forms[them->form_count - 1].name);
    put_in_turn(them);
    open_ways_out(them);
    read_dancers(them);
    cat_create(them->game_data.file, &them->outfits[0].character, &them->cat);
    if (cat_can_come(&them->cat) && !pose_create(&them->cat.file.character, &them->cat_then)) {
        somebody_refuse(them, "there is no memory for it.");
        return false;
    }
    const Character *cat = cat_can_come(&them->cat) ? &them->cat.file.character : nullptr;
    size_t largest = 0;
    for (int i = 0; i < them->outfit_count; i++) {
        const Outfit *outfit = &them->outfits[i];
        if (outfit_can_be_worn(outfit) && recording_size(&outfit->character, cat) > largest)
            largest = recording_size(&outfit->character, cat);
    }
    if (!replay_create(largest, &them->replay)) {
        somebody_refuse(them, "there is no memory for it.");
        return false;
    }
    backdrop_load(them->game_data.file, &them->backdrop, &them->no_backdrop);
    Effects *own = &them->forms[0].effects;
    effects_create(them->game_data.file, &them->outfits[0].character, own);
    for (int i = 1; i < them->form_count; i++)
        if (outfit_can_be_worn(them->forms[i].outfits))
            effects_create_beside(own, &them->forms[i].outfits->character, &them->forms[i].effects);
    if (cat)
        effects_create_beside(own, cat, &them->cat_effects);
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
    for (int i = them->form_count; i-- > 0;)  // their own after those who have the file from it
        effects_free(&them->forms[i].effects);
    pose_free(&them->cat_then);
    cat_free(&them->cat);
    backdrop_free(&them->backdrop);
    recording_free(&them->left);
    replay_free(&them->replay);
    for (int i = them->outfit_count; i-- > 0;)  // a default one after the others, as they have much of it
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
    const Form *form = them->worn->form;
    int next = (int)(them->worn - form->outfits);
    do
        next = (next + 1) % form->outfit_count;
    while (!outfit_can_be_worn(&form->outfits[next]));
    return &form->outfits[next];
}

static Outfit *outfit_named(const Form *form, const char *name)
{
    for (int i = 0; i < form->outfit_count; i++)
        if (!strcmp(form->outfits[i].name.text, name))
            return &form->outfits[i];
    return nullptr;
}

Outfit *somebody_outfit_named(Somebody *them, const char *name) { return outfit_named(them->worn->form, name); }

static Outfit *dressed_alike(const Somebody *them, const Form *form)
{
    Outfit *alike = outfit_named(form, them->worn->name.text);
    return alike && outfit_can_be_worn(alike) ? alike : form->outfits;
}

Outfit *somebody_next_form(Somebody *them, bool back)
{
    int next = 0;
    while (them->in_turn[next] != them->worn->form)
        next++;
    do
        next = (next + (back ? them->form_count - 1 : 1)) % them->form_count;
    while (!outfit_can_be_worn(them->in_turn[next]->outfits));
    return them->in_turn[next] == them->worn->form ? them->worn : dressed_alike(them, them->in_turn[next]);
}

Outfit *somebody_form_named(Somebody *them, const char *name)
{
    for (int i = 0; i < them->form_count; i++)
        if (!strcmp(them->forms[i].name.text, name))
            return dressed_alike(them, &them->forms[i]);
    return nullptr;
}

static void be_alone(Somebody *them)
{
    them->with_count = 0;
    them->together = 0;
    them->performs = false;
    them->leaves = false;
}

void somebody_wear(Somebody *them, Outfit *outfit)
{
    if (outfit->form != them->worn->form) {
        playing_become(&them->worn->playing, &outfit->playing);
        be_alone(them);
    } else if (outfit != them->worn)
        playing_dress(&them->worn->playing, &outfit->playing);
    come_as(them, outfit);
    for (int i = 0; i < them->with_count && !them->leaves; i++) {
        Outfit *alike = dressed_alike(them, them->with[i]->form);
        if (alike != them->with[i])
            playing_dress(&them->with[i]->playing, &alike->playing);
        them->with[i] = alike;
    }
    somebody_show(them);
}

void somebody_change(Somebody *them, Outfit *outfit)
{
    Outfit *was = them->worn;
    if (them->leaves || outfit->form == was->form || !playing_change(&was->playing, &outfit->playing)) {
        somebody_wear(them, outfit);
        return;
    }
    be_alone(them);
    them->with[them->with_count++] = was;
    them->leaves = true;
    come_as(them, outfit);
    somebody_show(them);
}

void somebody_stand(Somebody *them)
{
    them->worn->playing.to_song = false;
    playing_stand(&them->worn->playing);
}

void somebody_pick(Somebody *them, const Clip *clip)
{
    Playing *playing = &them->worn->playing;
    if (them->performs && clip && clip == dance_of(playing->character)) {  // the others begin anew with her
        somebody_perform(them, them->song.danced_from);
        return;
    }
    if (clip && clip->head->use != CLIP_EXPRESSION && clip_can_be_played(clip))
        playing->to_song = false;
    playing_pick(playing, clip);
    for (int i = 0; clip && clip->head->use == CLIP_EXPRESSION && clip_can_be_played(clip) && i < them->with_count; i++)
        playing_wear(&them->with[i]->playing, alike_clip(playing->character, &them->with[i]->character, playing->expression.clip));
}

void somebody_look(Somebody *them, bool on, Vector at)
{
    playing_look(&them->worn->playing, on, at);
    for (int i = 0; i < them->with_count; i++)
        playing_look(&them->with[i]->playing, on, at);
}

static void take_now(Somebody *them)
{
    playing_take(&them->worn->playing, &them->worn->pose);
    for (int i = 0; i < them->with_count; i++)
        playing_take(&them->with[i]->playing, &them->with[i]->pose);
}

void somebody_record(Somebody *them)
{
    if (them->replay.looking)  // then their poses are those of another moment
        take_now(them);
    replay_record(&them->replay, &them->worn->playing, &them->worn->pose, &them->cat);
    for (int i = 0; i < them->with_count; i++)
        recording_add_beside(&them->replay.recording, &them->with[i]->playing, &them->with[i]->pose);
}

static Outfit *outfit_of(Somebody *them, const Character *character)
{
    Outfit *outfit = them->outfits;
    while (&outfit->character != character)
        outfit++;
    return outfit;
}

const Playing *somebody_beside(const Somebody *them, const Outfit *outfit)
{
    for (int i = 0; i < them->beside_count; i++)
        if (them->beside[i] == outfit)
            return them->seen_beside[i];
    return nullptr;
}

static bool stands(const Playing *playing) { return playing->clip && playing->clip->head->use == CLIP_STAND; }

bool somebody_changes(const Somebody *them) { return them->beside_count && !them->seen_beside[0]->goes_along && !stands(them->seen_beside[0]); }

// ---- The dance of three ----

static const int64_t kIntoTheDance = 350000;  // microseconds in which they go over from standing into its beginning: as long as the longest passage

static const Clip *stand_of(const Character *character) { return clip_find(character, CLIP_STAND, 0); }

static const Clip *dance_of(const Character *character)
{
    static const char kEnds[] = "_Together_ReDreamingAngel";
    for (uint32_t i = 0; i < character->clip_count; i++) {
        const char *name = character->clips[i].head->name.text;
        size_t length = strlen(name);
        if (length >= sizeof kEnds && !strcmp(name + length - (sizeof kEnds - 1), kEnds) && clip_can_be_played(&character->clips[i]))
            return &character->clips[i];
    }
    return nullptr;
}

Outfit *somebody_in_the_middle(Somebody *them)
{
    for (int i = 0; i < them->dancer_count; i++) {
        const Outfit *one = somebody_form_named(them, them->dancers[i].form.text);
        if (!one || !outfit_can_be_worn(one) || !dance_of(&one->character) || !stand_of(&one->character))
            return nullptr;
    }
    return them->dancer_count ? somebody_form_named(them, them->dancers[0].form.text) : nullptr;
}

static int64_t dance_ends(const Somebody *them, const Clip *clip) { return them->song.danced_from + clip_length(clip); }

void somebody_perform(Somebody *them, int64_t from)
{
    Playing *playing = &them->worn->playing;
    const Clip *clip = dance_of(playing->character);
    if (!clip || !them->dancer_count || strcmp(them->worn->form->name.text, them->dancers[0].form.text))
        return;
    bool dances = from >= them->song.danced_from && from < dance_ends(them, clip);
    be_alone(them);
    playing_dance_in_the_middle(playing, dances ? clip : stand_of(playing->character), dances ? from - them->song.danced_from : 0);
    playing->to_song = true;
    playing->song_began = playing->time - from;
    for (int i = 1; i < them->dancer_count; i++) {
        Outfit *other = somebody_form_named(them, them->dancers[i].form.text);
        playing_dance_beside(playing, &other->playing, dances ? dance_of(&other->character) : stand_of(&other->character), them->dancers[i].at);
        them->with[them->with_count++] = other;
    }
    them->performs = true;
}

bool somebody_dances_together(const Somebody *them)
{
    const Playing *seen = them->seen;
    return seen->to_song && !seen->is_driven && them->beside_count == them->dancer_count - 1 && (stands(seen) || (seen->clip && seen->clip == dance_of(seen->character)));
}

int64_t somebody_song_at(const Somebody *them)
{
    return somebody_dances_together(them) ? (them->replay.looking ? them->replay.at : them->seen->time) - them->seen->song_began : -1;
}

int somebody_song_part(const Somebody *them, int64_t at)
{
    int part = 0;
    while (part + 1 < them->song.part_count && them->song.parts[part + 1].from <= at)
        part++;
    return part;
}

// So long may pass until the song has them do something else.
static int64_t song_due_in(const Somebody *them, int64_t most)
{
    const Playing *playing = &them->worn->playing;
    const Clip *clip = dance_of(playing->character);
    if (!playing->to_song || !clip)
        return most;
    int64_t dues[] = {them->song.danced_from - kIntoTheDance, dance_ends(them, clip), them->song.length}, at = playing->time - playing->song_began;
    for (size_t i = 0; i < sizeof dues / sizeof *dues; i++)
        if (dues[i] > at && dues[i] - at < most)
            most = dues[i] - at;
    return most;
}

// They dance where the song has it, all three from the same moment on; and it comes to its end.
static void go_by_song(Somebody *them)
{
    Playing *playing = &them->worn->playing;
    const Clip *clip = dance_of(playing->character);
    if (!playing->to_song)
        return;
    int64_t at = playing->time - playing->song_began, until = them->song.danced_from - at;
    if (at >= them->song.length) {
        playing->to_song = false;
    } else if (stands(playing) && until > 0 && until <= kIntoTheDance) {
        playing_dance_on(playing, clip, (float)until / 1e6f);
        for (int i = 0; i < them->with_count; i++)
            playing_dance_on(&them->with[i]->playing, dance_of(&them->with[i]->character), (float)until / 1e6f);
    }
}

// Whether each of them has the dance in the outfit they wear now, which may be another than the one they began in.
static bool all_can_dance(const Somebody *them)
{
    bool can = dance_of(them->worn->playing.character);
    for (int i = 0; can && i < them->with_count; i++)
        can = dance_of(&them->with[i]->character);
    return can;
}

// Whether they still are at it: they dance, or have come to stand after it. The other two come to stand with the one in the middle; if anything else is asked of her they are gone.
// If one of them cannot dance in the outfit they wear now it is over, and she stands.
static bool still_performs(Somebody *them)
{
    const Playing *playing = &them->worn->playing;
    if (!them->performs || playing->is_driven)
        return false;
    if (playing->to_song && !all_can_dance(them)) {
        somebody_stand(them);
        return false;
    }
    if (!stands(playing) && playing->clip != dance_of(playing->character))
        return false;
    for (int i = 0; stands(playing) && i < them->with_count; i++)
        if (!stands(&them->with[i]->playing))
            playing_stand(&them->with[i]->playing);
    return true;
}

uint32_t somebody_seen_too(const Somebody *them, const Playing *playing)
{
    return (playing_fights(playing) ? SEEN_IN_FIGHT : 0) | (playing_shows_cat(playing) && cat_can_come(&them->cat) && !them->cat.hidden ? SEEN_CAT : 0);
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

static Effects *effects_of(Somebody *them, const Outfit *outfit) { return &them->forms[outfit->form - them->forms].effects; }

// Who is not there does nothing: what she has begun stays behind, and ends by itself.
static Acts gone_acts(const Form *form, int64_t time) { return (Acts){.time = time, .character = &form->outfits->character}; }

static bool goes_along(const Somebody *them, const Form *form)
{
    for (int i = 0; i < them->with_count; i++)
        if (them->with[i]->form == form)
            return !them->leaves;
    return false;
}

static void tell_others_effects(Somebody *them)
{
    for (int i = 0; i < them->form_count; i++) {
        Form *form = &them->forms[i];
        Acts gone = gone_acts(form, them->worn->playing.time);
        if (form != them->worn->form && !goes_along(them, form) && outfit_can_be_worn(form->outfits))
            effects_note(&form->effects, &gone);
    }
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
    const Effects *effects = effects_of(them, them->worn);
    if (!them->left.moments || !effects->file.file || !after_images_at(&effects->file, effects->figure.text, &doing, playing->time, images))
        return;
    if (playing->time - images[0].at > SWING_STEP || (them->left.count && recording_last(&them->left) >= images[0].at))
        return;
    playing_take(&them->worn->playing, &them->worn->pose);
    recording_add(&them->left, playing, &them->worn->pose, &kNoCat);
}

// So long may pass until that is to be asked again.
static int64_t after_image_due_in(Somebody *them, int64_t most)
{
    const Playing *playing = &them->worn->playing;
    const Effects *effects = effects_of(them, them->worn);
    if (!them->left.moments || !effects->file.file)
        return most;
    Doing doing = playing_doing(playing);
    return after_images_due_in(&effects->file, effects->figure.text, &doing, playing->time, playing_stays_for(playing, most));
}

// The viewer was held up for long: after so many microseconds what they were at is over, and before the last so many nothing began that is still seen.
static const int64_t kSettled = 21 * 1000000;

static const Clip *clip_named(const Character *character, const char *name)
{
    for (uint32_t i = 0; i < character->clip_count; i++)
        if (!strcmp(character->clips[i].head->name.text, name) && clip_can_be_played(&character->clips[i]))
            return &character->clips[i];
    return nullptr;
}

// Sees to it that those are there who fight beside them in the state they are in, and nobody else. If they have just turned into another form, that says who they were; whoever was
// there goes over into her next clip within so many seconds, as they do.
static void go_together(Somebody *them, Outfit *was, float blend)
{
    Playing *playing = &them->worn->playing;
    const Character *character = playing->character;
    uint32_t together = playing->is_driven ? playing->entered.count : 0;
    if (still_performs(them)) {
        go_by_song(them);
        return;
    }
    them->performs = playing->to_song = false;
    if (them->leaves && !character->driving->partners)
        return;
    bool goes_on = together && together == them->together && !was;
    Outfit *before[MOST_BESIDE + 1] = {}, *with[MOST_BESIDE];
    int before_count = 0, count = 0;
    for (; before_count < them->with_count; before_count++)
        before[before_count] = them->with[before_count];
    before[before_count++] = was;
    for (uint32_t i = 0; together && i < character->driving->partners && count < MOST_BESIDE; i++) {
        const Partner *partner = &character->partners[i];
        if (partner->driven != playing->entered.number || playing->driven.round > 1 || playing->driven.seconds >= partner->until || playing->driven.seconds < partner->from)
            continue;
        Outfit *other = somebody_form_named(them, partner->form.text);
        const Clip *clip = other && other->form != them->worn->form && outfit_can_be_worn(other) ? clip_named(&other->character, partner->clip.text) : nullptr;
        bool was_there = false, twice = false;
        for (int k = 0; k < before_count; k++)
            was_there = was_there || before[k] == other;
        for (int k = 0; k < count; k++)
            twice = twice || with[k] == other;
        if (!clip || twice)
            continue;
        if (!goes_on || !was_there || !playing_goes_along_by(&other->playing, clip))
            playing_go_along(playing, &other->playing, clip, partner, was_there, goes_on ? 0 : blend);  // in the midst of a state she goes into another clip while nothing of her is seen
        with[count++] = other;
    }
    if (them->leaves && !count)
        return;
    them->leaves = false;
    them->together = together;
    them->with_count = count;
    for (int i = 0; i < count; i++) {
        them->with[i] = with[i];
        effects_wait(effects_of(them, with[i]), &with[i]->playing, 0);  // what the clip begins with
    }
}

// The state they are in leads into another form.
static void turn_into(Somebody *them, const WayOut *out)
{
    Outfit *was = them->worn, *other = somebody_form_named(them, out->form.text);
    float blend = playing_blends(&was->playing);
    playing_turn_into(&was->playing, &other->playing);
    if (them->leaves)
        be_alone(them);
    come_as(them, other);
    go_together(them, was, blend);
}

// So much time has passed for them already; now it does for those who fight beside them.
static void wait_together(Somebody *them, int64_t microseconds)
{
    const Playing *playing = &them->worn->playing;
    for (int i = 0; i < them->with_count && !them->leaves; i++) {
        if (playing->is_driven && playing->entered.count == them->together)
            playing_stay_beside(playing, &them->with[i]->playing);
        effects_wait(effects_of(them, them->with[i]), &them->with[i]->playing, microseconds);
    }
}

void somebody_wait(Somebody *them, int64_t microseconds)
{
    Playing *playing = &them->worn->playing;
    int64_t passed = 0;
    tell_cat_effects(them);  // something else may have been asked of them
    go_together(them, nullptr, playing_blends(playing));
    leave_after_image(them);
    do {
        int64_t left = microseconds - passed, now = after_image_due_in(them, effects_due_in(&them->cat_effects, cat_due_in(&them->cat, playing, left)));
        if (passed > kSettled && left > 2 * kSettled)
            now = left - kSettled;
        if (playing_has_ways_out(playing) || playing->character->driving->partners)
            now = playing_stays_for(playing, now);  // up to the moment at which one is to be gone
        now = song_due_in(them, now);
        effects_wait(effects_of(them, them->worn), playing, now);
        wait_together(them, now);
        const WayOut *out = playing_turns_into(playing);
        if (out) {
            turn_into(them, out);
            playing = &them->worn->playing;
        } else {
            go_together(them, nullptr, playing_blends(playing));
        }
        tell_others_effects(them);
        tell_cat_effects(them);
        leave_after_image(them);
        passed += now;
    } while (passed < microseconds);
    if (!them->leaves)
        return;
    playing_wait(&them->with[0]->playing, microseconds);
    if (playing_has_left(&them->with[0]->playing))
        be_alone(them);
}

const EffectsSeen *somebody_show_effects(Somebody *them, const Eye *eye, float larger)
{
    const Replay *replay = &them->replay;
    Acts acts = effects_acts(them->seen, &them->shown->pose);
    acts.time = replay->looking ? replay->at : acts.time;
    seen_forget(&them->effects_seen);
    for (int i = 0; i < them->form_count; i++) {
        Form *form = &them->forms[i];
        Acts does = gone_acts(form, acts.time);
        for (int k = 0; k < them->beside_count; k++)
            if (them->beside[k]->form == form && them->seen_beside[k]->goes_along) {
                does = effects_acts(them->seen_beside[k], &them->beside[k]->pose);
                does.time = acts.time;
            }
        form->effects.off = them->effects_off;
        if (outfit_can_be_worn(form->outfits))
            effects_show(&form->effects, form == them->shown->form ? &acts : &does, eye, larger, &them->effects_seen);
    }
    acts = cat_acts(&them->cat, &them->cat_seen, replay->looking ? &them->cat_then : &them->cat.pose, acts.time);
    if (acts.places)
        acts.seen *= 1 - cat_left_out(&them->cat.file.character, replay->looking ? &them->cat_then : &them->cat.pose, false, eye->at);
    them->cat_effects.off = them->effects_off || them->cat.hidden;
    effects_show(&them->cat_effects, &acts, eye, larger, &them->effects_seen);
    seen_put_in_order(&them->effects_seen);
    return &them->effects_seen;
}

void somebody_show_after_images(Somebody *them)
{
    const Replay *replay = &them->replay;
    AfterImage images[MOST_AFTER_IMAGES];
    Doing doing = playing_doing(them->seen);
    const Effects *effects = effects_of(them, them->shown);
    size_t count = effects_can_be_seen(effects) && !them->effects_off
        ? after_images_at(&effects->file, effects->figure.text, &doing, replay->looking ? replay->at : them->seen->time, images) : 0;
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
        them->beside_count = 0;
        const Character *beside;
        for (int i = 0; i < MOST_BESIDE && (beside = recording_outfit_beside(&replay->recording, replay->at, i)); i++) {
            them->beside[i] = outfit_of(them, beside);
            them->seen_beside[i] = recording_take_beside(&replay->recording, replay->at, i, &them->beside[i]->pose);
            them->beside_count++;
        }
        them->cat_seen = recording_take_cat(&replay->recording, replay->at, &them->cat.file.character, &them->cat_then);
    } else {
        them->shown = them->worn;
        them->seen = &them->worn->playing;
        them->beside_count = them->with_count;
        for (int i = 0; i < them->with_count; i++) {
            them->beside[i] = them->with[i];
            them->seen_beside[i] = &them->with[i]->playing;
        }
        take_now(them);
        cat_wait(&them->cat, &them->worn->playing);  // what is asked of them may have it go, though no time has passed
        them->cat_seen = them->cat.now;
    }
    outside_moved(&them->shown->outside);
    for (int i = 0; i < them->beside_count; i++)
        outside_moved(&them->beside[i]->outside);
}
