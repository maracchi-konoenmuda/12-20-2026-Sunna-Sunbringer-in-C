// Somebody who can be on the stage: all that belongs to one character and to nobody else. What they do and how they swing, their time and
// what is looked back at of it, where the camera finds them, and the second stage, which is theirs too. So there can be more than one.
#pragma once

#include "backdrop.h"
#include "framing.h"
#include "game_data.h"
#include "outside.h"
#include "playing.h"
#include "replay.h"

typedef struct Somebody {
    GameData game_data;   // where they come from, or why they do not
    Character character;  // without bones if nobody is there
    Playing playing;      // what they do
    Replay replay;        // how their time passes, and what is looked back at
    const Playing *seen;  // what they do in what is seen: that above, or what they did then
    Pose pose;            // how they are in what is seen; without places if nobody is there
    Frames frames;        // how each view has them
    Outside outside;      // of them the camera stays
    Backdrop backdrop;    // without a file if there is none
    Reason no_backdrop;   // why, if there is one that cannot be used
} Somebody;

// With the game data of that folder, and of it that character, as game_data_find has it. False if nobody comes of it; game_data then says why. They
// stay where they are from then on.
bool somebody_create(const char *assets, const char *character, Somebody *them);
void somebody_free(Somebody *them);                          // all but their game data
void somebody_refuse(Somebody *them, const char *why);       // the same, and that says why

static inline bool somebody_is_there(const Somebody *them) { return them->pose.places; }
