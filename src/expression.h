// An expression laid over whatever the body does: of the pose it changes only what it moves itself. It comes and goes softly, and while
// it is there the character blinks when their clip has them blink, as that expression blinks. One may have a clip to come by and one to go by
// (character.h, "then"): the shapes that such a clip moves are as it has them for as long as it lasts. Coming, they are then as the expression has
// them. Going, they give way to what comes next only as that clip ends, and all else of the face takes as long. Their face goes by that clip whenever it
// is seen just as the clip begins, whoever has it so, and something else is to come; neither clip is gone through where it would only lead back to the
// same face.
#pragma once

#include "pose.h"

typedef struct Expression {
    const Clip *clip;  // null for the face the clip gives them
    const Clip *comes_by;  // the clip that it comes by, if it has one
    const Clip *goes_by;   // and the one by which what was there before leaves
    int64_t since;     // it was chosen, in microseconds
    Pose worn, shut;   // what it makes of them now, and with their eyes shut by a blink
    Pose before;       // what there was of the one before when this was chosen
    float *share, *share_before;  // how much of it there is: for each bone, and then for each shape
} Expression;

bool expression_create(const Character *character, Expression *expression);  // false if there is no memory for it
void expression_free(Expression *expression);

// At that time, when their clip has them so, without it; null takes it off. A clip that does not go round takes itself off at its end: whoever passes the time sees to that.
void expression_choose(const Character *character, const Clip *clip, int64_t time, const Pose *pose, Expression *expression);
// It is there since that time as if there had been none before; null for none.
void expression_begin(const Character *character, const Clip *clip, int64_t since, Expression *expression);
int64_t expression_ends(const Expression *expression);  // INT64_MAX if it does not by itself

// Lays it over a pose as it is at that time, which is not before it was chosen.
void expression_lay(const Character *character, int64_t time, Expression *expression, Pose *pose);
