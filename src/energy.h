// What somebody's special attacks cost in a fight, as the game counts it: how much of it they have, what brings more of it and takes it away, and which special attack that makes the key ask for.
// The game has its own name for it with each of them, and forms share one. The numbers are the game's (EnergyHead in character.h). There is no enemy here: each hit lands.
#pragma once

#include "character.h"

typedef struct Energy {
    int64_t has;    // in hundred-millionths, so that nothing is lost however short the steps are
    int64_t next;   // for so many microseconds more they have nothing at once as a fight begins
    uint32_t open;  // to whom the second EX special attack is open (EnergyChange),
    int64_t shuts;  // and in how many microseconds it no longer is; 0 if it stays so
} Energy;

static inline bool energy_is_known(const Character *character) { return character->energy && character->energy->most > 0; }

float energy_of(const Energy *energy);  // as the game counts it

// A fight begins: what they have then at once.
void energy_begin(const Character *character, Energy *energy);

// So many microseconds pass. More of it comes back in a fight alone.
void energy_wait(const Character *character, bool in_fight, int64_t microseconds, Energy *energy);

// They went from the one moment of a driven clip, in seconds, up to the other in its first round.
void energy_pass(const Character *character, uint32_t driven, float from, float to, Energy *energy);

// Which PRESS_WHICHEVER_SPECIAL is now: the special attack, or the first or the second EX special attack.
Press energy_asks(const Character *character, const Energy *energy);
