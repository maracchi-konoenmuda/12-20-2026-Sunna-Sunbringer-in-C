#include "effects.h"

#include <stdlib.h>
#include <string.h>

enum { SPOTS_KEPT = 9000 };  // steps: more than what is recorded of them (recording.h), and before it the longest effect
enum { OVER_BY_THEN = 21 * 1000000 };  // microseconds: longer than any effect lasts (effects_file.c)
static_assert((int64_t)SPOTS_KEPT * EFFECT_STEP > 120 * 1000000 + OVER_BY_THEN);
static const uint32_t kNoClip = UINT32_MAX;
static const int64_t kRoundedOff = 1000;  // microseconds that are none, when it comes to when they went into a clip

static int64_t in_microseconds(float seconds) { return llround((double)seconds * 1e6); }

// ---- What has begun ----

static Spot *spot_at_step(const Past *past, int64_t step) { return &past->spots[step % SPOTS_KEPT]; }
static Begun *begun_by_number(const Past *past, uint32_t number) { return &past->begun[number % MOST_BEGUN]; }
static uint32_t first_begun(const Past *past) { return past->count > MOST_BEGUN ? past->count - MOST_BEGUN : 0; }

// Which of the file's names that clip has.
static uint32_t name_of(const EffectsFile *file, const Clip *clip)
{
    for (uint32_t i = 0; clip && i < file->head->clips; i++)
        if (!strcmp(file->clips[i].text, clip->head->name.text))
            return i;
    return kNoClip;
}

// Where they stood then. It goes by the last two steps before, so that it does not matter when there was a picture.
static Spot stood_at(const Past *past, int64_t time)
{
    int64_t step = time / EFFECT_STEP;
    Spot last = *spot_at_step(past, step);
    if (step) {
        const Spot *before = spot_at_step(past, step - 1);
        float further = (float)(time - step * EFFECT_STEP) / EFFECT_STEP;
        last.x += (last.x - before->x) * further;
        last.z += (last.z - before->z) * further;
    }
    return last;
}

static Matrix standing(Spot spot)
{
    float c = cosf(spot.turned), s = sinf(spot.turned);
    return (Matrix){{{c, 0, s, spot.x}, {0, 1, 0, 0}, {-s, 0, c, spot.z}}};
}

static Matrix hanging(const Effect *effect, const Matrix *bone, Spot spot)
{
    Matrix here = effect->as_bone ? *bone : standing(spot);
    for (int i = 0; i < 3; i++)
        here.row[i][3] = bone->row[i][3];
    return here;
}

static const Effect *effect_of(const Effects *effects, uint32_t beginning) { return &effects->file.effects[effects->file.beginnings[beginning].effect]; }

static Matrix *hung_at_step(const Effects *effects, int64_t step) { return &effects->past.hung[step % SPOTS_KEPT * effects->bone_count]; }

// Where they are now, as far as that beginning goes by it.
static Matrix is_at(const Effects *effects, uint32_t beginning, const Acts *acts)
{
    uint32_t bone = effects->hangs[beginning];
    return bone == NO_BONE ? standing(acts->spot) : hanging(effect_of(effects, beginning), &acts->places[effects->bones[bone]], acts->spot);
}

static void begin(Effects *effects, uint32_t which, int64_t at, const Acts *acts)
{
    Past *past = &effects->past;
    const Effect *effect = effect_of(effects, which);
    Begun *begun = begun_by_number(past, past->count);
    *begun = (Begun){.beginning = which, .number = past->count++, .at = at, .let_go = at + in_microseconds(effect->seconds), .left = INT64_MAX,
        .from = acts->places ? is_at(effects, which, acts) : standing(stood_at(past, at))};
}

// When that one begins in the clip, from that time on; INT64_MAX if it does not. What they do goes on from since, where it is so many frames in.
static int64_t begins_from(const Beginning *beginning, const Clip *clip, int64_t since, float from_frame, int64_t from)
{
    int64_t at = since + in_microseconds(beginning->seconds - from_frame / clip->head->rate), round = in_microseconds(clip->head->length);
    if (at < since && since - at < kRoundedOff)
        at = since;
    if (at < from && clip->head->goes_round && round > 0)
        at += (from - at + round - 1) / round * round;
    return at < from ? INT64_MAX : at;
}

