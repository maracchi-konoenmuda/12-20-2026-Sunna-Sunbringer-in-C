// What a character plays: which clip, since when, what follows it, how one passes into the next, and the expression laid over it all.
// Everyone on the stage has their own. It goes by the times at which something was asked for or came to its end, never by how often
// it is looked at, so it is the same at any number of pictures a second. What
// hangs on them swings in steps of its own (swing.h), which go through the passages too.
//
// A clip that does not go round is followed by the one its data names, and without one the character stands again. The middle of a
// gesture goes round: at least once, and until they are let go.
#pragma once

#include "driving.h"
#include "expression.h"
#include "gaze.h"
#include "passage.h"
#include "swing.h"

// A clip they left for another: at which moment of it, and if they were still in the passage to it, so many seconds into that, of so many.
typedef struct Left {
    Moment moment;
    float into, passage;  // both 0 if they were not
    bool driven;          // they were driven by it: was_driven says how
} Left;

enum { MOST_LEFT = 8 };

typedef struct Playing {
    const Character *character;
    int64_t time;     // in microseconds
    const Clip *clip;  // null for nothing: then they are as they were built
    int64_t picked;   // at that time; the passage to it lies between this
    int64_t began;    // and this
    bool held;        // a gesture that is to go on until it is let go
    bool leaves;      // what goes round is left for what follows it once its first round is over
    Spot spot;        // where they stand, and which way they face
    // What another outfit goes by in the midst of a passage, for what only that has: the clips they left, the last first. No more of them count than were cut
    // short, and one.
    Left left[MOST_LEFT];
    alignas(DrivingState) unsigned char was_driven[sizeof(DrivingState)];  // as they left the last clip they were driven by, but for what is of each bone
    Gaze gaze;          // whether they look at the camera,
    Gazed gazed;        // and what that made of them when they were taken last
    bool is_driven;        // instead of all that: then their clip is the one they are driven by,
    Moment driven;         // where they are in it,
    bool down[2];          // and whether it has their left and right foot down and leaves them there;
    bool cut_short;        // whether how they were is mixed into it, held, as one crossing came before the mixing of another was over;
    float under_way;       // from 0 to 1: it grows while that takes them along the ground, and shrinks again,

    // From here on all is what has memory of its own in each outfit: playing_dress copies nothing of it.
    Passage passage;
    Expression expression;
    Swing swing;        // what hangs on them,
    SwingState *swung;  // and how it does
    Driving driving;
    DrivingState *drives;  // and this is how, at the last step of SWING_STEP,
    DrivingState *shown;   // and now
    Pose now, near, next, after, seen;  // to work with
} Playing;

bool playing_create(const Character *character, Playing *playing);  // standing, as from the first; false if there is no memory for it
void playing_free(Playing *playing);

void playing_wait(Playing *playing, int64_t microseconds);

// Has them go that way over the stage, by their own clips, for as long as it is asked: it is asked again whenever it is to be otherwise.
// Asked to stop they come to stand, and stay where they are. Whatever else is picked is played there.
void playing_drive(Playing *playing, Asked asked);

// Plays a clip from its beginning; null changes nothing. One that is for the face alone is laid over what they do, or taken off if it
// is the one they wear. A gesture is held, and goes on until it is let go.
void playing_pick(Playing *playing, const Clip *clip);
void playing_let_go(Playing *playing);
void playing_stand(Playing *playing);  // facing the front again; a gesture ends by its own clip first, if it has not yet
void playing_wear(Playing *playing, const Clip *expression);  // null for the face of their clip

// Whether they are to look there, the camera, from now on. Off until they are asked, and whenever they cannot.
void playing_look(Playing *playing, bool on, Vector at);

Moment playing_moment(const Playing *playing);  // during the passage to a clip it is at its beginning
void playing_take(Playing *playing, Pose *pose);  // how they are now

// Has the second go on with all that the first does, who is the same character in another outfit: at the same moment, in the same place, with the same
// expression. What the first has not is in the midst of a passage as if the second had been worn all along, as far as the clips say, or
// that outfit was worn as the passage began. The two are made already, and the first is not changed by it.
void playing_dress(Playing *from, Playing *to);
