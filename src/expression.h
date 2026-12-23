// An expression laid over whatever the body does: of the pose it changes only what it moves itself. It comes and goes softly, and while
// it is there the character blinks when their clip has them blink, as that expression blinks.
#pragma once

#include "pose.h"

typedef struct Expression {
    const Clip *clip;  // null for the face the clip gives them
    int64_t since;     // it was chosen, in microseconds
    Pose worn, shut;   // what it makes of them now, and with their eyes shut by a blink
    Pose before;       // what there was of the one before when this was chosen
    float *share, *share_before;  // how much of it there is: for each bone, and then for each shape
} Expression;

bool expression_create(const Character *character, Expression *expression);  // false if there is no memory for it
void expression_free(Expression *expression);

// At that time, when a blink of their clip has their eyes shut so far; null takes it off. A clip that does not go round takes itself off at its end: whoever passes the time sees to that.
void expression_choose(const Character *character, const Clip *clip, int64_t time, float blink, Expression *expression);
// It is there since that time as if there had been none before; null for none.
void expression_begin(const Character *character, const Clip *clip, int64_t since, Expression *expression);
int64_t expression_ends(const Expression *expression);  // INT64_MAX if it does not by itself

// Lays it over a pose as it is at that time, which is not before it was chosen.
void expression_lay(const Character *character, int64_t time, Expression *expression, Pose *pose);