static bool is_theirs(const Effects *effects, const Beginning *beginning, uint32_t clip)
{
    return beginning->clip == clip && !strcmp(beginning->figure.text, effects->figure.text);
}

// Begins all that the clip has from one time on until another.
static void begin_between(Effects *effects, const Clip *clip, int64_t since, float from_frame, int64_t from, int64_t until, const Acts *acts)
{
    const EffectsFile *file = &effects->file;
    uint32_t name = name_of(file, clip);
    for (uint32_t i = 0; name != kNoClip && i < file->head->beginnings; i++) {
        if (!is_theirs(effects, &file->beginnings[i], name))
            continue;
        for (int64_t at = begins_from(&file->beginnings[i], clip, since, from_frame, from); at < until; at = begins_from(&file->beginnings[i], clip, since, from_frame, at + 1))
            begin(effects, i, at, acts);
    }
}

// They have gone into that clip: what may not live on in it is let go.
static void let_go(Effects *effects, const Clip *clip, int64_t at)
{
    const EffectsFile *file = &effects->file;
    uint32_t name = name_of(file, clip);
    for (uint32_t i = first_begun(&effects->past); i < effects->past.count; i++) {
        Begun *begun = begun_by_number(&effects->past, i);
        const Beginning *beginning = &file->beginnings[begun->beginning];
        bool stays = !beginning->stays || begun->let_go <= at;
        for (uint32_t k = 0; !stays && k < beginning->stays; k++)
            stays = file->stays[beginning->first_stay + k] == name;
        if (!stays)
            begun->let_go = at > begun->at ? at : begun->at;
    }
}

static bool hangs(const Effects *effects, uint32_t beginning) { return effects->hangs[beginning] != NO_BONE && effect_of(effects, beginning)->with_place; }

// They are gone from there: what has begun stays behind, and what hung on them is let go.
static void leave_behind(Effects *effects, int64_t at)
{
    for (uint32_t i = first_begun(&effects->past); i < effects->past.count; i++) {
        Begun *begun = begun_by_number(&effects->past, i);
        if (begun->left <= at)
            continue;
        begun->left = at;
        if (hangs(effects, begun->beginning) && begun->let_go > at)
            begun->let_go = at > begun->at ? at : begun->at;
    }
}

// Keeps where they are at each step. While they are not there that is where they were last, and so it is at steps nobody told of.
static void keep_places(Effects *effects, const Acts *acts)
{
    Past *past = &effects->past;
    int64_t step = acts->time / EFFECT_STEP, last = past->noted < 0 ? 0 : past->noted / EFFECT_STEP;
    size_t size = effects->bone_count * sizeof *past->hung;
    for (int64_t i = last + 1 > step - SPOTS_KEPT ? last + 1 : step - SPOTS_KEPT + 1; i <= step; i++) {
        *spot_at_step(past, i) = *spot_at_step(past, last);
        if (size && i % SPOTS_KEPT != last % SPOTS_KEPT)
            memcpy(hung_at_step(effects, i), hung_at_step(effects, last), size);
    }
    if (acts->time % EFFECT_STEP || !acts->doing.clip)
        return;
    *spot_at_step(past, step) = acts->spot;
    for (uint32_t i = 0; i < effects->bone_count; i++)
        hung_at_step(effects, step)[i] = acts->places[effects->bones[i]];
}

void effects_note(Effects *effects, const Acts *acts)
{
    if (!effects_can_be_seen(effects))
        return;
    Past *past = &effects->past;
    Doing doing = acts->doing;
    int64_t now = acts->time, before = past->noted;
    keep_places(effects, acts);
    if (doing.clip && acts->came != past->came) {
        leave_behind(effects, doing.since);
        past->came = acts->came;
    } else if (!doing.clip && past->clip) {  // at some time since they were asked last: at a step, whatever else that goes by
        leave_behind(effects, (now + EFFECT_STEP - 1) / EFFECT_STEP * EFFECT_STEP);
    }
    bool goes_on = before >= 0 && llabs(doing.since - past->since) < kRoundedOff && (doing.clip == past->clip || acts->character != past->character);
    if (goes_on) {
        begin_between(effects, doing.clip, past->since, past->from, before + 1, now + 1, acts);
    } else {
        // A clip that was picked begins once they have got to it; but they have left. And what a key asks for counts from the step before it was
        // pressed (playing.h), so from a time up to which the clip before has been noted already.
        int64_t left = doing.clip && doing.since < now ? doing.since : now;
        left = left > 0 ? left : 0;
        if (past->clip)
            begin_between(effects, past->clip, past->since, past->from, before + 1, left, acts);
        let_go(effects, doing.clip, left);
        begin_between(effects, doing.clip, doing.since, doing.from, left, now + 1, acts);
        past->since = doing.since;
        past->from = doing.from;
    }
    past->character = acts->character;
    past->clip = doing.clip;
    past->noted = now;
}

