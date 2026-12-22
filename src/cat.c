#include "cat.h"

#include <string.h>

static const int64_t kAtOnce = 16000;  // microseconds that pass at once, at most, while they fight: they may go over into another clip at any time

// ---- What it plays ----

static Moment moment_of(const CatRun *run, int64_t time) { return clip_moment(run->clip, time - run->began); }

// Where it stands at that time; and in placed how it is there, as seen from the way it faced as the run began.
static Spot take_run(const Cat *cat, const CatRun *run, int64_t time, Pose *pose)
{
    Moment moment = moment_of(run, time);
    pose_take(&cat->file.character, &moment, pose);
    Vector way = turned(turn_about_up(run->from.turned), pose->way);
    return (Spot){run->from.x + way.x, run->from.z + way.z, run->from.turned + pose->turn};
}

// What it played before goes on for a little while, and is mixed into what it plays now. Where it stands, that alone says.
static void mix_in_before(Cat *cat)
{
    float since = (float)(cat->time - cat->run.since) / 1e6f;
    if (!(since < cat->blend))
        return;
    const Character *character = &cat->file.character;
    take_run(cat, &cat->before, cat->time, &cat->other);
    pose_turn(character, cat->before.from.turned - cat->run.from.turned, &cat->other);
    for (uint32_t i = 0; i < character->bone_count; i++) {
        const Placement *was = &cat->other.placed[i];
        Placement *bone = &cat->pose.placed[i];
        bone->position = mixed_vector(was->position, bone->position, since / cat->blend);
        bone->rotation = mixed_turn(was->rotation, bone->rotation, since / cat->blend);
        bone->scale = mixed_vector(was->scale, bone->scale, since / cat->blend);
    }
}

// How it is now, on the stage.
static void stand(Cat *cat)
{
    const Character *character = &cat->file.character;
    Spot spot = cat->now.spot = take_run(cat, &cat->run, cat->time, &cat->pose);
    mix_in_before(cat);
    pose_turn(character, cat->run.from.turned, &cat->pose);
    pose_shift(character, (Vector){spot.x, 0, spot.z}, &cat->pose);
    pose_place(character, &cat->pose);
}

// It goes into that clip where it stands. The way that the clip has gone by then is not gone: so it began that much behind.
static void begin(Cat *cat, uint32_t clip, float into, int64_t time, Spot stands, float blend)
{
    cat->before = cat->run;
    cat->blend = blend;
    cat->run = (CatRun){.clip = &cat->file.character.clips[clip], .began = time - llroundf(into * 1e6f), .since = time};
    Spot gone = take_run(cat, &cat->run, time, &cat->other);
    float turn = stands.turned - gone.turned;
    Vector way = turned(turn_about_up(turn), (Vector){gone.x, 0, gone.z});
    cat->run.from = (Spot){stands.x - way.x, stands.z - way.z, turn};
}

// It goes from clip to clip up to that time, as each is left for the next.
static void play_until(Cat *cat, int64_t time)
{
    uint32_t i = 0;
    while (i < cat->file.head->leaves) {
        const CatLeave *leave = &cat->file.leaves[i++];
        int64_t at = cat->run.began + llroundf(leave->at * 1e6f);
        if (&cat->file.character.clips[leave->from] != cat->run.clip || at > time)
            continue;
        begin(cat, leave->to, 0, at, take_run(cat, &cat->run, at, &cat->other), leave->blend);
        i = 0;
    }
}

// ---- When it comes and goes ----

// It is there from now on, or there anew.
static void come(Cat *cat, const CatCall *call, int64_t time, Spot them)
{
    float c = cosf(them.turned), s = sinf(them.turned);
    Spot spot = {them.x + call->right * c + call->ahead * s, them.z + call->ahead * c - call->right * s, them.turned + call->turned};
    begin(cat, call->does, call->into, time, spot, 0);
    cat->there = true;
    cat->goes = false;
    cat->came++;
}

static const CatCall *call_of(const Cat *cat, const char *clip, CallWhen when)
{
    for (uint32_t i = 0; clip && i < cat->file.head->calls; i++)
        if (cat->file.calls[i].when == when && !strcmp(cat->file.calls[i].clip.text, clip))
            return &cat->file.calls[i];
    return nullptr;
}

// When their clip gets to that frame, or got there.
static int64_t time_of(const Doing *doing, float frame)
{
    return doing->since + llround((double)(frame - doing->from) / doing->clip->head->rate * 1e6);
}

static int64_t comes_after(const Cat *cat) { return cat->after_since + llroundf(cat->after->moment * 1e6f); }

static bool is_same(const Cat *cat, const Doing *doing) { return cat->their && !strcmp(cat->their, doing->clip->head->name.text) && cat->their_since == doing->since; }

