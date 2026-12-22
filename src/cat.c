#include "cat.h"

#include <string.h>

static const int64_t kAtOnce = 16000;  // microseconds that pass at once, at most, while they fight: they may go over into another clip at any time
static const float kStep = SWING_STEP / 1e6f;  // seconds from one time it is asked what it is to do to the next: theirs, so that each time they are where they are
static const float kGivesWayIn = 0.06f;       // seconds until it gives way as fast as it can
static const float kThrown = 0.05f;           // metres that an attack still takes it
static const int64_t kHeldUp = 1000000;       // microseconds that pass at once only after the viewer was held up for long: else each step is asked for (cat_due_in)

// ---- What it plays ----

static Moment moment_of(const CatRun *run, int64_t time) { return clip_moment(run->clip, time - run->began); }

// How far the clip has taken it by then, with all its rounds.
static Vector gone_by(const Cat *cat, const CatRun *run, int64_t time, Pose *pose)
{
    Moment moment = moment_of(run, time), whole = {.clip = run->clip, .seconds = run->clip->head->length};
    Vector rounds = {};
    if (moment.round > 1) {
        pose_take(&cat->file.character, &whole, pose);
        rounds = scaled(pose->way, (float)(moment.round - 1));
    }
    pose_take(&cat->file.character, &moment, pose);
    return sum(rounds, pose->way);
}

// Where it stands at that time, but for how it drifts; and in placed how it is there, as seen from the way it faced as the run began.
static Spot take_run(const Cat *cat, const CatRun *run, int64_t time, Pose *pose)
{
    Vector way = turned(turn_about_up(run->from.turned), gone_by(cat, run, time, pose));
    return (Spot){run->from.x + way.x, run->from.z + way.z, run->from.turned + pose->turn};
}

static Spot where(const Cat *cat, int64_t time, Pose *pose)
{
    Spot spot = take_run(cat, &cat->run, time, pose);
    float since = (float)(time - cat->drifts_since) / 1e6f;
    return (Spot){spot.x + cat->drifts.x * since, spot.z + cat->drifts.z * since, spot.turned};
}

// Where the middle of it is: its clips have it sway about where it stands.
static Vector body_of(Cat *cat, int64_t time)
{
    const Character *character = &cat->file.character;
    Spot spot = where(cat, time, &cat->other);
    pose_turn(character, cat->run.from.turned, &cat->other);
    pose_place(character, &cat->other);
    const Matrix *body = &cat->other.places[cat->file.head->body];
    return (Vector){spot.x + body->row[0][3], 0, spot.z + body->row[2][3]};
}

static float share_of_run(const Cat *cat, int64_t time)  // or else it is still mixed with what it played before
{
    float since = (float)(time - cat->run.since) / 1e6f;
    return since < cat->blend ? since / cat->blend : 1;
}

// What it played before goes on for a little while, and is mixed into what it plays now. Where it stands, that alone says.
static void mix_in_before(Cat *cat)
{
    float share = share_of_run(cat, cat->time);
    if (share >= 1)
        return;
    const Character *character = &cat->file.character;
    take_run(cat, &cat->before, cat->time, &cat->other);
    pose_turn(character, cat->before.from.turned - cat->run.from.turned, &cat->other);
    for (uint32_t i = 0; i < character->bone_count; i++) {
        const Placement *was = &cat->other.placed[i];
        Placement *bone = &cat->pose.placed[i];
        bone->position = mixed_vector(was->position, bone->position, share);
        bone->rotation = mixed_turn(was->rotation, bone->rotation, share);
        bone->scale = mixed_vector(was->scale, bone->scale, share);
    }
}

// How it is now, on the stage.
static void stand(Cat *cat)
{
    const Character *character = &cat->file.character;
    Spot spot = cat->now.spot = where(cat, cat->time, &cat->pose);
    mix_in_before(cat);
    pose_turn(character, cat->run.from.turned, &cat->pose);
    pose_shift(character, (Vector){spot.x, 0, spot.z}, &cat->pose);
    pose_place(character, &cat->pose);
}

// It stands there at that time, and its clip leads on from there.
static void lay_from(Cat *cat, int64_t time, Spot stands)
{
    cat->run.from = (Spot){};
    Spot gone = take_run(cat, &cat->run, time, &cat->other);
    float turn = stands.turned - gone.turned;
    Vector way = turned(turn_about_up(turn), (Vector){gone.x, 0, gone.z});
    cat->run.from = (Spot){stands.x - way.x, stands.z - way.z, turn};
    cat->drifts_since = time;
}

// It goes into that state where it stands. The way that the clip has gone by then is not gone: so it began that much behind.
static void begin(Cat *cat, uint32_t state, float into, int64_t time, Spot stands, float blend)
{
    cat->before = cat->run;
    cat->blend = blend;
    cat->state = state;
    cat->run = (CatRun){.clip = &cat->file.character.clips[cat->file.states[state].clip], .began = time - llroundf(into * 1e6f), .since = time};
    lay_from(cat, time, stands);
}

