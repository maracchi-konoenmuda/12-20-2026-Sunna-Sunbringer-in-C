#include "following.h"

enum { RUNS, STANDS, WALKS };  // the order in which the rules of going to them are asked

static const float kThere = 0.15f;     // metres from the place it wanders to
static const float kPassesBy = 1.15f;  // times as far as it is to keep from them it aims to pass them by, and so seldom has to give way

static int64_t microseconds(float seconds) { return llroundf(seconds * 1e6f); }

static float give(const CatCurve *curve, float at)
{
    if (at <= curve->at[0])
        return curve->gives[0];
    for (int i = 1; i < CAT_BENDS; i++)
        if (at < curve->at[i])
            return curve->gives[i - 1] + (curve->gives[i] - curve->gives[i - 1]) * (at - curve->at[i - 1]) / (curve->at[i] - curve->at[i - 1]);
    return curve->gives[CAT_BENDS - 1];
}

// The next number between those two, from a row that is always the same.
static float draw(float least, float most, CatFollowing *following)
{
    uint32_t lot = ++following->lots * 0x9E3779B9u;
    lot = (lot ^ lot >> 16) * 0x85EBCA6Bu;
    lot = (lot ^ lot >> 13) * 0xC2B2AE35u;
    return least + (most - least) * (float)((lot ^ lot >> 16) >> 8) / 0x1p24f;
}

static Vector across(Spot from, Spot to) { return (Vector){to.x - from.x, 0, to.z - from.z}; }
static float way_of(Vector to) { return atan2f(to.x, to.z); }

static void change(uint32_t how, CatFollowing *following)
{
    following->how = how;
    following->they_move = following->it_is_near = 0;
    following->gait = RUNS;
    following->wanders = false;
    following->for_now = 0;
}

static void choose(const CatFollows *rules, float apart, bool they_move, int64_t step, CatFollowing *following)
{
    following->they_move = following->how != FOLLOW_ASIDE && they_move ? following->they_move + step : 0;
    following->it_is_near = following->how == FOLLOW_THEM && !they_move && apart < rules->around_from ? following->it_is_near + step : 0;
    if (following->they_move >= microseconds(rules->aside_after) + step)
        change(FOLLOW_ASIDE, following);
    else if (following->how == FOLLOW_ASIDE ? !they_move : following->how == FOLLOW_AROUND && apart >= rules->around_from)
        change(FOLLOW_THEM, following);
    else if (following->it_is_near >= microseconds(rules->around_after) + step)
        change(FOLLOW_AROUND, following);
}

// Each rule holds until it no longer does; then the next is asked.
static Goes go_to(const CatFollows *rules, Vector to, float apart, CatFollowing *following)
{
    for (int i = 0; i < 3; i++) {
        if (following->gait == RUNS ? apart >= rules->runs_from : following->gait == STANDS ? apart < rules->stands_to : apart >= rules->walks_from && apart < rules->walks_to)
            break;
        following->gait = (following->gait + 1) % 3;
    }
    following->stands = following->gait == STANDS;
    return (Goes){.goes = !following->stands && apart > rules->up_to, .runs = following->gait == RUNS, .way = way_of(to)};
}

static Goes go_beside(const CatFollows *rules, Vector to, float apart, Spot them)
{
    Vector from_them = turned(turn_about_up(-them.turned), scaled(to, -1));
    float side = from_them.x > 0 ? 1 : -1;
    Vector way = {side * give(&rules->sidewards, fabsf(from_them.x)), 0, give(&rules->onwards, from_them.z)};
    return (Goes){.goes = true, .runs = apart >= rules->aside_runs_from, .way = way_round(them.turned + (length_of(way) > 1e-3f ? way_of(way) : 0))};
}

