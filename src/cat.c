#include "cat.h"

#include <string.h>

static const int64_t kAtOnce = 16000;  // microseconds that pass at once, at most, while they fight: they may go over into another clip at any time

// ---- What it plays ----

static Moment moment_of(const CatRun *run, int64_t time) { return clip_moment(run->clip, time - run->began); }

// Where it stands at that time, and how it is there, in placed.
static Spot take_run(const Cat *cat, const CatRun *run, int64_t time, Pose *pose)
{
    const Character *character = &cat->file.character;
    Moment moment = moment_of(run, time);
    pose_take(character, &moment, pose);
    Vector way = turned(turn_about_up(run->from.turned), pose->way);
    Spot spot = {run->from.x + way.x, run->from.z + way.z, run->from.turned + pose->turn};
    pose_turn(character, run->from.turned, pose);
    pose_shift(character, (Vector){spot.x, 0, spot.z}, pose);
    return spot;
}

static void begin(Cat *cat, uint32_t clip, float into, int64_t time, Spot from, float blend)
{
    cat->before = cat->run;
    cat->blend = blend;
    cat->run = (CatRun){.clip = &cat->file.character.clips[clip], .began = time - llroundf(into * 1e6f), .since = time, .from = from};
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

static bool is_same(const Cat *cat, const Doing *doing) { return cat->their && !strcmp(cat->their, doing->clip->head->name.text) && cat->their_since == doing->since; }

int64_t cat_due_in(const Cat *cat, const Playing *them, int64_t most)
{
    if (!cat_can_come(cat) || !playing_fights(them))
        return most;
    most = kAtOnce < most ? kAtOnce : most;
    Doing doing = playing_doing(them);
    const CatCall *call = call_of(cat, doing.clip->head->name.text, CALL_AT);
    int64_t due = call && !(is_same(cat, &doing) && cat->answered) ? time_of(&doing, call->moment) - them->time : 0;
    return due > 0 && due < most ? due : most;
}

static void hear(Cat *cat, const Playing *them)
{
    Doing doing = playing_doing(them);
    if (!doing.clip)
        return;
    if (!is_same(cat, &doing)) {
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
}

// As their fight is over it fades, and is gone. It is so too if they fight again meanwhile, but do not call it.
static float fade(Cat *cat, const Playing *them)
{
    if (cat->there && !cat->goes && !playing_fights(them)) {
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
    cat->now.spot = take_run(cat, &cat->run, cat->time, &cat->pose);
    pose_place(&cat->file.character, &cat->pose);
}

void cat_create(const char *character_file, Cat *cat)
{
    *cat = (Cat){};
    if (cat_file_load(character_file, &cat->file, &cat->why_not) &&
        !(pose_create(&cat->file.character, &cat->pose) && pose_create(&cat->file.character, &cat->other))) {
        cat_free(cat);
        refuse(&cat->why_not, "there is no memory for it.");
    }
}

void cat_free(Cat *cat)
{
    pose_free(&cat->pose);
    pose_free(&cat->other);
    cat_file_free(&cat->file);
    *cat = (Cat){};
}
