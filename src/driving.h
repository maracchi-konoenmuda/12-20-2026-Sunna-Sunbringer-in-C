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
    bool holds;  // the key for evading is kept down: then in a fight some clips lead on otherwise, also for who stands
    bool holds_attack;  // and so is the one to attack: some clips are left for others by that alone
} Asked;

// How far a bone is from where the clip has it: a turn is an axis as long as its angle.
typedef struct Apart {
    Vector position, turn, scale;
} Apart;

typedef struct LeftOver {
    Apart by, changing;  // and how fast that was changing, to the second
} LeftOver;

typedef struct DrivingState {
    Asked asked;
    float let_go;     // seconds since they were no longer asked to go
    uint32_t now;     // which of the driven clips they are in,
    float seconds;    // and how far into it
    int64_t round;    // how many times it has begun
    Spot spot;
    float acts;       // the way they have begun to attack or evade, as Spot has it, while they do
    Vector carried;   // how fast their hips go meanwhile, as they turn about a foot, in metres to the second
    float turning;    // how fast they come round by what is asked, in radians to the second
    uint32_t pressed;  // the key that was pressed last and waits to be answered (Press); 0 for none
    uint32_t special;  // which special attack PRESS_WHICHEVER_SPECIAL is as things stand; 0 for the plain one
    uint32_t answers;  // the one that led them into the clip they are in; 0 if none did
    float attack_held;  // seconds since the key to attack was kept down
    float mashes;       // for so many seconds more it counts as pressed just now, if above 0
    uint32_t entered;  // how often they have gone into a clip since they are driven, this one included,
    float from_start;  // and how far into it they were then: seconds
    uint32_t wish;    // of the crossing they have chosen; 0 for none
    uint32_t crossing;  // which one, of all
    float due;        // the moment of the clip they are in at which they take it, counted on into its next round
    float since;      // seconds since the last crossing
    // The clip they left there, which plays on and is mixed into the one they are in for so many seconds:
    float blend;
    int32_t from;         // which, or -1 if they were still mixing two then: then it is how they were, held
    float from_seconds;   // how far into it they are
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
    uint32_t open;        // of each way out a bit, if she to whom it leads is there: whoever drives them says so,
    uint32_t came_after;  // and which lead to her who was there before them
    Pose now, before, here, there, leaving;  // to work with
} Driving;

bool driving_create(const Character *character, Driving *driving);  // false if there is no memory for it
void driving_free(Driving *driving);
size_t driving_state_size(const Character *character);  // in bytes
bool driving_can(const Character *character);           // whether they can be driven at all

// Begins, at that spot: they are in that pose, and were in the other so many seconds ago, both neither turned nor moved. They stand by that
// clip if it is one they are driven by, as in a fight; or else by the first.
void driving_begin(Driving *driving, const Clip *clip, Spot spot, const Pose *now, const Pose *near, float apart, DrivingState *state);
const Clip *driving_stands_by(const Driving *driving, const Clip *clip);  // which of the two that is
const Clip *driving_stands_in_fight(const Driving *driving);  // null if they have no clip for it

// By which crossing they who are asked to go do so as in a fight from now on: at the same pace, and as far into a stride. The game's controller has none for that, as nobody comes
// into a fight there on their feet; so how long it takes is ours. False if they do not go, or there is no such clip.
bool driving_goes_into_fight(const Driving *driving, const DrivingState *state, Crossing *crossing);

// Goes on where somebody else was driven, by clips of their own, those of a fight if the other was in one, and as was asked of them: at that pace, and as far into a stride as they were. False if they
// were not to go on, or there is no clip for it: then nobody is driven.
bool driving_go_on(Driving *driving, const Driving *others, const DrivingState *was, DrivingState *state);

// Has them be driven from there as somebody else was, who went out by a way: in the clip of that state, so many seconds into it. That is how they are to be so many seconds later.
// A key that led them there is answered with it. False if they have no such state.
bool driving_come_in(Driving *driving, const DrivingState *was, const char *state, float start, float later, Press answers, DrivingState *drives);
bool driving_has_state(const Character *character, const char *state);  // of a fight

void driving_ask(DrivingState *state, Asked asked);

// A key was pressed that asks for this. As a trigger of the game's controller it waits until a clip can be left for it; but only the last
// one pressed does.
void driving_press(DrivingState *state, Press press);
void driving_say_special(DrivingState *state, Press press);  // which PRESS_WHICHEVER_SPECIAL is from now on, also if it waits already
bool driving_answers(const Character *character, Press press);  // whether they can do it at all

// In how many seconds they are to go over into another clip, as things are now, and by which crossing. Whoever lets something swing on them lets go
// of it before, and takes it up after.
float driving_due_in(const Driving *driving, DrivingState *state);
const Crossing *driving_crossing(const Driving *driving, const DrivingState *state);
Press driving_answered_by(const Crossing *crossing);  // the key that it answers: pressed, or held; or 0
const WayOut *driving_leads_out(const Driving *driving, const Crossing *crossing);  // null if it leads into another clip of theirs: a way out is not for driving_cross
void driving_cross(Driving *driving, const Crossing *crossing, const Swing *swing, const Pose *seen, DrivingState *state);

// So much time passes: no more than one step, nor than there is until they are to go over.
void driving_pass(Driving *driving, float seconds, DrivingState *state);

// Whether they are getting somewhere, or are asked to: not while they only play out how they came to stand.
bool driving_goes(const Driving *driving, const DrivingState *state);

// Whether they only stand, nothing is asked, and nothing is left over.
bool driving_is_over(const Driving *driving, const DrivingState *state);

const Clip *driving_clip(const Driving *driving, const DrivingState *state);
bool driving_has_down(const Driving *driving, const DrivingState *state, int side);  // whether it has their left foot (0) or right (1) down, and they take no step with it
bool driving_is_cut_short(const DrivingState *state);  // whether a pose that is held is mixed into the clip they are in
Moment driving_moment(const Driving *driving, const DrivingState *state);

// How they are on the stage, or were a moment ago, when their feet are where they are now; all of the pose but its places.
void driving_take(Driving *driving, const DrivingState *state, float ago, Pose *pose);

// Another of their outfits, which is not worn and goes along: it is where the one that is worn is, in the same clip, and as far into it. Which clips they are driven by is the
// same in all of them (character.c sees to that). What is of each bone it has of its own: so it has to be begun, and to cross by the same crossings, at the same times.
void driving_follow(const DrivingState *worn, DrivingState *state);