int64_t effects_due_in(const Effects *effects, int64_t most)
{
    const Past *past = &effects->past;
    const EffectsFile *file = &effects->file;
    if (!effects_can_be_seen(effects) || !past->clip)
        return most;
    int64_t due = (past->noted / EFFECT_STEP + 1) * EFFECT_STEP;
    uint32_t name = name_of(file, past->clip);
    for (uint32_t i = 0; name != kNoClip && i < file->head->beginnings; i++) {
        if (!is_theirs(effects, &file->beginnings[i], name))
            continue;
        int64_t at = begins_from(&file->beginnings[i], past->clip, past->since, past->from, past->noted + 1);
        due = at < due ? at : due;
    }
    return due - past->noted < most ? due - past->noted : most;
}

Acts effects_acts(const Playing *playing)
{
    return (Acts){.time = playing->time, .character = playing->character, .doing = playing_doing(playing), .spot = playing->spot, .seen = 1};
}

static void note(Effects *effects, const Playing *playing)
{
    Acts acts = effects_acts(playing);
    effects_note(effects, &acts);
}

// The viewer was held up for long. What began before the last while of that is over by now, and nobody has seen where they stood in between:
// so that time passes at once, as it does without effects.
static void skip_ahead(Effects *effects, Playing *playing, int64_t until)
{
    playing_wait(playing, until - playing->time);
    note(effects, playing);
}

void effects_wait(Effects *effects, Playing *playing, int64_t microseconds)
{
    if (!effects->past.spots) {
        playing_wait(playing, microseconds);
        return;
    }
    int64_t until = playing->time + microseconds;
    note(effects, playing);  // something else may have been asked of them
    while (playing->time < until) {
        if (until - playing->time > 2 * OVER_BY_THEN && !playing->is_driven)  // what they are driven through goes from step to step anyway
            skip_ahead(effects, playing, until - OVER_BY_THEN);
        int64_t next = (playing->time / EFFECT_STEP + 1) * EFFECT_STEP;
        playing_wait(playing, (next < until ? next : until) - playing->time);
        note(effects, playing);
    }
}

// ---- How one is ----

static float metres_ahead(const Beginning *beginning, float seconds)
{
    float flown = between(0, seconds, beginning->flight);
    return beginning->flies * flown - beginning->slows * flown * flown / 2;
}

// Where it is at that time, while they are there, as far as it goes by it.
static Matrix placed(const EffectsFile *file, const Begun *begun, int64_t time, Matrix there)
{
    const Beginning *beginning = &file->beginnings[begun->beginning];
    const Effect *effect = &file->effects[beginning->effect];
    Matrix here = effect->with_turn ? there : begun->from;
    const Matrix *place = effect->with_place ? &there : &begun->from;
    for (int i = 0; i < 3; i++)
        here.row[i][3] = place->row[i][3];
    Vector out = beginning->from_there;
    out.z += metres_ahead(beginning, (float)(time - begun->at) / 1e6f);
    out = moved(&here, out);
    here.row[0][3] = out.x;
    here.row[1][3] = out.y;
    here.row[2][3] = out.z;
    return here;
}

// Where they were at that step, or as it was left behind.
static Matrix was_at(const Effects *effects, const Begun *begun, int64_t step)
{
    int64_t last = (begun->left - 1) / EFFECT_STEP;
    step = step < last ? step : last;
    if (step * EFFECT_STEP < begun->at)
        return begun->from;
    uint32_t bone = effects->hangs[begun->beginning];
    Spot spot = *spot_at_step(&effects->past, step);
    return bone == NO_BONE ? standing(spot) : hanging(effect_of(effects, begun->beginning), &hung_at_step(effects, step)[bone], spot);
}

