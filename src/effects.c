#include "effects.h"

#include "shot.h"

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

// Who looks: +x is to the right in the picture, +y up in it, and +z ahead.
static Matrix looking(const Eye *eye)
{
    Vector x = eye->right, y = eye->up, z = eye->ahead, at = eye->at;
    return (Matrix){{{x.x, y.x, z.x, at.x}, {x.y, y.y, z.y, at.y}, {x.z, y.z, z.z, at.z}}};
}

static Matrix hanging(const Effect *effect, const Matrix *bone, Spot spot)
{
    Matrix here = effect->as_bone ? *bone : standing(spot);
    for (int axis = 0; axis < 3 && effect->as_bone == 2; axis++) {
        float large = sqrtf(here.row[0][axis] * here.row[0][axis] + here.row[1][axis] * here.row[1][axis] + here.row[2][axis] * here.row[2][axis]);
        for (int i = 0; i < 3 && large > 0; i++)
            here.row[i][axis] /= large;
    }
    for (int i = 0; i < 3; i++)
        here.row[i][3] = bone->row[i][3];
    return here;
}

static const Effect *effect_of(const Effects *effects, uint32_t beginning) { return &effects->file.effects[effects->file.beginnings[beginning].effect]; }

static Matrix *hung_at_step(const Effects *effects, int64_t step) { return &effects->past.hung[step % SPOTS_KEPT * effects->bone_count]; }

// They may have changed into another outfit, which has the same bones by other numbers.
static void know_bones(Effects *effects, const Character *character)
{
    if (effects->whose == character)
        return;
    pose_free(&effects->pose);
    for (uint32_t i = 0; i < effects->bone_count; i++) {
        Hanger *bone = &effects->bones[i];
        bone->number = 0;
        while (bone->number < character->bone_count && strcmp(character->bones[bone->number].name.text, bone->name))
            bone->number++;
        bone->number = bone->number < character->bone_count ? bone->number : NO_BONE;
    }
    effects->whose = character;
}

// Where one of those bones is now on the stage; one that this outfit lacks is where they stand.
static Matrix bone_now(const Effects *effects, uint32_t bone, const Acts *acts)
{
    uint32_t number = effects->bones[bone].number;
    return number == NO_BONE ? standing(acts->spot) : acts->places[number];
}

// Where they are now, as far as that beginning goes by it.
static Matrix is_at(const Effects *effects, uint32_t beginning, const Acts *acts)
{
    uint32_t bone = effects->hangs[beginning];
    if (bone == NO_BONE)
        return standing(acts->spot);
    Matrix at = bone_now(effects, bone, acts);
    return hanging(effect_of(effects, beginning), &at, acts->spot);
}

static void begin(Effects *effects, uint32_t which, const Clip *clip, int64_t since, int64_t at, const Acts *acts)
{
    Past *past = &effects->past;
    const Effect *effect = effect_of(effects, which);
    Begun *begun = begun_by_number(past, past->count);
    bool by_steps = effects->hangs[which] == NO_BONE && !acts->came;  // who came there at once was elsewhere at the steps before
    *begun = (Begun){.beginning = which, .number = past->count++, .at = at, .let_go = at + in_microseconds(effect->seconds), .left = INT64_MAX,
        .from = by_steps ? standing(stood_at(past, at)) : is_at(effects, which, acts), .since = since, .of_shot = shot_has_camera(clip), .left_shot = INT64_MAX};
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
    return beginning->clip == clip && !strcmp(beginning->figure.text, effects->figure.text) &&
           (!*beginning->outfit.text || !effects->whose || !strcmp(beginning->outfit.text, effects->whose->outfit));
}

// Whether it begins in that state of the game's controller, of all that play its clip; null if they are in none, as in a clip that was picked.
static bool is_of_state(const Beginning *beginning, const char *state)
{
    return !*beginning->state.text || (state ? !strcmp(beginning->state.text, state) : beginning->without_state);
}

