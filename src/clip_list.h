// The list of all a character's clips, down the right edge: in their groups, which open at a click, and narrowed by what is typed.
// A clip is found by any part of its names or of its group's, all the words typed together.
#pragma once

#include "game_data.h"
#include "paper.h"
#include "swing.h"

enum { LONGEST_SEARCH = 60 };  // letters

// A heading, or a clip.
typedef struct ListRow {
    uint32_t group;
    const Clip *clip;  // null for the heading
} ListRow;

typedef struct ClipList {
    const Character *character;
    const Swing *outfits[1 + MOST_OUTFITS];  // what swings in each outfit that the character can wear, for what is to be said of a clip
    int outfit_count;
    bool open;
    bool typing;  // what is typed goes into the search
    char search[LONGEST_SEARCH + 1];
    bool *unfolded;  // of each group
    ListRow *rows;   // those there are now, seen or not
    int row_count, found;  // rows, and clips that the search leaves
    int chosen, under;     // a row: by the keys, and under the mouse; -1 for none
    int scrolled;          // pixels that the rows are moved up by
    const Clip *playing;   // marked as such
    float scale;
    Area area;  // in the window; empty while there is no room or it is not open
    Picture picture;
    unsigned version;  // another whenever the picture is another
    bool changed;      // since it was painted
} ClipList;

bool clip_list_create(const Character *character, ClipList *list);  // false if there is no memory for it
void clip_list_free(ClipList *list);
void clip_list_knows_outfit(ClipList *list, const Swing *outfit);  // one that can be worn, too, by what swings in it

// What is to be known of a clip besides its names: why it cannot be played, or in which outfits a dance is, or that no clip moves what only this outfit has, and what
// becomes of that instead. Often nothing.
void clip_list_about(const ClipList *list, const Clip *clip, Reason *about);

void clip_list_lay_out(ClipList *list, int width, int height, float scale);
void clip_list_open(ClipList *list, bool open);
void clip_list_show(ClipList *list, const Clip *clip);  // opens its group, chooses it and moves it into sight
void clip_list_playing(ClipList *list, const Clip *clip);

void clip_list_type(ClipList *list, uint32_t letter);  // '\b' takes the last one back
void clip_list_search(ClipList *list, const char *search);
void clip_list_move(ClipList *list, int rows);         // the chosen one, down or up
void clip_list_scroll(ClipList *list, float notches);  // of the mouse's wheel, forwards and back
void clip_list_point(ClipList *list, int x, int y);

// A click there, or the key Enter on the chosen row: gives the clip that is picked by it, or null if it only opens a group or begins a search.
const Clip *clip_list_touch(ClipList *list, int x, int y);
const Clip *clip_list_enter(ClipList *list);

Area clip_list_row_area(const ClipList *list, int row);  // in the window; empty while it is out of sight
void clip_list_paint(ClipList *list);                    // anew, if anything looks different from before

// The same list for another outfit of the same character, open, searched and chosen in as it was. False if there is no memory for it; then nothing is
// changed.
bool clip_list_dress(ClipList *list, const Character *character);
