// Where a character's bones are, and with them all that hangs on them.
#pragma once

#include "character.h"

// Where each bone is on the stage, in the pose the character was built in. places has room for all bones.
void pose_built(const Character *character, Matrix *places);

// The smallest box that holds all that is shown of the character. False if that is nothing.
bool pose_box(const Character *character, const Matrix *places, Vector *low, Vector *high);