// Begins all that the clip has from one time on until another.
static void begin_between(Effects *effects, const Clip *clip, const char *state, int64_t since, float from_frame, int64_t from, int64_t until, const Acts *acts)
{
    const EffectsFile *file = &effects->file;
    uint32_t name = name_of(file, clip);
    for (uint32_t i = 0; name != kNoClip && i < file->head->beginnings; i++) {
        if (!is_theirs(effects, &file->beginnings[i], name) || !is_of_state(&file->beginnings[i], state))
            continue;
        for (int64_t at = begins_from(&file->beginnings[i], clip, since, from_frame, from); at < until; at = begins_from(&file->beginnings[i], clip, since, from_frame, at + 1))
            begin(effects, i, clip, since, at, acts);
    }
}

static bool hangs(const Effects *effects, uint32_t beginning) { return effects->hangs[beginning] != NO_BONE && effect_of(effects, beginning)->with_place; }

static bool goes_with_camera(const Effects *effects, const Begun *begun) { return effects->file.beginnings[begun->beginning].on_camera; }

static bool in_its_clip(const Begun *begun, const Doing *doing) { return doing->clip && llabs(doing->since - begun->since) < kRoundedOff; }

// Whether there can be anything of it while they do that. Before they went into its clip there is nothing: what a key asks for counts from a little
// before it was pressed, and they were seen doing something else then. And what is made for a shot is there only in it: what goes with the game's camera for as long
// as that looks without a break, be it into their next clip; and the rest while they are driven by that clip. But what hangs on them is so whoever looks. Beyond that
// clip the rest goes on in the fight that the game always has follow, and in nothing else; and where another form came once the shot was over, it ends by itself.
static bool can_be_there(const Effects *effects, const Begun *begun, const Doing *doing, int64_t time)
{
    if (begun->of_shot && goes_with_camera(effects, begun))
        return begun->since - doing->since < kRoundedOff && doing->since < begun->left_shot && shot_looks(doing);
    if (!doing->clip)
        return !begun->of_shot || time < begun->left_shot;
    if (begun->since - doing->since >= kRoundedOff)
        return false;
    if (!begun->of_shot)
        return true;
    if (in_its_clip(begun, doing))
        return doing->state || hangs(effects, begun->beginning);
    return time <= begun->left_shot && doing->state && doing->clip->head->fights;
}

// Whether the game's camera looked at what they did last, until just before that time.
static bool shot_looked(const Past *past, int64_t until)
{
    Doing was = {.clip = past->clip, .state = past->state};
    if (was.clip)
        was.frame = past->from + (float)(until - 1 - past->since) / 1e6f * was.clip->head->rate;
    return shot_looks(&was);
}

// They do that from then on: what may not live on in its clip is let go.
static void let_go(Effects *effects, const Doing *doing, int64_t at)
{
    bool looked = shot_looked(&effects->past, at);
    const EffectsFile *file = &effects->file;
    uint32_t name = name_of(file, doing->clip);
    for (uint32_t i = first_begun(&effects->past); i < effects->past.count; i++) {
        Begun *begun = begun_by_number(&effects->past, i);
        const Beginning *beginning = &file->beginnings[begun->beginning];
        bool stays = !beginning->stays || begun->let_go <= at;
        for (uint32_t k = 0; !stays && k < beginning->stays; k++)
            stays = file->stays[beginning->first_stay + k] == name;
        if (!stays)
            begun->let_go = at > begun->at ? at : begun->at;
        bool stopped = goes_with_camera(effects, begun) ? !looked : looked && !doing->clip;  // the shot was over by then, or they left in the midst of it
        if (begun->left_shot > at && (stopped || !can_be_there(effects, begun, doing, at)))
            begun->left_shot = at;
    }
}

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
    for (uint32_t i = 0; acts->places && i < effects->bone_count; i++)
        hung_at_step(effects, step)[i] = bone_now(effects, i, acts);
}

