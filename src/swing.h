// What hangs on a character and is left still by the clip she is in swings, by the game's settings (character.h, Cloth). What a
// clip moves is not touched: a bone swings only if neither it nor anything that hangs from it is keyed there.
//
// It goes on in steps of a length of its own, whatever the rate of pictures. Between two steps it is seen in between, and so one
// step late. All that is worked out from one step to the next is in SwingState, one piece of memory without pointers: copied, it
// is a moment that can be gone on from again, with the clip and the time that belong to it.
//
// Some of it sways by itself as well, for ever: to and fro about where the clip leaves it.
//
// It feels her move by where her bones are on the stage, which is why whoever sets her down elsewhere needs to say no more.
#pragma once

#include "alike.h"
#include "pose.h"

#include <stdio.h>

enum { SWING_STEP = 8000 };  // microseconds

typedef struct SwingPoint {
    Vector at, speed;         // on the stage
    Vector posed;             // where the clip has it
    Quaternion hung;          // how what a whole line hangs on is turned; only of its first point
    Quaternion before, now;   // how its bone is turned as seen from its parent, a step ago and now
} SwingPoint;

typedef struct SwingState {
    int64_t step;             // the last one worked out; it is of the time step * SWING_STEP
    Vector felt_at;           // where the bone was whose movement is felt, and how it was turned
    Quaternion felt_turn;
    SwingPoint points[];      // of all cloths, one after the other
} SwingState;

// What becomes in a clip of the bones that the default outfit has not, where that clip does not key them.
typedef struct OwnMoves {
    bool swings;  // some of it does,
    bool stays;   // and some stays as it was built, though another clip moves it
} OwnMoves;

// What is the same all the time.
typedef struct Swing {
    Character character;   // a copy; what it points to is the character's own
    uint32_t points;       // of all cloths
    bool *loose;           // for each clip, and last for none, whether the bone of each point is left to swing
    OwnMoves *own;         // for each clip what becomes of what only this outfit has
    int32_t *along;        // the point that the bone of each lies along; -1 for none
    struct SwingLine *lines;  // while a step is worked out
} Swing;

bool swing_create(const Character *character, Swing *swing);  // false if there is no memory for it
void swing_free(Swing *swing);
size_t swing_state_size(const Swing *swing);  // in bytes

bool swing_has_any(const Swing *swing, const Clip *clip);  // whether anything swings in that clip

void swing_mark(const Swing *swing, const Clip *clip, bool *bones);  // of all bones those that swing in it, and what hangs from them
OwnMoves swing_own_in(const Swing *swing, const Clip *clip);

// From one clip to another, or over a stretch of time that nobody works out: let go of it as it was seen, and take it up in the pose
// she is in now. It hangs on her just as it did, however suddenly she is elsewhere.
void swing_let_go(const Swing *swing, const Clip *clip, const Pose *seen, SwingState *state);
// The pose is as the clip has it; what sways by itself is then turned in it.
void swing_take_up(const Swing *swing, const Clip *clip, Pose *pose, SwingState *state);

// Has what swings in the one clip and is keyed in the other be in the pose as it was seen, so that a passage can begin there.
void swing_hand_over(const Swing *swing, const Clip *from, const Clip *to, const Pose *seen, Pose *pose);
bool swing_hands_over(const Swing *swing, const Clip *from, const Clip *to, const Alike *alike);  // whether there is any that the other outfit has not
// Marks those bones, of all: what swings in the one clip and is keyed in the other.
void swing_handed_over(const Swing *swing, const Clip *from, const Clip *to, bool *bones);

// Has what is keyed in that clip hang as it does in this pose of it: from there it can come to rest in another.
void swing_recall(const Swing *swing, const Clip *clip, const Pose *pose, SwingState *state);

// Has the pose, as that clip has it, as it is once all that swings there has come to rest from how it hung, and gives its places. The state is to work with, but its step
// tells what sways where it is; so is the other pose.
void swing_rest(const Swing *swing, const Clip *clip, Pose *pose, Pose *work, SwingState *state);

// They go over from one outfit into another, in the same clip and at the same time. What both have hangs on just as it was seen, and goes on as
// fast as it did. What swings only in the other has come to rest from how it hung on them last, and goes along with them.
typedef struct Undressed {  // how they were in the one
    const Alike *alike;
    const Swing *swing;
    const Clip *clip;
    const SwingState *state;
    const Pose *seen;
} Undressed;

// Both poses are as the clip has the other: now, and so many seconds before. The third is to work with.
void swing_dress(const Swing *swing, const Clip *clip, const Undressed *from, const Pose *now, const Pose *before, float apart, Pose *work,
    SwingState *state);

// One step further: she is now in this pose of that clip, as the clip has it.
void swing_step(const Swing *swing, const Clip *clip, Pose *pose, SwingState *state);

// Has what swings hang in the pose as it does at that time, at most a step after the last one worked out.
void swing_show(const Swing *swing, const Clip *clip, const SwingState *state, int64_t time, Pose *pose);

// The bones that have settings to swing by: those that do in that clip, or those that stay as it has them. Then where each line ends.
void swing_report(const Swing *swing, const Clip *clip, const Pose *pose, FILE *out);
