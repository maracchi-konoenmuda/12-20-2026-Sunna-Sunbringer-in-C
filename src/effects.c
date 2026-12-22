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

static void begin(Effects *effects, uint32_t which, int64_t at)
{
    Past *past = &effects->past;
    const Effect *effect = &effects->file.effects[effects->file.beginnings[which].effect];
    Begun *begun = begun_by_number(past, past->count);
    *begun = (Begun){.beginning = which, .number = past->count++, .at = at, .let_go = at + in_microseconds(effect->seconds), .spot = stood_at(past, at)};
}

// Begins all that the clip has from one time on until another. What it does goes on from since, where it is so many frames in.
static void begin_between(Effects *effects, const Clip *clip, int64_t since, float from_frame, int64_t from, int64_t until)
{
    const EffectsFile *file = &effects->file;
    uint32_t name = name_of(file, clip);
    for (uint32_t i = 0; name != kNoClip && i < file->head->beginnings; i++) {
        const Beginning *beginning = &file->beginnings[i];
        if (beginning->clip != name || strcmp(beginning->figure.text, effects->figure.text))
            continue;
        int64_t at = since + in_microseconds(beginning->seconds - from_frame / clip->head->rate), round = in_microseconds(clip->head->length);
        if (at < since && since - at < kRoundedOff)
            at = since;
        for (; at < from && clip->head->goes_round && round > 0; at += round)
            ;
        for (; at >= from && at < until; at += round) {
            begin(effects, i, at);
            if (!clip->head->goes_round || round <= 0)
                break;
        }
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

// What they do now, which goes on from what was noted last.
static void note(Effects *effects, const Playing *playing)
{
    Past *past = &effects->past;
    Doing doing = playing_doing(playing);
    int64_t now = playing->time, before = past->noted;
    if (now % EFFECT_STEP == 0)
        *spot_at_step(past, now / EFFECT_STEP) = playing->spot;
    bool goes_on = before >= 0 && llabs(doing.since - past->since) < kRoundedOff && (doing.clip == past->clip || playing->character != past->character);
    if (goes_on) {
        begin_between(effects, doing.clip, past->since, past->from, before + 1, now + 1);
    } else {
        // A clip that was picked begins once they have got to it; but they have left. And what a key asks for counts from the step before it was
        // pressed (playing.h), so from a time up to which the clip before has been noted already.
        int64_t left = doing.since < now ? doing.since : now;
        left = left > 0 ? left : 0;
        if (past->clip)
            begin_between(effects, past->clip, past->since, past->from, before + 1, left);
        let_go(effects, doing.clip, left);
        begin_between(effects, doing.clip, doing.since, doing.from, left, now + 1);
        past->since = doing.since;
        past->from = doing.from;
    }
    past->character = playing->character;
    past->clip = doing.clip;
    past->noted = now;
}

// The viewer was held up for long. What began before the last while of that is over by now, and nobody has seen where they stood in between:
// so that time passes at once, as it does without effects.
static void skip_ahead(Effects *effects, Playing *playing, int64_t until)
{
    int64_t first = playing->time / EFFECT_STEP + 1, last = until / EFFECT_STEP;
    for (int64_t step = first > last - SPOTS_KEPT ? first : last - SPOTS_KEPT + 1; step <= last; step++)
        *spot_at_step(&effects->past, step) = playing->spot;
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

// Where it is at that time, while they stand there.
static Matrix placed(const EffectsFile *file, const Begun *begun, int64_t time, Spot stand)
{
    const Beginning *beginning = &file->beginnings[begun->beginning];
    const Effect *effect = &file->effects[beginning->effect];
    float radians = effect->with_turn ? stand.turned : begun->spot.turned, c = cosf(radians), s = sinf(radians);
    Vector at = effect->with_place ? (Vector){stand.x, 0, stand.z} : (Vector){begun->spot.x, 0, begun->spot.z};
    Vector out = beginning->from_there;
    out.z += metres_ahead(beginning, (float)(time - begun->at) / 1e6f);
    at = sum(at, (Vector){c * out.x + s * out.z, out.y, -s * out.x + c * out.z});
    return (Matrix){{{c, 0, s, at.x}, {0, 1, 0, at.y}, {-s, 0, c, at.z}}};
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

// Has it be as it was at that time. False if there is no memory for it.
static bool bring_to(Effects *effects, const Begun *begun, int64_t time, Spot stand, Shown *shown)
{
    const EffectsFile *file = &effects->file;
    const Effect *effect = &file->effects[file->beginnings[begun->beginning].effect];
    int64_t last_step = time / EFFECT_STEP * EFFECT_STEP;
    if (shown->steps.effect && shown->number == begun->number && begun->at + shown->steps.time > last_step && shown->steps.time)
        played_free(&shown->steps);  // it is further on than that: from its beginning again
    if (!shown->steps.effect) {
        Matrix here = placed(file, begun, begun->at, begun->spot);
        if (!played_begin(file, effect, seed_of(effect, begun), &here, &shown->steps))
            return false;
        shown->number = begun->number;
    }
    Played *steps = &shown->steps;
    steps->let_go = begun->let_go - begun->at;
    for (int64_t at = begun->at + steps->time; at < last_step;) {
        int64_t next = (at / EFFECT_STEP + 1) * EFFECT_STEP;
        Matrix here = placed(file, begun, next, *spot_at_step(&effects->past, next / EFFECT_STEP));
        played_step(steps, next - at, &here);
        at = next;
    }
    if (!played_copy(steps, &shown->now))
        return false;
    int64_t rest = time - begun->at - steps->time;
    Matrix here = placed(file, begun, time, stand);
    if (rest > 0)
        played_step(&shown->now, rest, &here);
    return true;
}

const EffectsSeen *effects_show(Effects *effects, const Playing *playing, int64_t time, const Eye *eye)
{
    seen_forget(&effects->seen);
    const Past *past = &effects->past;
    for (int i = 0; i < MOST_AT_ONCE; i++)
        effects->shown[i].seen = false;
    for (uint32_t i = first_begun(past); !effects->off && past->spots && i < past->count; i++) {
        const Begun *begun = begun_by_number(past, i);
        const Effect *effect = &effects->file.effects[effects->file.beginnings[begun->beginning].effect];
        if (time < begun->at || time >= begun->let_go + in_microseconds(effect->goes))
            continue;
        Shown *shown = shown_of(effects, i);
        if (!shown)
            break;
        shown->seen = bring_to(effects, begun, time, playing->spot, shown) && played_show(&shown->now, eye, &effects->seen);
    }
    for (int i = 0; i < MOST_AT_ONCE; i++)
        if (!effects->shown[i].seen)
            stop_showing(&effects->shown[i]);
    seen_put_in_order(&effects->seen);
    return &effects->seen;
}

void effects_report(const Effects *effects, FILE *out)
{
    fprintf(out, "effects: ");
    if (!effects_can_be_seen(effects)) {
        fprintf(out, *effects->why_not.text ? "cannot be used: %s\n" : "none\n", effects->why_not.text);
        return;
    }
    fprintf(out, effects->off ? "off\n" : "on\n");
    for (int i = 0; i < MOST_AT_ONCE; i++) {
        const Shown *shown = &effects->shown[i];
        if (!shown->seen)
            continue;
        const Matrix *here = &shown->now.nodes[0];
        fprintf(out, "effect %u: %s, began at %.3f s, %.3f s ago, shows %.2f, %u particles, at %.4f %.4f %.4f\n", shown->number, shown->now.effect->name.text,
            (double)begun_by_number(&effects->past, shown->number)->at / 1e6, (double)shown->now.time / 1e6, (double)played_shows(&shown->now),
            played_particles(&shown->now), (double)here->row[0][3], (double)here->row[1][3], (double)here->row[2][3]);
    }
    for (uint32_t i = 0; i < effects->file.head->left_out; i++)
        fprintf(out, "left out %u: %s: %s\n", i + 1, effects->file.left_out[i].what.text, effects->file.left_out[i].why.text);
}

// ---- All of it ----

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
    effects->past.spots = calloc(SPOTS_KEPT, sizeof *effects->past.spots);
    effects->past.begun = calloc(MOST_BEGUN, sizeof *effects->past.begun);
    if (effects->past.spots && effects->past.begun)
        return;
    refuse(&effects->why_not, "there is no memory for it.");
    free(effects->past.spots);
    effects->past.spots = nullptr;
}

bool effects_can_be_seen(const Effects *effects) { return effects->past.spots; }

void effects_free(Effects *effects)
{
    for (int i = 0; i < MOST_AT_ONCE; i++)
        stop_showing(&effects->shown[i]);
    seen_free(&effects->seen);
    free(effects->past.spots);
    free(effects->past.begun);
    effects_unload(&effects->file);
    *effects = (Effects){};
}