static Spot beside(Spot them, float right, float ahead, float turned)
{
    float c = cosf(them.turned), s = sinf(them.turned);
    return (Spot){them.x + right * c + ahead * s, them.z + ahead * c - right * s, them.turned + turned};
}

static void take_way(Cat *cat, const CatWay *way, int64_t time, Spot them)
{
    const Clip *next = &cat->file.character.clips[cat->file.states[way->to].clip];
    Moment moment = moment_of(&cat->run, time);
    float into = way->in_step ? (float)(moment.seconds / moment.clip->head->length) * next->head->length : way->into;
    const CatFollows *rules = &cat->file.head->follows;
    if (way->with) {
        cat->gives_way = cat->drifts = (Vector){};
        cat->them = them;
        cat->came++;
    }
    begin(cat, way->to, into, time, way->with ? beside(them, rules->right, rules->ahead, 0) : where(cat, time, &cat->other), way->blend);
    if (way->with)
        cat->body = body_of(cat, time);
    if (way->when == WAY_TOO_FAR)
        cat->following.at_once = false;
}

// Once their fight is over it does not come to them any more: it goes where it is.
static const CatWay *way_for(const Cat *cat, WayWhen when)
{
    for (uint32_t i = 0; i < cat->file.head->ways; i++) {
        const CatWay *way = &cat->file.ways[i];
        if (way->from == cat->state && way->when == when && !(cat->goes && way->with))
            return way;
    }
    return nullptr;
}

static int64_t time_of_way(const Cat *cat, const CatWay *way) { return way ? cat->run.began + llroundf(way->at * 1e6f) : INT64_MAX; }

// ---- What it is to do ----

static bool they_move(const Cat *cat, const Playing *them)
{
    Doing doing = playing_doing(them);
    for (uint32_t i = 0; doing.state && doing.clip->head->fights && i < cat->file.head->moves; i++)
        if (!strcmp(cat->file.moves[i].text, doing.state))
            return true;
    return false;
}

// How fast the clip takes it over the stage in the next step.
static Vector speed_of(Cat *cat, const CatRun *run, int64_t time)
{
    Spot now = take_run(cat, run, time, &cat->other), then = take_run(cat, run, time + SWING_STEP, &cat->other);
    return (Vector){(then.x - now.x) / kStep, 0, (then.z - now.z) / kStep};
}

// Whether an attack still takes it somewhere: then nothing else does.
static bool is_thrown(Cat *cat, int64_t time)
{
    const Clip *clip = cat->run.clip;
    Spot now = take_run(cat, &cat->run, time, &cat->other), end = take_run(cat, &cat->run, cat->run.began + clip_length(clip), &cat->other);
    return !clip->head->goes_round && hypotf(end.x - now.x, end.z - now.z) > kThrown;
}

// It goes over into another state if it is to and may; and by that may be with them.
static void change_state(Cat *cat, int64_t time, Goes goes, Spot them)
{
    if (share_of_run(cat, time) < 1)
        return;
    const CatWay *way = cat->following.at_once ? way_for(cat, WAY_TOO_FAR) : nullptr;
    way = way ? way : way_for(cat, !goes.goes ? WAY_STANDS : goes.runs ? WAY_RUNS : WAY_WALKS);
    if (way)
        take_way(cat, way, time, them);
}

// How fast it drifts until the next step: as it gives way to them, and as far as what it played before still has a share in where it goes.
static void drift(Cat *cat, int64_t time, Vector body_goes, Spot them, Vector they_go)
{
    const CatFollows *rules = &cat->file.head->follows;
    Vector change = from_to(cat->gives_way, following_give_way(rules, cat->body, body_goes, them, they_go));
    float at_once = rules->aside_at_most * kStep / kGivesWayIn, by = length_of(change);
    cat->gives_way = cat->drifts = sum(cat->gives_way, by > at_once ? scaled(change, at_once / by) : change);
    float share = share_of_run(cat, time + SWING_STEP / 2);
    if (share < 1)
        cat->drifts = sum(cat->drifts, scaled(from_to(speed_of(cat, &cat->run, time), speed_of(cat, &cat->before, time)), 1 - share));
}

// The next step begins, with them where they are now.
static void step(Cat *cat, int64_t time, const Playing *them)
{
    const CatFollows *rules = &cat->file.head->follows;
    Vector they_go = {(them->spot.x - cat->them.x) / kStep, 0, (them->spot.z - cat->them.z) / kStep}, body = body_of(cat, time);
    Vector body_goes = from_to(cat->gives_way, scaled(from_to(cat->body, body), 1 / kStep));  // by itself, also as it comes round
    cat->them = them->spot;
    cat->body = body;
    cat->stepped = time;
    Goes goes = following_step(rules, where(cat, time, &cat->other), them->spot, they_move(cat, them), SWING_STEP, &cat->following);
    if (is_thrown(cat, time))
        return;
    uint32_t came = cat->came;
    change_state(cat, time, goes, them->spot);
    if (cat->came != came)
        body_goes = (Vector){};
    Spot at = where(cat, time, &cat->other);
    if (goes.goes && way_for(cat, WAY_STANDS)) {  // it walks or runs
        float turn = following_turn(rules, at, goes.way, them->spot) * fminf(rules->quickly * kStep, 1);
        turn = between(-rules->at_most * kStep, turn, rules->at_most * kStep);
        at.turned += turn;
        cat->before.from.turned += turn;
    }
    lay_from(cat, time, at);
    drift(cat, time, body_goes, them->spot, they_go);
}

