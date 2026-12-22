// The effects of somebody's clips: which have begun, when and where, and how they are at any time that can be looked back at.
//
// They go by what is done alone (playing_doing), and are told of it as time passes. What is kept is only that; every picture of an effect is
// worked out from its beginning, in steps that lie at the same times whatever the rate of pictures (particles.h). So an effect looks the same
// live, looked back at, paused and at any rate; and whoever goes back does not undo anything.
#pragma once

#include "particles.h"
#include "playing.h"

#include <stdio.h>

enum { EFFECT_STEP = 16000 };               // microseconds
enum { MOST_BEGUN = 2048, MOST_AT_ONCE = 32 };

typedef struct Begun {
    uint32_t beginning;  // of the file's
    uint32_t number;     // from the first on, for what is drawn by lot
    int64_t at, let_go;  // in their time
    Spot spot;           // where they stood
} Begun;

typedef struct Past {
    int64_t noted;       // up to that time all is known; -1 for none yet
    const Character *character;  // what they did then: their outfit,
    const Clip *clip;            // the clip,
    int64_t since;               // since when, and from which frame of it on
    float from;
    Spot *spots;         // where they stood at each step, in a ring
    Begun *begun;        // in a ring
    uint32_t count;      // of all that ever began
} Past;

typedef struct Shown {  // one that is seen, or was a moment ago
    uint32_t number;
    Played steps;   // as it was at the last of its steps; without an effect it is free
    Played now;     // and is in what is seen
    bool seen;
} Shown;

typedef struct Effects {
    EffectsFile file;  // without a file if there are none
    Name figure;       // whose clips they go with: the file can have those of others who are on the stage with them
    Reason why_not;    // if there are some that cannot be used
    bool off;          // the owner wants to see none
    Past past;
    Shown shown[MOST_AT_ONCE];
    EffectsSeen seen;
} Effects;

// Of the character of that file, who is called so. That there are none is no fault; if they cannot be used that is told in why_not.
void effects_create(const char *character_file, const char *figure, Effects *effects);
void effects_free(Effects *effects);
bool effects_can_be_seen(const Effects *effects);  // there are some, and they can be used

// So much time passes for them, as with playing_wait, and what they begin is noted.
void effects_wait(Effects *effects, Playing *playing, int64_t microseconds);

// What is to be seen of them, looked at from there, as they were at that time while they did this.
const EffectsSeen *effects_show(Effects *effects, const Playing *playing, int64_t time, const Eye *eye);

// Whether there are any, each that was seen last, and what is left out of them: "name: value" on each line.
void effects_report(const Effects *effects, FILE *out);
