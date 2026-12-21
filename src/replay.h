// The time of a character, as the owner has it pass: as fast as it is, slower, or not at all; and where they have got to in looking back.
//
// Either the character is live, and goes on; or the owner looks back, and what is seen is one of the moments recorded. To pause is to look
// back at the last of them. Meanwhile nobody touches what the character is doing, so that they go on from just there.
#pragma once

#include "recording.h"

enum { REPLAY_ONE_ON = 1000000 / 60 };  // microseconds: one picture further than has been seen yet

typedef struct Replay {
    Recording recording;
    bool looking;    // back, or at the moment they were paused at
    bool plays;      // what is looked back at goes on,
    bool backwards;  // that way
    int64_t at;      // what is seen, by the character's time
    int speed;       // which of them: 0 is as fast as it is, and the more the slower
    int64_t owed;    // what has passed for the owner and is too little to have passed for the character yet
} Replay;

bool replay_create(const Character *character, Replay *replay);  // live, at full speed; false if there is no memory for it
void replay_free(Replay *replay);

// So much time has passed for the owner. Gives how much of it passes for the character: none while they are looked back at.
int64_t replay_pass(Replay *replay, int64_t microseconds);
void replay_record(Replay *replay, const Playing *playing, const Pose *pose);  // how they are now that it has passed

void replay_pause(Replay *replay);
// Pauses whatever goes on. Paused, it plays on, or if there is nothing after it, they are live again.
void replay_pause_or_go_on(Replay *replay);
void replay_play_backwards(Replay *replay);  // or pauses that; from the earliest moment it begins at the last again
// Pauses, and goes one moment on or back. Where none is after it, gives how much time is to pass for the character, to be recorded.
int64_t replay_step(Replay *replay, bool on);
void replay_go_to(Replay *replay, float share);  // to the moment nearest to that share of the way from the earliest to the last; and pauses
void replay_go_live(Replay *replay);
void replay_change_speed(Replay *replay, int slower);  // by so many, as far as there are any
void replay_next_speed(Replay *replay);                // after the slowest comes the fastest

const char *replay_speed(const Replay *replay);  // as the owner reads it
float replay_share(const Replay *replay);        // of the way from the earliest moment to the last; 1 while live
int64_t replay_ago(const Replay *replay);        // how long before the last moment

// Has what is kept begin anew, for the same character in another outfit: what was kept is of the one they wore. They are live then, at the speed they
// were. False if there is no memory for it; then nothing is changed.
bool replay_begin_anew(const Character *character, Replay *replay);
