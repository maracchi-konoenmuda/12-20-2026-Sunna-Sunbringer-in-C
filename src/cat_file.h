// The cat of a character, as it lies in a file of its own beside theirs: its figure and clips, what of what they do has it come, and how it goes along with
// them. It is as tools/extract_character/Cat.cs writes it: ...\characters\NAME.character has ...\cats\NAME.cat. It is laid out as that is (character.h):
//     FileHead, of kind "CAT FILE"
//     CatHead
//     CatCall...
//     CatState...
//     CatWay...
//     Name... the states in which they move
//     all of a character's file, which is the cat's
// Whether there is to be one, the character's own file says: they have one in their own model too (character_has_cat).
#pragma once

#include "character.h"

enum { CAT_VERSION = 2, CAT_BENDS = 4 };

// What it gives at each of these places, evenly in between, and beyond the first and the last the same as there. Those not needed repeat the last.
typedef struct CatCurve {
    float at[CAT_BENDS], gives[CAT_BENDS];
} CatCurve;

// How it goes along with them. Times are seconds, lengths metres, angles radians, and how far it is from them is told from middle to middle.
typedef struct CatFollows {
    // What the game has. It follows them in one of three ways, and that is changed once this has been so for so long:
    float aside_after;   // they move: it goes along beside them
    float around_after;  // it has got nearer than that: it wanders about them
    float around_from;   // further than that it goes to them
    // Going to them, it runs from so far on until it is nearer. Nearer than so far it stands until it is further. Else it walks, from so far on and up to so far.
    float runs_from, stands_to, walks_from, walks_to;
    float up_to;  // and goes no nearer
    // Beside them it runs from so far on, or else walks. Which way, these two say: how much of it is away from them to its side, by how far it is to that side,
    // and how much is the way they face, by how far it is ahead of them.
    float aside_runs_from;
    CatCurve sidewards, onwards;
    // About them it walks for some time between these, to a place between so near and so far, no further round from ahead of them than so much; then it waits.
    float around_least, around_most, around_to;
    float walks_least, walks_most, waits_least, waits_most;
    // So far away for so long, it is with them at once, and that not again for so long.
    float too_far, too_far_for, not_again_for;
    float right, ahead;  // where it is with them then, as they face
    float fades;         // and so long before that it goes from where it was
    // What the game does not say.
    float quickly, at_most;  // how quickly it comes round to where it is to go: the share of the way to a second, and no faster than this
    float clear;             // so far it keeps from them,
    float looks_ahead;       // where it will be up to so much later,
    float aside_at_most;     // and gives way no faster than so many metres to a second
} CatFollows;

typedef struct CatHead {
    uint32_t calls, states, ways, moves;  // how many
    float fades;                          // seconds in which it goes once their fight is over
    uint32_t body;                        // the bone that is in the middle of it: that is what keeps clear of them
    CatFollows follows;                   // for one that has a way into walking or running
} CatHead;

typedef enum CallWhen {
    CALL_AT = 0,     // that frame of the clip
    CALL_AFTER = 1,  // so many seconds after the clip, if none is there by then
} CallWhen;

// What has it come: one that is there already is there anew.
typedef struct CatCall {
    Words clip;                  // of theirs
    uint32_t when;               // one of CallWhen,
    float moment;                // and that frame, or so many seconds
    float unseen_from;           // one that is there already is not seen from that frame of the clip on until it comes
    float right, ahead, turned;  // where it is then, as they face: metres, and radians to the right
    uint32_t state;              // which one of its own it goes into,
    float into;                  // and so many seconds into its clip
} CatCall;

// One of its controller in the game.
typedef struct CatState {
    Name name;
    uint32_t clip;
} CatState;

typedef enum WayWhen {
    WAY_AT = 0,       // it is so many seconds into the clip
    WAY_WALKS = 1,    // it is to walk
    WAY_RUNS = 2,
    WAY_STANDS = 3,
    WAY_TOO_FAR = 4,  // it is to be with them at once
} WayWhen;

// Where one of them is left for another, as in that controller. The first that can be taken is.
typedef struct CatWay {
    uint32_t from, to;
    uint32_t when;     // one of WayWhen
    float at;          // for WAY_AT
    float into;        // so many seconds into the next clip,
    uint32_t in_step;  // or as far into it as into this one, by share
    float blend;       // mixed over so many seconds
    uint32_t with;     // from then on it is with them, wherever it was
} CatWay;

typedef struct CatFile {
    void *file;      // null if there is none
    char path[260];  // where it is, or should be; empty if it can be nowhere
    bool missing;    // there is none
    const CatHead *head;
    const CatCall *calls;
    const CatState *states;
    const CatWay *ways;
    const Name *moves;  // states of their controller
    bool can_follow;
    Character character;
} CatFile;

// Of the character of that file. False if there is none, or it cannot be used, and why.
bool cat_file_load(const char *character_file, CatFile *cat, Reason *why);
void cat_file_free(CatFile *cat);
