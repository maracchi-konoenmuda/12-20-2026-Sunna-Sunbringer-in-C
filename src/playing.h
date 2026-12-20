// What a character plays: which clip, since when, what follows it, how one passes into the next, and the expression laid over it all.
// Everyone on the stage has their own. It goes by the times at which something was asked for or came to its end, never by how often
// it is looked at, so it is the same at any number of pictures a second. What
// hangs on them swings in steps of its own (swing.h), which go through the passages too.
//
// A clip that does not go round is followed by the one its data names, and without one the character stands again. The middle of a
// gesture goes round: at least once, and until they are let go.
#pragma once

#include "expression.h"
#include "gaze.h"
#include "passage.h"
#include "swing.h"

typedef struct Playing {
    const Character *character;
    int64_t time;     // in microseconds
    const Clip *clip;  // null for nothing: then they are as they were built
    int64_t picked;   // at that time; the passage to it lies between this
    int64_t began;    // and this
    bool held;        // a gesture that is to go on until it is let go
    bool leaves;      // what goes round is left for what follows it once its first round is over
    float facing;     // which way they are turned, in radians from the front, seen from above to the right
    Passage passage;
    Expression expression;
    Gaze gaze;          // whether they look at the camera
    Swing swing;        // what hangs on them,
    SwingState *swung;  // and how it does
    Pose now, near, next, after, seen;  // to work with
} Playing;

bool playing_create(const Character *character, Playing *playing);  // standing, as from the first; false if there is no memory for it
void playing_free(Playing *playing);

void playing_wait(Playing *playing, int64_t microseconds);

// Plays a clip from its beginning; null changes nothing. One that is for the face alone is laid over what they do, or taken off if it
// is the one they wear. A gesture that is held goes on until it is let go.
void playing_pick(Playing *playing, const Clip *clip, bool held);
void playing_let_go(Playing *playing);
void playing_stand(Playing *playing);  // facing the front again; a gesture ends by its own clip first, if it has not yet
void playing_wear(Playing *playing, const Clip *expression);  // null for the face of their clip

// Whether they are to look there, the camera, from now on. Off until they are asked, and whenever they cannot.
void playing_look(Playing *playing, bool on, Vector at);

Moment playing_moment(const Playing *playing);  // during the passage to a clip it is at its beginning
void playing_take(Playing *playing, Pose *pose);  // how they are now