// Its name and which it is of those that began, so that no two are alike, and each is the same whenever it is looked at.
static uint32_t seed_of(const Effect *effect, const Begun *begun)
{
    uint32_t seed = begun->number * 2654435761u;
    for (const char *letter = effect->name.text; *letter; letter++)
        seed = (seed ^ (uint8_t)*letter) * 16777619u;
    return seed;
}

static Shown *shown_of(Effects *effects, uint32_t number)
{
    Shown *is_free = nullptr;
    for (int i = 0; i < MOST_AT_ONCE; i++) {
        Shown *shown = &effects->shown[i];
        if (shown->steps.effect && shown->number == number)
            return shown;
        if (!is_free && !shown->steps.effect)
            is_free = shown;
    }
    return is_free;
}

static void stop_showing(Shown *shown)
{
    played_free(&shown->steps);
    played_free(&shown->now);
}

// Has it be as it was at that time, while they did this. False if there is no memory for it.
static bool bring_to(Effects *effects, const Begun *begun, const Acts *acts, Shown *shown)
{
    int64_t time = acts->time;
    const EffectsFile *file = &effects->file;
    const Effect *effect = &file->effects[file->beginnings[begun->beginning].effect];
    int64_t last_step = time / EFFECT_STEP * EFFECT_STEP;
    if (shown->steps.effect && shown->number == begun->number && begun->at + shown->steps.time > last_step && shown->steps.time)
        played_free(&shown->steps);  // it is further on than that: from its beginning again
    if (!shown->steps.effect) {
        Matrix here = placed(file, begun, begun->at, begun->from);
        if (!played_begin(file, effect, seed_of(effect, begun), &here, &shown->steps))
            return false;
        shown->number = begun->number;
    }
    Played *steps = &shown->steps;
    steps->let_go = begun->let_go - begun->at;
    for (int64_t at = begun->at + steps->time; at < last_step;) {
        int64_t next = (at / EFFECT_STEP + 1) * EFFECT_STEP;
        Matrix here = placed(file, begun, next, was_at(effects, begun, next / EFFECT_STEP));
        played_step(steps, next - at, &here);
        at = next;
    }
    if (!played_copy(steps, &shown->now))
        return false;
    int64_t rest = time - begun->at - steps->time;
    bool goes_along = acts->doing.clip && time < begun->left;
    Matrix here = placed(file, begun, time, goes_along ? is_at(effects, begun->beginning, acts) : was_at(effects, begun, time / EFFECT_STEP));
    if (rest > 0)
        played_step(&shown->now, rest, &here);
    shown->now.seen = !hangs(effects, begun->beginning) ? 1 : goes_along ? acts->seen : 0;
    return true;
}

void effects_show(Effects *effects, const Acts *acts, const Eye *eye, EffectsSeen *seen)
{
    const Past *past = &effects->past;
    int64_t time = acts->time;
    for (int i = 0; i < MOST_AT_ONCE; i++)
        effects->shown[i].seen = false;
    for (uint32_t i = first_begun(past); !effects->off && past->spots && i < past->count; i++) {
        const Begun *begun = begun_by_number(past, i);
        const Effect *effect = effect_of(effects, begun->beginning);
        if (time < begun->at || time >= begun->let_go + in_microseconds(effect->goes))
            continue;
        Shown *shown = shown_of(effects, i);
        if (!shown)
            break;
        shown->seen = bring_to(effects, begun, acts, shown) && played_show(&shown->now, eye, seen);
    }
    for (int i = 0; i < MOST_AT_ONCE; i++)
        if (!effects->shown[i].seen)
            stop_showing(&effects->shown[i]);
}

void effects_report_shown(const Effects *effects, const char *called, FILE *out)
{
    for (int i = 0; i < MOST_AT_ONCE; i++) {
        const Shown *shown = &effects->shown[i];
        if (!shown->seen)
            continue;
        const Matrix *here = &shown->now.nodes[0];
        fprintf(out, "%s %u: %s, began at %.3f s, %.3f s ago, shows %.2f, %u particles, at %.4f %.4f %.4f\n", called, shown->number, shown->now.effect->name.text,
            (double)begun_by_number(&effects->past, shown->number)->at / 1e6, (double)shown->now.time / 1e6, (double)played_shows(&shown->now),
            played_particles(&shown->now), (double)here->row[0][3], (double)here->row[1][3], (double)here->row[2][3]);
    }
}

