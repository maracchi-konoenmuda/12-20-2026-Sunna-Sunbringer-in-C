// The cat of a character, as it lies in a file of its own beside theirs: its figure and clips, and what of what they do has it come. It is as
// tools/extract_character/Cat.cs writes it: ...\characters\NAME.character has ...\cats\NAME.cat. It is laid out as that is (character.h):
//     FileHead, of kind "CAT FILE"
//     CatHead
//     CatCall...
//     CatLeave...
//     all of a character's file, which is the cat's
// Whether there is to be one, the character's own file says: they have one in their own model too (character_has_cat).
#pragma once

#include "character.h"

enum { CAT_VERSION = 1 };

typedef struct CatHead {
    uint32_t calls, leaves;  // how many
    float fades;             // seconds in which it goes once their fight is over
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
    uint32_t does;               // which clip of its own it goes into,
    float into;                  // and so many seconds into it
} CatCall;

// Where one of its clips is left for another, as in its controller in the game.
typedef struct CatLeave {
    uint32_t from;
    float at;     // seconds into it
    uint32_t to;  // goes from its beginning,
    float blend;  // and is mixed over so many seconds
} CatLeave;

typedef struct CatFile {
    void *file;      // null if there is none
    char path[260];  // where it is, or should be; empty if it can be nowhere
    bool missing;    // there is none
    const CatHead *head;
    const CatCall *calls;
    const CatLeave *leaves;
    Character character;
} CatFile;

// Of the character of that file. False if there is none, or it cannot be used, and why.
bool cat_file_load(const char *character_file, CatFile *cat, Reason *why);
void cat_file_free(CatFile *cat);