static int64_t next_step(const Cat *cat) { return cat->file.can_follow ? (cat->stepped / SWING_STEP + 1) * SWING_STEP : INT64_MAX; }

// Nobody has seen where it went meanwhile, so it did not go anywhere: it is just as it was, and goes on from there.
static void skip_ahead(Cat *cat, int64_t time, Spot them)
{
    int64_t by = (time - cat->stepped) / SWING_STEP * SWING_STEP;
    for (CatRun *run = &cat->run; run; run = run == &cat->run ? &cat->before : nullptr) {
        run->began += by;
        run->since += by;
    }
    cat->drifts_since += by;
    cat->stepped += by;
    cat->them = them;
}

// It goes from state to state as each is left for the next, and does what it is to do, up to that time.
static void play_until(Cat *cat, int64_t time, const Playing *them)
{
    if (cat->file.can_follow && time - cat->stepped > kHeldUp)
        skip_ahead(cat, time, them->spot);
    for (;;) {
        const CatWay *way = way_for(cat, WAY_AT);
        int64_t left = time_of_way(cat, way), next = next_step(cat);
        if (left > time && next > time)
            return;
        if (left <= next)
            take_way(cat, way, left, them->spot);
        else
            step(cat, next, them);
    }
}

// How much of it is no longer seen as it is about to be with them at once.
static float goes_to_them(const Cat *cat)
{
    const CatFollows *rules = &cat->file.head->follows;
    const CatWay *way = way_for(cat, WAY_AT);
    int64_t left = way && way->with ? time_of_way(cat, way) - cat->time : INT64_MAX;
    int64_t sooner = way_for(cat, WAY_TOO_FAR) ? following_at_once_in(rules, &cat->following) : INT64_MAX;
    sooner -= sooner && sooner < INT64_MAX ? cat->time - cat->stepped : 0;
    left = sooner < left ? sooner : left;
    return left == INT64_MAX || rules->fades <= 0 ? 0 : 1 - between(0, (float)left / 1e6f / rules->fades, 1);
}

// ---- When it comes and goes ----

// It is there from now on, or there anew.
static void come(Cat *cat, const CatCall *call, int64_t time, Spot them)
{
    if (!cat->there)
        cat->following = (CatFollowing){.lots = cat->following.lots};
    cat->following.far = 0;
    cat->following.at_once = false;
    cat->gives_way = cat->drifts = (Vector){};
    cat->them = them;
    cat->stepped = time;
    begin(cat, call->state, call->into, time, beside(them, call->right, call->ahead, call->turned), 0);
    cat->body = body_of(cat, time);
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
    if (cat->there) {
        const CatWay *way = way_for(cat, WAY_AT);
        int64_t next = next_step(cat), left = way && way->with ? time_of_way(cat, way) : INT64_MAX;
        next = (left < next ? left : next) - them->time;
        most = next > 0 && next < most ? next : most;
    }
    if (!cat_can_come(cat) || !doing.clip || !(doing.clip->head->fights || cat->after))
        return most;
    most = kAtOnce < most ? kAtOnce : most;
    const CatCall *call = call_of(cat, doing.clip->head->name.text, CALL_AT);
    int64_t due = call && !(is_same(cat, &doing) && cat->answered) ? time_of(&doing, call->moment) - them->time : 0;
    most = due > 0 && due < most ? due : most;
    due = cat->after ? comes_after(cat) - them->time : 0;
    return due > 0 && due < most ? due : most;
}

// Since when they have been in their clip, or on their way into it.
static int64_t asked_since(const Playing *them) { return them->is_driven ? them->entered.since : them->picked; }

// Out of a clip they were picked for they set off into an attack by way of a clip of every day, in which no time passes: that ends no fight.
static bool is_over(const Playing *them)
{
    const Clip *clip = playing_doing(them).clip;
    return clip && !clip->head->fights && asked_since(them) < them->time;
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
        cat->goes_since = asked_since(them) - llroundf(cat->now.faded * cat->file.head->fades * 1e6f);  // it may be fading already, to be with them at once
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
    play_until(cat, cat->time, them);
    cat->now.faded = fmaxf(faded, goes_to_them(cat));
    cat->now.came = cat->came;
    Moment moment = moment_of(&cat->run, cat->time);
    float rate = moment.clip->head->rate;
    cat->now.doing = (Doing){.clip = moment.clip, .state = cat->file.states[cat->state].name.text, .since = cat->run.since, .from = (float)(cat->run.since - cat->run.began) / 1e6f * rate, .frame = (float)moment.seconds * rate};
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
