// What is to be seen of effects in one picture: triangles, and which of them are drawn with what. How any of it came about is not in it.
#pragma once

#include "effects_file.h"

typedef struct Eye {  // who looks: from where, and which ways are ahead, to the right and up for them; each one long
    Vector at, ahead, right, up;
} Eye;

typedef struct SeenCorner {  // all that a program may ask for of one
    Vector place, normal;
    float tangent[4], colour[4];
    float given[8][4];
} SeenCorner;

typedef struct Piece {  // triangles that are drawn together
    uint32_t material;
    uint32_t first, count;  // of the indices
    int32_t order, queue;   // the higher, the later it is drawn,
    float away;             // and of the same order the furthest first
    float shows, seconds;   // how much of its effect, and how long that has gone on
} Piece;

typedef struct EffectsSeen {
    SeenCorner *corners;
    uint32_t *indices;
    Piece *pieces;
    size_t corner_count, index_count, piece_count;
    size_t corner_room, index_room, piece_room;
} EffectsSeen;

// Room for so many more; false if there is no memory for it.
bool seen_make_room(EffectsSeen *seen, size_t corners, size_t indices);
bool seen_add_piece(EffectsSeen *seen, Piece piece);  // nothing if it has no triangles
void seen_put_in_order(EffectsSeen *seen);            // in which they are to be drawn
void seen_free(EffectsSeen *seen);
static inline void seen_forget(EffectsSeen *seen) { seen->corner_count = seen->index_count = seen->piece_count = 0; }  // to begin anew
