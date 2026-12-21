// Drives somebody over the stage by their own clips, as a game does: they set off, go, stop and turn the way they are asked to, seen from
// above. Which clip may follow which, at which pose, into which and over how long is in their data (character.h, Crossing), as the
// game's controller has it; and as the game does, the clip they leave plays on and is mixed into the next for that long. Only what was seen
// as they were first asked, in the midst of something else, is left over, and goes away in a moment.
//
// The way a clip goes and turns them is taken off its poses and added up in a place on the stage instead, as the game does it. It all goes
// by how much time has passed, in whatever portions; the caller passes steps of one length, so that it is the same at any rate of
// pictures. All that is worked out from one step to the next is in DrivingState, one piece of memory without pointers: copied, it is a
// moment that can be gone on from again.
#pragma once

#include "feet.h"
#include "swing.h"

// Somewhere on the stage, and which way they face there: in radians from the front, seen from above to the right.
typedef struct Spot {
    float x, z, turned;
} Spot;

// Which way somebody is asked to go, and how fast.
typedef struct Asked {
    bool goes;  // or else to stop
    float way;  // as Spot has it
    Pace pace;
} Asked;

// How far a bone is from where the clip has it: a turn is an axis as long as its angle.
typedef struct Apart {
    Vector position, turn, scale;
} Apart;

typedef struct LeftOver {
    Apart by, changing;  // and how fast that was changing, to the second
} LeftOver;

// One of the clips that a pose which is held was mixed from: so far into it, and so much of it against what had been mixed before it.
typedef struct Mixed {
    uint32_t clip;
    float seconds, share;
} Mixed;

enum { MOST_MIXED = 4 };

typedef struct DrivingState {
    Asked asked;
    float let_go;     // seconds since they were no longer asked to go
    uint32_t now;     // which of the driven clips they are in,
    float seconds;    // and how far into it
    int64_t round;    // how many times it has begun
    Spot spot;
    Vector carried;   // how fast their hips go meanwhile, as they turn about a foot, in metres to the second
    float turning;    // how fast they come round by what is asked, in radians to the second
    uint32_t wish;    // of the crossing they have chosen; 0 for none
    uint32_t crossing;  // which one, of all
    float due;        // the moment of the clip they are in at which they take it, counted on into its next round
    float since;      // seconds since the last crossing
    // The clip they left there, which plays on and is mixed into the one they are in for so many seconds:
    float blend;
    int32_t from;         // which, or -1 if they were still mixing two then: then it is how they were, held
    float from_seconds;   // how far into it they are
    Mixed mixed[MOST_MIXED];  // what is held then, for what only another outfit has; the earliest first
    uint32_t mixed_count;
    float passing;    // seconds since they were first asked, in the midst of something else: what is left over of that goes away
    Feet feet;
    // Of each bone what is left over; then two numbers for each shape. Then how they were as they left the last clip: of each bone, and how
    // much of each shape; and the bones that are kept so while the clip they left plays on.
    LeftOver left[];
} DrivingState;

// What is the same all the time.
typedef struct Driving {
    Character character;  // a copy; what it points to is the character's own
    struct Gait *gaits;   // what is known of each driven clip
    float speeds[PACES];  // metres a second
    Pose now, before, here, there, leaving;  // to work with
} Driving;

bool driving_create(const Character *character, Driving *driving);  // false if there is no memory for it
void driving_free(Driving *driving);
size_t driving_state_size(const Character *character);  // in bytes
bool driving_can(const Character *character);           // whether they can be driven at all

// Begins, at that spot: they are in that pose, and were in the other so many seconds ago, both neither turned nor moved.
void driving_begin(Driving *driving, Spot spot, const Pose *now, const Pose *near, float apart, DrivingState *state);

void driving_ask(DrivingState *state, Asked asked);

// In how many seconds they are to go over into another clip, as things are now. Whoever lets something swing on them lets go of it before,
// and takes it up after.
float driving_due_in(const Driving *driving, DrivingState *state);
void driving_cross(Driving *driving, const Swing *swing, const Pose *seen, DrivingState *state);

// So much time passes: no more than one step, nor than there is until they are to go over.
void driving_pass(Driving *driving, float seconds, DrivingState *state);

// Whether they are getting somewhere, or are asked to: not while they only play out how they came to stand.
bool driving_goes(const Driving *driving, const DrivingState *state);

// Has the state be as the other is, of which nothing is known that is of each bone: what was held is mixed anew by the clips, and what is left over stays as
// it is here.
void driving_recall(Driving *driving, const DrivingState *other, DrivingState *state);

// Whether they only stand, nothing is asked, and nothing is left over.
bool driving_is_over(const Driving *driving, const DrivingState *state);

// Whether something is still left over of what was seen as they were first asked, or was so many seconds ago.
bool driving_is_passing(const DrivingState *state, float ago);

// The same moment of being driven, in another outfit: which clips they are driven by is the same in all (character.c sees to that). If
// they were driven there from the first, all that is left over is known already, and stays; or else only what the first outfit has not stays as it is.
void driving_dress(Driving *driving, const Alike *alike, const DrivingState *from, bool from_the_first, DrivingState *to);

const Clip *driving_clip(const Driving *driving, const DrivingState *state);
bool driving_has_down(const Driving *driving, const DrivingState *state, int side);  // whether it has their left foot (0) or right (1) down, and they take no step with it
bool driving_is_cut_short(const DrivingState *state);  // whether a pose that is held is mixed into the clip they are in
Moment driving_moment(const Driving *driving, const DrivingState *state);

// How they are on the stage, or were a moment ago, when their feet are where they are now; all of the pose but its places.
void driving_take(Driving *driving, const DrivingState *state, float ago, Pose *pose);