// The way to a place, but round them where they stand in between: past them on the side that is nearer.
static float way_round_them(const CatFollows *rules, Spot cat, Spot them, Vector to)
{
    Vector to_them = across(cat, them);
    float way = way_of(to), apart = length_of(to_them), keeps = rules->clear * kPassesBy;
    float off = way_round(way - way_of(to_them)), clears = apart > keeps ? asinf(keeps / apart) : kHalfRound / 2;
    if (fabsf(off) >= clears || along(to, to_them) <= 0 || length_of(to) < apart * cosf(clears))
        return way;
    return way_round(way_of(to_them) + (off > 0 ? clears : -clears));
}

static Goes wander(const CatFollows *rules, Spot cat, Spot them, int64_t step, CatFollowing *following)
{
    following->for_now -= step;
    Vector to = {following->x - cat.x, 0, following->z - cat.z};
    if (following->wanders && (following->for_now <= 0 || length_of(to) < kThere)) {
        following->wanders = false;
        following->for_now = microseconds(draw(rules->waits_least, rules->waits_most, following));
    } else if (!following->wanders && following->for_now <= 0) {
        following->wanders = true;
        following->for_now = microseconds(draw(rules->walks_least, rules->walks_most, following));
        float round = them.turned + draw(-rules->around_to, rules->around_to, following), far = draw(rules->around_least, rules->around_most, following);
        following->x = them.x + far * sinf(round);
        following->z = them.z + far * cosf(round);
        to = (Vector){following->x - cat.x, 0, following->z - cat.z};
    }
    return (Goes){.goes = following->wanders, .way = way_round_them(rules, cat, them, to)};
}

Goes following_step(const CatFollows *rules, Spot cat, Spot them, bool they_move, int64_t step, CatFollowing *following)
{
    Vector to = across(cat, them);
    float apart = length_of(to);
    if (following->far || apart >= rules->too_far) {  // once it has begun, that goes on
        int64_t before = following->far, enough = microseconds(rules->too_far_for);
        following->far += step;
        following->at_once |= before < enough && following->far >= enough;
        if (following->far >= enough + microseconds(rules->not_again_for))
            following->far = 0;
    }
    choose(rules, apart, they_move, step, following);
    return following->how == FOLLOW_THEM ? go_to(rules, to, apart, following)
        : following->how == FOLLOW_ASIDE ? go_beside(rules, to, apart, them)
                                         : wander(rules, cat, them, step, following);
}

int64_t following_at_once_in(const CatFollows *rules, const CatFollowing *following)
{
    int64_t left = microseconds(rules->too_far_for) - following->far;
    return following->at_once ? 0 : following->far && left > 0 ? left : INT64_MAX;
}

float following_turn(const CatFollows *rules, Spot cat, float way, Spot them)
{
    Vector to_them = across(cat, them);
    float turn = way_round(way - cat.turned), faces_them = way_round(way_of(to_them) - cat.turned);
    bool by_them = turn * faces_them > 0 && fabsf(faces_them) < fabsf(turn) && length_of(to_them) < 2 * rules->clear;
    return !by_them ? turn : turn > 0 ? turn - 2 * kHalfRound : turn + 2 * kHalfRound;
}

Vector following_give_way(const CatFollows *rules, Vector body, Vector goes, Spot them, Vector they_go)
{
    Vector from_them = {body.x - them.x, 0, body.z - them.z}, goes_by = from_to(they_go, goes);  // it, as seen by them
    float square = along(goes_by, goes_by);
    float nearest_in = square > 1e-6f ? between(0, -along(from_them, goes_by) / square, rules->looks_ahead) : 0;
    Vector nearest = sum(from_them, scaled(goes_by, nearest_in));
    float by = length_of(nearest), short_of = rules->clear - by;
    if (short_of <= 0)
        return (Vector){};
    // Straight on it would run into them: then it gives way to the side that it is on already, or else to their left.
    Vector out = by > 0.02f ? scaled(nearest, 1 / by) : square > 1e-6f ? scaled((Vector){-goes_by.z, 0, goes_by.x}, 1 / sqrtf(square)) : (Vector){.x = -1};
    return scaled(out, fminf(short_of / fmaxf(nearest_in, 0.1f), rules->aside_at_most));
}