void effects_report_whether(const Effects *effects, const char *called, FILE *out)
{
    fprintf(out, "%s: ", called);
    if (effects_can_be_seen(effects))
        fprintf(out, effects->off ? "off\n" : "on\n");
    else
        fprintf(out, *effects->why_not.text ? "cannot be used: %s\n" : "none\n", effects->why_not.text);
}

void effects_report(const Effects *effects, FILE *out)
{
    effects_report_whether(effects, "effects", out);
    if (!effects_can_be_seen(effects))
        return;
    effects_report_shown(effects, "effect", out);
    for (uint32_t i = 0; i < effects->file.head->left_out; i++)
        fprintf(out, "left out %u: %s: %s\n", i + 1, effects->file.left_out[i].what.text, effects->file.left_out[i].why.text);
}

// ---- All of it ----

static bool no_memory(Effects *effects)
{
    Reason why = {};
    refuse(&why, "there is no memory for it.");
    effects_free(effects);
    effects->why_not = why;
    return false;
}

// Of that character are the bones on which they hang; null if they can hang on none.
static bool make_room(const Character *character, Effects *effects)
{
    const EffectsFile *file = &effects->file;
    effects->hangs = calloc(file->head->beginnings + 1, sizeof *effects->hangs);
    effects->bones = calloc(file->head->beginnings + 1, sizeof *effects->bones);
    if (!effects->hangs || !effects->bones)
        return no_memory(effects);
    for (uint32_t i = 0; i < file->head->beginnings; i++) {
        const Beginning *beginning = &file->beginnings[i];
        effects->hangs[i] = NO_BONE;
        if (!*beginning->bone.text || strcmp(beginning->figure.text, effects->figure.text))
            continue;
        uint32_t bone = 0, known = 0;
        while (character && bone < character->bone_count && strcmp(character->bones[bone].name.text, beginning->bone.text))
            bone++;
        if (!character || bone == character->bone_count)
            return refuse(&effects->why_not, "an effect of %s hangs on %s, which is no bone of theirs that is known here.", effects->figure.text, beginning->bone.text);
        while (known < effects->bone_count && effects->bones[known] != bone)
            known++;
        if (known == effects->bone_count)
            effects->bones[effects->bone_count++] = bone;
        effects->hangs[i] = known;
    }
    effects->past.spots = calloc(SPOTS_KEPT, sizeof *effects->past.spots);
    effects->past.begun = calloc(MOST_BEGUN, sizeof *effects->past.begun);
    effects->past.hung = calloc((size_t)SPOTS_KEPT * effects->bone_count + 1, sizeof *effects->past.hung);
    return (effects->past.spots && effects->past.begun && effects->past.hung) || no_memory(effects);
}

void effects_create(const char *character_file, const char *figure, Effects *effects)
{
    *effects = (Effects){.past.noted = -1};
    snprintf(effects->figure.text, NAME_SIZE, "%s", figure);
    if (!effects_load(character_file, &effects->file, &effects->why_not) || !effects->file.file)
        return;
    const EffectsFile *file = &effects->file;
    uint32_t others = 0;
    while (others < file->head->beginnings && strcmp(file->beginnings[others].figure.text, figure))
        others++;
    if (others && others == file->head->beginnings) {
        refuse(&effects->why_not, "it has the effects of %s, and none of %s.", file->beginnings[0].figure.text, figure);
        return;
    }
    make_room(nullptr, effects);
}

void effects_create_beside(const Effects *first, const Character *character, Effects *effects)
{
    *effects = (Effects){.past.noted = -1, .file = first->file, .lent = true};
    snprintf(effects->figure.text, NAME_SIZE, "%s", character->name);
    if (effects_can_be_seen(first))
        make_room(character, effects);
}

bool effects_can_be_seen(const Effects *effects) { return effects->past.spots; }

void effects_free(Effects *effects)
{
    for (int i = 0; i < MOST_AT_ONCE; i++)
        stop_showing(&effects->shown[i]);
    free(effects->past.spots);
    free(effects->past.begun);
    free(effects->past.hung);
    free(effects->hangs);
    free(effects->bones);
    if (!effects->lent)
        effects_unload(&effects->file);
    *effects = (Effects){};
}
