// The effects of somebody's clips, or of the cat's: which have begun, when and where, and how they are at any time that can be looked back at.
//
// What hangs on a bone and goes with it is seen as much as they are, and gone with them. But what it has let go on the stage, such as smoke, ends there by itself.
//
// They go by what is done alone (Acts), and are told of it as time passes. What is kept is only that; every picture of an effect is
// worked out from its beginning, in steps that lie at the same times whatever the rate of pictures (particles.h). So an effect looks the same
// live, looked back at, paused and at any rate; and whoever goes back does not undo anything.
#pragma once

#include "particles.h"
#include "playing.h"

#include <stdio.h>

enum { EFFECT_STEP = 16000 };               // microseconds
enum { MOST_BEGUN = 2048, MOST_AT_ONCE = 32 };

// What somebody does, and where they are.
typedef struct Acts {
    int64_t time;
    const Character *character;
    Doing doing;           // without a clip: they are not there
    Spot spot;
    const Matrix *places;  // of their bones, on the stage; null while no effect asks for them
    const float *parts;    // of each of their parts, how much of it is seen; null where none is that is drawn as an effect is
    uint32_t came;         // another number: they are at another place at once. What has begun stays behind. 0 for who never does that
    float seen;            // how much of them, from 0 to 1, and with them of what hangs on their bones
} Acts;

typedef struct Begun {
    uint32_t beginning;  // of the file's
    uint32_t number;     // from the first on, for what is drawn by lot
    int64_t at, let_go;  // in their time
    int64_t left;        // since then it stays behind, where it was at the last step
    int64_t since;       // when they went into the clip that has it (Doing)
    bool of_shot;        // that clip has the game's camera,
    int64_t left_shot;   // and since then they do something that the game never has after it; or for what goes with that camera, something it has not looked at all along
    Matrix from;         // where they were, as far as it goes by that
} Begun;

typedef struct Past {
    int64_t noted;       // up to that time all is known; -1 for none yet
    const Character *character;  // what they did then: their outfit,
    const Clip *clip;            // the clip, and the state if they were driven,
    const char *state;
    int64_t since;               // since when, and from which frame of it on
    float from;
    uint32_t came;
    Spot *spots;         // where they stood at each step, in a ring,
    Matrix *hung;        // and where each of the bones was on which any of their effects hangs
    Begun *begun;        // in a ring
    uint32_t count;      // of all that ever began
} Past;

typedef struct Shown {  // one that is seen, or was a moment ago
    uint32_t number;
    Played steps;   // as it was at the last of its steps; without an effect it is free
    Played now;     // and is in what is seen
    bool seen;
} Shown;

typedef struct Hanger {  // a bone on which any of them hangs
    const char *name;
    uint32_t number;    // among those of whose; NO_BONE if they have none of that name in this outfit
} Hanger;

typedef struct Effects {
    EffectsFile file;  // without a file if there are none
    bool lent;         // it is that of others
    Name figure;       // whose clips they go with: the file can have those of others who are on the stage with them
    Reason why_not;    // if there are some that cannot be used
    bool off;          // the owner wants to see none
    Hanger *bones;
    uint32_t bone_count;
    const Character *whose;  // they are in the outfit that these numbers are of,
    Pose pose;               // and this is how they were when they were last asked where their bones are
    uint32_t *hangs;   // and which of these each beginning has; NO_BONE for none
    Past past;
    Shown shown[MOST_AT_ONCE];
    const Worn *worn;  // which was seen last; null for none,
    float worn_shows;  // and how much of it
} Effects;

// Of that character, whose file it is; they can hang on the bones. That there are none is no fault; if they cannot be used that is told in why_not.
void effects_create(const char *character_file, const Character *character, Effects *effects);

// Of another figure that has them in the same file, which has to stay for as long.
void effects_create_beside(const Effects *first, const Character *character, Effects *effects);
void effects_free(Effects *effects);
bool effects_can_be_seen(const Effects *effects);  // there are some, and they can be used

// So much time passes for them, as with playing_wait, and what they begin is noted.
void effects_wait(Effects *effects, Playing *playing, int64_t microseconds);

// The same for whoever has their time from somebody else: they are to be told what is done at the times that effects_due_in asks for, at least. It
// says how long they may go on, of so many microseconds, before that.
int64_t effects_due_in(const Effects *effects, int64_t most);
void effects_note(Effects *effects, const Acts *acts);

Acts effects_acts(const Playing *playing, const Pose *pose);  // what somebody does who is so then; null if it does not matter where their bones are

// Adds what is to be seen of them, looked at from there, as they were while they did this. What a shot has behind them is so many times as large as the game has it.
void effects_show(Effects *effects, const Acts *acts, const Eye *eye, float larger, EffectsSeen *seen);

// Whether there are any, each that was seen last, what they wear of that kind, and what is left out of them: "name: value" on each line.
void effects_report(const Effects *effects, FILE *out);
void effects_report_whether(const Effects *effects, const char *called, FILE *out);  // only whether there are any, on a line of that name
void effects_report_shown(const Effects *effects, const char *called, FILE *out);  // only each that was seen last, by that name