void effects_note(Effects *effects, const Acts *acts)
{
    if (!effects_can_be_seen(effects))
        return;
    Past *past = &effects->past;
    Doing doing = acts->doing;
    int64_t now = acts->time, before = past->noted;
    know_bones(effects, acts->character);
    keep_places(effects, acts);
    if (doing.clip && acts->came != past->came) {
        leave_behind(effects, doing.since);
        past->came = acts->came;
    } else if (!doing.clip && past->clip) {  // at some time since they were asked last: at a step, whatever else that goes by
        leave_behind(effects, (now + EFFECT_STEP - 1) / EFFECT_STEP * EFFECT_STEP);
    }
    bool goes_on = before >= 0 && llabs(doing.since - past->since) < kRoundedOff && (doing.clip == past->clip || acts->character != past->character);
    if (goes_on) {
        begin_between(effects, doing.clip, doing.state, past->since, past->from, before + 1, now + 1, acts);
    } else {
        // A clip that was picked begins once they have got to it; but they have left. And what a key asks for counts from the step before it was
        // pressed (playing.h), so from a time up to which the clip before has been noted already.
        int64_t left = doing.clip && doing.since < now ? doing.since : now;
        left = left > 0 ? left : 0;
        if (past->clip)
            begin_between(effects, past->clip, past->state, past->since, past->from, before + 1, left, acts);
        let_go(effects, &doing, left);
        begin_between(effects, doing.clip, doing.state, doing.since, doing.from, left, now + 1, acts);
        past->since = doing.since;
        past->from = doing.from;
    }
    past->character = acts->character;
    past->clip = doing.clip;
    past->state = doing.state;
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

Acts effects_acts(const Playing *playing, const Pose *pose)
{
    return (Acts){.time = playing->time, .character = playing->character, .doing = playing_doing(playing), .spot = playing->spot, .places = pose ? pose->places : nullptr,
        .parts = pose && playing_fights(playing) ? pose->seen : nullptr, .seen = 1};
}

static bool hangs_any(const Effects *effects, const Clip *clip)
{
    uint32_t name = name_of(&effects->file, clip);
    for (uint32_t i = 0; name != kNoClip && i < effects->file.head->beginnings; i++)
        if (effects->hangs[i] != NO_BONE && is_theirs(effects, &effects->file.beginnings[i], name))
            return true;
    return false;
}

// To find out where their bones are is much work for each step. It matters while any effect hangs on one that began, or that their clip may begin.
static bool asks_for_bones(const Effects *effects, const Playing *playing)
{
    const Past *past = &effects->past;
    if (!effects->bone_count)
        return false;
    if (hangs_any(effects, playing_doing(playing).clip) || hangs_any(effects, past->clip))
        return true;
    for (uint32_t i = first_begun(past); i < past->count; i++) {
        const Begun *begun = begun_by_number(past, i);
        if (effects->hangs[begun->beginning] != NO_BONE && past->noted < begun->let_go + in_microseconds(effect_of(effects, begun->beginning)->goes))
            return true;
    }
    return false;
}

static void stop_showing(Shown *shown)
{
    played_free(&shown->steps);
    played_free(&shown->now);
}

// Nothing is left but the file.
static void forget_all(Effects *effects)
{
    for (int i = 0; i < MOST_AT_ONCE; i++)
        stop_showing(&effects->shown[i]);
    free(effects->past.spots);
    free(effects->past.begun);
    free(effects->past.hung);
    free(effects->hangs);
    free(effects->bones);
    pose_free(&effects->pose);
    *effects = (Effects){.file = effects->file, .lent = effects->lent, .figure = effects->figure};
}

// The file stays, as others may have borrowed it.
static bool no_memory(Effects *effects)
{
    forget_all(effects);
    return refuse(&effects->why_not, "there is no memory for it.");
}

static void note(Effects *effects, Playing *playing)
{
    bool asks = asks_for_bones(effects, playing);
    know_bones(effects, playing->character);
    if (asks && !effects->pose.places && !pose_create(playing->character, &effects->pose)) {
        no_memory(effects);
        return;
    }
    if (asks)
        playing_take(playing, &effects->pose);
    Acts acts = effects_acts(playing, asks ? &effects->pose : nullptr);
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
    while (playing->time < until && effects->past.spots) {
        if (until - playing->time > 2 * OVER_BY_THEN && !playing->is_driven)  // what they are driven through goes from step to step anyway
            skip_ahead(effects, playing, until - OVER_BY_THEN);
        playing_wait(playing, effects_due_in(effects, until - playing->time));  // from step to step, and to each moment at which one begins on a bone
        note(effects, playing);
    }
    playing_wait(playing, until - playing->time);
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

// Has it be as it was at that time, while they did this, looked at from there. False if there is no memory for it.
static bool bring_to(Effects *effects, const Begun *begun, const Acts *acts, const Eye *eye, Shown *shown)
{
    int64_t time = acts->time;
    const EffectsFile *file = &effects->file;
    const Effect *effect = &file->effects[file->beginnings[begun->beginning].effect];
    bool on_camera = goes_with_camera(effects, begun);  // where that was before is not known, and does not matter: only what is seen now is brought there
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
        Matrix here = placed(file, begun, next, on_camera ? begun->from : was_at(effects, begun, next / EFFECT_STEP));
        played_step(steps, next - at, &here);
        at = next;
    }
    if (!played_copy(steps, &shown->now))
        return false;
    int64_t rest = time - begun->at - steps->time;
    bool goes_along = acts->doing.clip && time < begun->left;
    Matrix here = placed(file, begun, time, on_camera ? begun->from : goes_along ? is_at(effects, begun->beginning, acts) : was_at(effects, begun, time / EFFECT_STEP));
    if (rest > 0)
        played_step(&shown->now, rest, &here);
    if (on_camera) {
        Matrix looks = looking(eye);
        here = placed(file, begun, time, looks);
        played_place(&shown->now, &here);
    }
    shown->now.seen = !hangs(effects, begun->beginning) ? 1 : goes_along ? acts->seen : 0;
    return true;
}

// The time it is seen at. What they did next let go of it, but they are not seen doing that yet, as between two pictures that are looked back at: then it is as it was just then.
static int64_t seen_at(const Effects *effects, const Begun *begun, const Acts *acts)
{
    bool cut_short = begun->let_go < begun->at + in_microseconds(effect_of(effects, begun->beginning)->seconds);
    return cut_short && acts->time > begun->let_go && in_its_clip(begun, &acts->doing) ? begun->let_go : acts->time;
}

// What a shot has behind them: it goes with the camera, and the game takes it away with that clip.
static bool is_background(const Effects *effects, const Begun *begun)
{
    return begun->of_shot && goes_with_camera(effects, begun) && effects->file.beginnings[begun->beginning].stays;
}

// From the middle of the picture on.
static void enlarge(const Eye *eye, float larger, SeenCorner *corners, size_t count)
{
    for (size_t i = 0; i < count; i++) {
        Vector to = from_to(eye->at, corners[i].place), aside = sum(scaled(eye->right, along(to, eye->right)), scaled(eye->up, along(to, eye->up)));
        corners[i].place = sum(corners[i].place, scaled(aside, larger - 1));
    }
}

// ---- What they wear ----

static const Part *part_called(const Character *character, const char *name)
{
    for (uint32_t i = 0; i < character->part_count; i++)
        if (!strcmp(character->parts[i].head->name.text, name))
            return &character->parts[i];
    return nullptr;
}

// Its corners on the stage, as its bones have them now. False if there is no memory for it. As the mesh is not that of a particle, its program is given what the mesh itself has.
static bool show_worn(const EffectsFile *file, const Worn *worn, const Acts *acts, const Part *part, float shows, const Eye *eye, EffectsSeen *seen)
{
    const EffectMesh *mesh = &file->meshes[worn->mesh];
    if (!seen_make_room(seen, mesh->head->corners, mesh->head->indices))
        return false;
    uint32_t from = (uint32_t)seen->corner_count, first = (uint32_t)seen->index_count;
    const Pose pose = {.places = (Matrix *)acts->places};
    Vector low = {INFINITY, INFINITY, INFINITY}, high = scaled(low, -1);
    for (uint32_t i = 0; i < mesh->head->corners; i++) {
        const EffectCorner *corner = &mesh->corners[i];
        Vertex out = part->vertices[i];
        SeenCorner now = {.place = pose_point(&pose, part, &out), .tangent = {1, 0, 0, 1}};
        out.position = sum(out.position, corner->normal);
        now.normal = from_to(now.place, pose_point(&pose, part, &out));
        memcpy(now.colour, corner->colour, sizeof now.colour);
        for (int k = 0; k < 2; k++)
            memcpy(now.given[k], (float[]){corner->uv[k][0], corner->uv[k][1], 0, 1}, sizeof now.given[k]);
        seen->corners[seen->corner_count++] = now;
        low = (Vector){fminf(low.x, now.place.x), fminf(low.y, now.place.y), fminf(low.z, now.place.z)};
        high = (Vector){fmaxf(high.x, now.place.x), fmaxf(high.y, now.place.y), fmaxf(high.z, now.place.z)};
    }
    for (uint32_t i = 0; i < mesh->head->indices; i++)
        seen->indices[seen->index_count++] = from + mesh->indices[i];
    float away = along(from_to(eye->at, scaled(sum(low, high), 0.5f)), eye->ahead);
    for (uint32_t i = 0; i < worn->materials; i++)
        if (!seen_add_piece(seen, (Piece){.material = worn->material[i], .first = first, .count = mesh->head->indices, .queue = file->materials[worn->material[i]].queue, .away = away,
                                          .shows = 1, .seconds = (float)((double)acts->time / 1e6), .gone = 1 - shows}))
            return false;
    return true;
}

static void show_what_they_wear(Effects *effects, const Acts *acts, const Eye *eye, EffectsSeen *seen)
{
    const EffectsFile *file = &effects->file;
    effects->worn = nullptr;
    for (uint32_t i = 0; effects_can_be_seen(effects) && !effects->off && acts->parts && i < file->head->worn; i++) {
        const Worn *worn = &file->worn[i];
        if (strcmp(worn->figure.text, effects->figure.text) || strcmp(worn->outfit.text, acts->character->outfit))
            continue;
        const Part *part = part_called(acts->character, worn->part.text);
        if (!part || part->head->shown != PART_AS_EFFECT || part->head->vertices != file->meshes[worn->mesh].head->corners)
            continue;
        float shows = acts->parts[part - acts->character->parts];
        if (shows > 0 && show_worn(file, worn, acts, part, shows, eye, seen)) {
            effects->worn = worn;
            effects->worn_shows = shows;
        }
    }
}

void effects_show(Effects *effects, const Acts *acts, const Eye *eye, float larger, EffectsSeen *seen)
{
    const Past *past = &effects->past;
    know_bones(effects, acts->character);
    for (int i = 0; i < MOST_AT_ONCE; i++)
        effects->shown[i].seen = false;
    for (uint32_t i = first_begun(past); !effects->off && past->spots && i < past->count; i++) {
        const Begun *begun = begun_by_number(past, i);
        Acts then = *acts;
        then.time = seen_at(effects, begun, acts);
        if (then.time < begun->at || then.time > begun->let_go + in_microseconds(effect_of(effects, begun->beginning)->goes) ||
            !can_be_there(effects, begun, &acts->doing, acts->time))
            continue;
        Shown *shown = shown_of(effects, i);
        if (!shown)
            break;
        size_t before = seen->corner_count;
        shown->seen = bring_to(effects, begun, &then, eye, shown) && played_show(&shown->now, eye, seen);
        if (larger != 1 && is_background(effects, begun))
            enlarge(eye, larger, seen->corners + before, seen->corner_count - before);
    }
    for (int i = 0; i < MOST_AT_ONCE; i++)
        if (!effects->shown[i].seen)
            stop_showing(&effects->shown[i]);
    show_what_they_wear(effects, acts, eye, seen);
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
    if (effects->worn)
        fprintf(out, "worn by %s: %s, shows %.3f\n", effects->figure.text, effects->worn->part.text, (double)effects->worn_shows);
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

// Of that character are the bones on which they hang.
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
        uint32_t known = 0;
        while (known < effects->bone_count && strcmp(effects->bones[known].name, beginning->bone.text))
            known++;
        if (known == effects->bone_count)
            effects->bones[effects->bone_count++].name = beginning->bone.text;
        effects->hangs[i] = known;
    }
    know_bones(effects, character);
    for (uint32_t i = 0; i < effects->bone_count; i++)
        if (effects->bones[i].number == NO_BONE)
            return refuse(&effects->why_not, "an effect of %s hangs on %s, which is no bone of theirs that is known here.", effects->figure.text, effects->bones[i].name);
    effects->past.spots = calloc(SPOTS_KEPT, sizeof *effects->past.spots);
    effects->past.begun = calloc(MOST_BEGUN, sizeof *effects->past.begun);
    effects->past.hung = calloc((size_t)SPOTS_KEPT * effects->bone_count + 1, sizeof *effects->past.hung);
    return (effects->past.spots && effects->past.begun && effects->past.hung) || no_memory(effects);
}

void effects_create(const char *character_file, const Character *character, Effects *effects)
{
    const char *figure = character->name;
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
    make_room(character, effects);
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
    forget_all(effects);
    if (!effects->lent)
        effects_unload(&effects->file);
    *effects = (Effects){};
}
