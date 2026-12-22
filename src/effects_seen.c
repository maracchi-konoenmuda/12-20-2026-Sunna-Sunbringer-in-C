#include "effects_seen.h"

#include <stdlib.h>

// Makes a list longer until so many fit in. False if there is no memory for it: then it is as it was.
static bool lengthen(void **list, size_t *room, size_t needed, size_t size)
{
    if (needed <= *room)
        return true;
    size_t wanted = needed + needed / 2 + 64;
    void *longer = realloc(*list, wanted * size);
    if (!longer)
        return false;
    *list = longer;
    *room = wanted;
    return true;
}

bool seen_make_room(EffectsSeen *seen, size_t corners, size_t indices)
{
    return lengthen((void **)&seen->corners, &seen->corner_room, seen->corner_count + corners, sizeof *seen->corners) &&
           lengthen((void **)&seen->indices, &seen->index_room, seen->index_count + indices, sizeof *seen->indices);
}

bool seen_add_piece(EffectsSeen *seen, Piece piece)
{
    if (!piece.count)
        return true;
    if (!lengthen((void **)&seen->pieces, &seen->piece_room, seen->piece_count + 1, sizeof *seen->pieces))
        return false;
    seen->pieces[seen->piece_count++] = piece;
    return true;
}

static bool comes_before(const Piece *a, const Piece *b)
{
    if (a->order != b->order)
        return a->order < b->order;
    if (a->queue != b->queue)
        return a->queue < b->queue;
    return a->away > b->away;
}

void seen_put_in_order(EffectsSeen *seen)
{
    for (size_t i = 1; i < seen->piece_count; i++) {  // what is alike in all that stays as it was added
        Piece piece = seen->pieces[i];
        size_t k = i;
        for (; k && comes_before(&piece, &seen->pieces[k - 1]); k--)
            seen->pieces[k] = seen->pieces[k - 1];
        seen->pieces[k] = piece;
    }
}

void seen_free(EffectsSeen *seen)
{
    free(seen->corners);
    free(seen->indices);
    free(seen->pieces);
    *seen = (EffectsSeen){};
}