int64_t cat_due_in(const Cat *cat, const Playing *them, int64_t most)
{
    Doing doing = playing_doing(them);
    if (!cat_can_come(cat) || !doing.clip || !(doing.clip->head->fights || cat->after))
        return most;
    most = kAtOnce < most ? kAtOnce : most;
    const CatCall *call = call_of(cat, doing.clip->head->name.text, CALL_AT);
    int64_t due = call && !(is_same(cat, &doing) && cat->answered) ? time_of(&doing, call->moment) - them->time : 0;
    most = due > 0 && due < most ? due : most;
    due = cat->after ? comes_after(cat) - them->time : 0;
    return due > 0 && due < most ? due : most;
}

// Out of a clip they were picked for they set off into an attack by way of a clip of every day, in which no time passes: that ends no fight.
static bool is_over(const Playing *them)
{
    Doing doing = playing_doing(them);
    return doing.clip && !doing.clip->head->fights && doing.since < them->time;
}

static void hear(Cat *cat, const Playing *them)
{
    Doing doing = playing_doing(them);
    if (!doing.clip)
        return;
    if (!is_same(cat, &doing)) {
        const CatCall *after = call_of(cat, cat->their, CALL_AFTER);
        if (after) {
            cat->after = after;
            cat->after_since = doing.since;
        }
        cat->their = doing.clip->head->name.text;
        cat->their_since = doing.since;
        cat->answered = false;
    }
    const CatCall *call = call_of(cat, cat->their, CALL_AT);
    if (call && !cat->answered && doing.from <= call->moment && time_of(&doing, call->moment) <= them->time) {
        cat->answered = true;
        come(cat, call, time_of(&doing, call->moment), them->spot);
    }
    cat->unseen = call && !cat->answered && doing.from <= call->moment && doing.frame >= call->unseen_from;
    bool in_their_model = playing_shows_cat(them);
    if (in_their_model)
        cat->there = false;
    if (in_their_model || cat->there || is_over(them))
        cat->after = nullptr;
    if (cat->after && comes_after(cat) <= them->time) {
        come(cat, cat->after, comes_after(cat), them->spot);
        cat->after = nullptr;
    }
}

// As their fight is over it fades, and is gone. It is so too if they fight again meanwhile, but do not call it.
static float fade(Cat *cat, const Playing *them)
{
    if (cat->there && !cat->goes && is_over(them)) {
        cat->goes = true;
        cat->goes_since = them->is_driven ? them->entered.since : them->picked;
    }
    if (!cat->there || !cat->goes)
        return 0;
    float gone = (float)(cat->time - cat->goes_since) / 1e6f;
    cat->there = gone < cat->file.head->fades;
    return cat->there ? gone / cat->file.head->fades : 1;
}

void cat_wait(Cat *cat, const Playing *them)
{
    if (!cat_can_come(cat))
        return;
    cat->time = them->time;
    hear(cat, them);
    float faded = fade(cat, them);
    cat->now = (CatNow){.there = cat->there, .unseen = cat->unseen, .faded = faded, .came = cat->came};
    if (!cat->there)
        return;
    play_until(cat, cat->time);
    Moment moment = moment_of(&cat->run, cat->time);
    float rate = moment.clip->head->rate;
    cat->now.doing = (Doing){.clip = moment.clip, .since = cat->run.since, .from = (float)(cat->run.since - cat->run.began) / 1e6f * rate, .frame = (float)moment.seconds * rate};
    stand(cat);
}

void cat_create(const char *character_file, const Character *character, Cat *cat)
{
    *cat = (Cat){};
    if (cat_file_load(character_file, &cat->file, &cat->why_not) &&
        !(pose_create(&cat->file.character, &cat->pose) && pose_create(&cat->file.character, &cat->other))) {
        cat_free(cat);
        refuse(&cat->why_not, "there is no memory for it.");
    }
    if (cat->file.missing && !character_has_cat(character))
        cat->why_not = (Reason){};
}

void cat_free(Cat *cat)
{
    pose_free(&cat->pose);
    pose_free(&cat->other);
    cat_file_free(&cat->file);
    *cat = (Cat){};
}

static const float kGone = 0.05f;   // metres from the camera at which nothing of it is left; more than what is cut off right before the camera (figure.hlsl)
static const float kWhole = 0.5f;   // and from which on it is all there

static float beyond(float low, float at, float high) { return fmaxf(fmaxf(low - at, at - high), 0); }

float cat_left_out(const Character *character, const Pose *pose, bool in_their_model, Vector eye)
{
    float nearest = INFINITY;
    for (uint32_t i = 0; i < character->part_count; i++) {
        Box box;
        if ((in_their_model && character->parts[i].head->shown != PART_CAT) || !pose_box(character, pose, i, in_their_model ? SEEN_CAT : 0, &box))
            continue;
        Vector way = {beyond(box.low.x, eye.x, box.high.x), beyond(box.low.y, eye.y, box.high.y), beyond(box.low.z, eye.z, box.high.z)};
        nearest = fminf(nearest, length_of(way));
    }
    return fminf(fmaxf((kWhole - nearest) / (kWhole - kGone), 0), 1);
}
