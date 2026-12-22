// Somebody who can be on the stage: all that belongs to one character and to nobody else. What they do and how they swing, their time and
// what is looked back at of it, where the camera finds them, and the second stage, which is theirs too. So there can be more than one.
//
// They have outfits, and wear one of them. Each is loaded from the first, with all it takes to be worn (docs/outfits.md); to change into it
// is to go on in it with what they do.
//
// They may have other forms too (docs/forms.md). Each is a character by herself, with a skeleton, clips and outfits of her own, and is loaded from the first as well. But who is not
// there does nothing: she comes where they are as they change into her.
#pragma once

#include "backdrop.h"
#include "framing.h"
#include "game_data.h"
#include "outside.h"
#include "playing.h"
#include "replay.h"

typedef struct Form Form;

// Them in one outfit.
typedef struct Outfit {
    const Form *form;     // whose it is
    Name name;            // as its file has it; of one that cannot be worn, as that is called
    const char *file;     // where it comes from
    Reason why_not;       // it cannot be worn; empty if it can
    Character character;  // without bones if nobody is there
    Playing playing;      // what they do; an outfit they do not wear goes along
    Pose pose;            // how they are in what is seen; without places if nobody is there
    Frames frames;        // how each view has them
    Outside outside;      // of them the camera stays
} Outfit;

static inline bool outfit_can_be_worn(const Outfit *outfit) { return !*outfit->why_not.text; }

// One of the characters they can be. If she cannot be used, her default outfit says why, and is all she has.
typedef struct Form {
    Name name;            // as her file has it; of one that cannot be used, as that is called
    Outfit *outfits;      // of all of theirs those that are hers, the default one first
    int outfit_count;
    char outfit_files[MOST_OUTFITS][LONGEST_FILE];
} Form;

enum { MOST_WORN = MOST_FORMS * (1 + MOST_OUTFITS) };  // each form in each of her outfits

typedef struct Somebody {
    GameData game_data;   // where they come from, or why they do not
    char form_files[MOST_FORMS - 1][LONGEST_FILE];
    Form forms[MOST_FORMS];    // their own first
    int form_count;
    Outfit outfits[MOST_WORN];  // of all forms, one after the other
    int outfit_count;
    Reason left_out;      // which more there are, and why they are not here; empty if there are none
    Outfit *worn;         // now, whatever is looked back at; and by it, which form they are
    Outfit *shown;        // in what is seen: that which they wear, or wore then
    Replay replay;        // how their time passes, and what is looked back at
    const Playing *seen;  // what they do in it, or did then
    Backdrop backdrop;    // without a file if there is none
    Reason no_backdrop;   // why, if there is one that cannot be used
} Somebody;

// With the game data of that folder, and of it that character, as game_data_find has it. False if nobody comes of it; game_data then says why. They
// stay where they are from then on. An outfit that cannot be worn, or a form's default one, says why itself, and they are there without it.
bool somebody_create(const char *assets, const char *character, Somebody *them);
void somebody_free(Somebody *them);                          // all but their game data
void somebody_refuse(Somebody *them, const char *why);       // the same, and that says why

static inline bool somebody_is_there(const Somebody *them) { return them->worn && them->worn->pose.places; }

static inline const char *somebody_name(const Somebody *them) { return them->forms[0].name.text; }  // whichever form they are

// Of the form that they are:
Outfit *somebody_next_outfit(Somebody *them);                // the next that can be worn; that which they wear if there is no other
Outfit *somebody_outfit_named(Somebody *them, const char *name);  // null if there is none

// The next form, or the one of that name, in the outfit that is called as the one they wear, or if she has none of that name in her default one.
Outfit *somebody_next_form(Somebody *them);                  // the one they wear if there is no other
Outfit *somebody_form_named(Somebody *them, const char *name);    // null if there is none

// Has them wear it and go on with what they do. If it is another form's, she comes instead, just where they are. They are to be live.
void somebody_wear(Somebody *them, Outfit *outfit);

// Has them be seen as they are, or as they were at the moment that is looked back at, in the outfit they wore then.
void somebody_show(Somebody *them);
