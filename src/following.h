// How the cat goes along with them once it is there and does nothing else: whether it is to walk, run or stand, and which way. It is the part of the
// game's behaviour tree for when there is no enemy (cat_file.h, CatFollows). How that gets it from clip to clip and over the stage, cat.c says.
//
// It is asked at steps of one length, so that it is the same at any number of pictures a second. Where it wanders to is drawn by lot, but from a row of
// numbers that is always the same.
#pragma once

#include "cat_file.h"
#include "driving.h"

typedef enum Follow {
    FOLLOW_THEM = 0,  // it goes to them: so it begins
    FOLLOW_ASIDE,     // beside them, as they move
    FOLLOW_AROUND,    // it wanders about near them
} Follow;

typedef struct CatFollowing {
    uint32_t how;                 // one of Follow
    int64_t they_move, it_is_near;  // for how long now, in microseconds, as long as that is to change it
    uint32_t gait;                // which of the three rules by which it goes to them holds: running, standing, walking
    bool stands;
    bool wanders;                 // to that place, or else it waits there;
    float x, z;
    int64_t for_now;              // and does so for that much longer
    uint32_t lots;                // how many were drawn
    int64_t far;                  // for how long it has been too far away, or since it was; 0 if it is not
    bool at_once;                 // it is to be with them, and is not yet
} CatFollowing;

typedef struct Goes {
    bool goes, runs;
    float way;  // as Spot has it
} Goes;

// A step of so many microseconds later, with the two of them there.
Goes following_step(const CatFollows *rules, Spot cat, Spot them, bool they_move, int64_t step, CatFollowing *following);

// In how long it is to be with them at once: 0 if it is now, INT64_MAX if it is not to be.
int64_t following_at_once_in(const CatFollows *rules, const CatFollowing *following);

// How far it has to come round to go that way, to the right: the short way, but close to them never by way of facing them, or it would turn into them.
float following_turn(const CatFollows *rules, Spot cat, float way, Spot them);

// How fast it has to give way, in metres to the second, so that its body does not come nearer to them than it is to, as both go on now.
Vector following_give_way(const CatFollows *rules, Vector body, Vector goes, Spot them, Vector they_go);
