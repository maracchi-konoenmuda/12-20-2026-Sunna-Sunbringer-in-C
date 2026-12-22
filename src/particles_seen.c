#include "particles.h"

#include <stdlib.h>
#include <string.h>

static const Vector kRight = {1, 0, 0}, kUp = {0, 1, 0}, kAhead = {0, 0, 1};

static float as_light(float seen) { return seen <= 0.04045f ? seen / 12.92f : powf((seen + 0.055f) / 1.055f, 2.4f); }

static Vector or_else(Vector way, Vector other)  // the way at length 1, or another if it has none
{
    float length = length_of(way);
    return length > 1e-6f ? scaled(way, 1 / length) : other;
}

typedef struct Axes {
    Vector right, up, ahead;
} Axes;

static Vector out_of(const Axes *axes, Vector way)
{
    return sum(sum(scaled(axes->right, way.x), scaled(axes->up, way.y)), scaled(axes->ahead, way.z));
}

// ---- One particle as it is now ----

typedef struct Aspect {
    const Particle *one;
    float at;       // of its life, from 0 to 1
    Vector place, going;  // on the stage
    Vector size;
    Tinge colour;
    float picture;  // of its sheet: which, and how far to the next
    float sheet[4]; // where that begins, and how large it is
    float extra[2][4];
} Aspect;

static float number(const Played *played, const Source *source, int which, float at, float lot)
{
    return changing_at(played->effects, &source->numbers[which], at, lot);
}

static void times_colour(Tinge *colour, Tinge by)
{
    for (int i = 0; i < 4; i++)
        colour->part[i] *= by.part[i];
}

static Vector size_of(const Played *played, const Source *source, const Particle *one, float at)
{
    Vector size = one->size;
    float lot = drawn_by_lot(one->seed, LOT_SIZE);
    for (int i = 0; i < 3; i++)
        (&size.x)[i] *= number(played, source, LIFE_SIZE + i, at, lot) * (1 + one->blown_up);
    return size;
}

static Aspect aspect_of(const Played *played, const Source *source, const NodePlace *node, const Particle *one)
{
    Aspect aspect = {.one = one, .at = between(0, one->age / one->lasts, 1), .colour = one->colour};
    aspect.place = source->on_stage ? one->at : out_of_node(node, one->at);
    aspect.going = source->on_stage ? one->moved : way_out_of_node(node, one->moved);
    aspect.size = size_of(played, source, one, aspect.at);
    times_colour(&aspect.colour, tint_at(played->effects, &source->tints[LIFE_COLOUR], aspect.at, drawn_by_lot(one->seed, LOT_TINT)));
    for (int i = 0; source->as_seen && i < 3; i++)
        aspect.colour.part[i] = as_light(aspect.colour.part[i]);

    int many = (int)(source->across * source->down);
    float lot = drawn_by_lot(one->seed, LOT_PICTURE);
    aspect.picture = number(played, source, LIFE_PICTURE, fmodf(aspect.at * source->rounds, 1.0001f), lot) * (float)many;
    int which = (int)(aspect.picture + number(played, source, LIFE_FIRST_PICTURE, 0, lot) * (float)many) % many;
    which = which < 0 ? which + many : which;
    aspect.sheet[2] = 1 / (float)source->across;
    aspect.sheet[3] = 1 / (float)source->down;
    aspect.sheet[0] = (float)(which % (int)source->across) * aspect.sheet[2];
    aspect.sheet[1] = 1 - (float)(which / (int)source->across + 1) * aspect.sheet[3];

    for (uint32_t i = 0; i < 2; i++) {
        if (source->extras[i] == 2) {
            Tinge colour = tint_at(played->effects, &source->tints[LIFE_EXTRA_COLOUR + i], aspect.at, drawn_by_lot(one->seed, LOT_EXTRA + i * 5));
            for (int k = 0; k < 4; k++)
                aspect.extra[i][k] = colour.part[k];
        }
        for (uint32_t k = 0; source->extras[i] == 1 && k < 4; k++)
            aspect.extra[i][k] = number(played, source, LIFE_EXTRA + (int)(i * 4 + k), aspect.at, drawn_by_lot(one->seed, LOT_EXTRA + i * 5 + 1 + k));
    }
    return aspect;
}

// ---- Corners ----

typedef struct Giving {  // numbers for a program, one after the other
    float *next, *end;
} Giving;

static void give(Giving *giving, const float *numbers, uint32_t count)
{
    for (uint32_t i = 0; i < count && giving->next < giving->end; i++)
        *giving->next++ = numbers[i];
}

static void give_lots(Giving *giving, uint32_t seed, uint32_t lot, uint32_t count)
{
    for (uint32_t i = 0; i < count; i++)
        give(giving, &(float){drawn_by_lot(seed, lot + i)}, 1);
}

// The numbers of the streams, which are Unity's. Those it does not know here are 0, so that what comes after them keeps its place.
static void give_streams(const Source *source, const Aspect *aspect, const float *uv, const float *second_uv, uint32_t corner, SeenCorner *to)
{
    static const float kNothing[3];
    const Particle *one = aspect->one;
    Giving giving = {to->given[0], to->given[0] + sizeof to->given / sizeof(float)};
    float speed = length_of(one->moved);
    for (uint32_t i = 0; i < source->streams; i++) {
        uint32_t stream = source->stream[i];
        switch (stream) {
        case 0: case 1: case 2: case 3:  // place, normal, tangent and colour have places of their own
            break;
        case 4:
            give(&giving, (float[]){aspect->sheet[0] + uv[0] * aspect->sheet[2], aspect->sheet[1] + uv[1] * aspect->sheet[3]}, 2);
            break;
        case 5:
            give(&giving, second_uv, 2);
            break;
        case 6: case 7:
            give(&giving, uv, 2);
            break;
        case 8:
            give(&giving, &(float){aspect->picture - floorf(aspect->picture)}, 1);
            break;
        case 9:
            give(&giving, &aspect->picture, 1);
            break;
        case 10:
            give(&giving, &aspect->place.x, 3);
            break;
        case 11:
            give(&giving, &(float){(float)corner}, 1);
            break;
        case 12: case 13: case 14:
            give(&giving, &aspect->size.x, stream - 11);
            break;
        case 15:
            give(&giving, &one->turned.z, 1);
            break;
        case 16:
            give(&giving, &one->turned.x, 3);
            break;
        case 19:
            give(&giving, &one->moved.x, 3);
            break;
        case 20:
            give(&giving, &speed, 1);
            break;
        case 21:
            give(&giving, &aspect->at, 1);
            break;
        case 22:
            give(&giving, &(float){1 / one->lasts}, 1);
            break;
        case 23: case 24: case 25: case 26:
            give_lots(&giving, one->seed, LOT_STAYS, stream - 22);
            break;
        case 27: case 28: case 29: case 30:
            give_lots(&giving, one->seed + (uint32_t)(one->age * 60), LOT_VARIES, stream - 26);
            break;
        case 31: case 32: case 33: case 34:
            give(&giving, aspect->extra[0], stream - 30);
            break;
        case 35: case 36: case 37: case 38:
            give(&giving, aspect->extra[1], stream - 34);
            break;
        case 18: case 41: case 44:
            give(&giving, kNothing, 3);
            break;
        case 40: case 43:
            give(&giving, kNothing, 2);
            break;
        default:
            give(&giving, kNothing, 1);
        }
    }
}

static void put_corner(const Source *source, const Aspect *aspect, const EffectCorner *corner, EffectsSeen *seen)
{
    SeenCorner *to = &seen->corners[seen->corner_count];
    *to = (SeenCorner){.place = corner->place, .normal = corner->normal};
    for (int i = 0; i < 4; i++) {
        to->tangent[i] = corner->tangent[i];
        to->colour[i] = aspect->colour.part[i] * corner->colour[i];
    }
    give_streams(source, aspect, corner->uv[0], corner->uv[1], (uint32_t)seen->corner_count, to);
    seen->corner_count++;
}

static void put_indices(EffectsSeen *seen, const uint32_t *indices, uint32_t count, uint32_t from)
{
    for (uint32_t i = 0; i < count; i++)
        seen->indices[seen->index_count++] = from + indices[i];
}

// ---- As a mesh ----

static Axes facing_along(Vector way, Vector ahead)
{
    Vector to = or_else(way, ahead), side = or_else(cross(kUp, to), kRight);
    return (Axes){side, cross(to, side), to};
}

static Axes mesh_faces(const Source *source, const NodePlace *node, const Eye *eye, const Aspect *aspect)
{
    switch (source->faces) {
    case FACES_VIEW:
        return (Axes){eye->right, eye->up, eye->ahead};
    case FACES_STAGE:
        return (Axes){kRight, kUp, kAhead};
    case FACES_EYE:
        return facing_along(from_to(eye->at, aspect->place), eye->ahead);
    case FACES_WAY:
        return facing_along(aspect->going, eye->ahead);
    default:
        return (Axes){node->axes[0], node->axes[1], node->axes[2]};
    }
}

static bool show_mesh(const Played *played, const Source *source, const NodePlace *node, const Eye *eye, const Aspect *aspect, EffectsSeen *seen)
{
    if (!source->meshes)
        return true;
    const Particle *one = aspect->one;
    uint32_t which = (uint32_t)(drawn_by_lot(one->seed, LOT_MESH) * (float)source->meshes);
    const EffectMesh *mesh = &played->effects->meshes[source->mesh[which]];
    if (!seen_make_room(seen, mesh->head->corners, mesh->head->indices))
        return false;
    Quaternion turn = source->turned_apart ? turned_by(one->turned) : turn_about(scaled(one->axis, one->turned.z));
    Axes faces = mesh_faces(source, node, eye, aspect);
    Vector size = {aspect->size.x * node->scale.x, aspect->size.y * node->scale.y, aspect->size.z * node->scale.z};
    Vector pivot = source->pivot, whole_size = mesh->head->size;  // a place in the mesh, in parts of its size, that lies where the particle is
    uint32_t from = (uint32_t)seen->corner_count;
    for (uint32_t i = 0; i < mesh->head->corners; i++) {
        EffectCorner corner = mesh->corners[i];
        Vector at = {(corner.place.x - pivot.x * whole_size.x) * size.x, (corner.place.y - pivot.y * whole_size.y) * size.y,
            (corner.place.z - pivot.z * whole_size.z) * size.z};
        corner.place = sum(aspect->place, out_of(&faces, turned(turn, at)));
        corner.normal = out_of(&faces, turned(turn, corner.normal));
        Vector tangent = out_of(&faces, turned(turn, (Vector){corner.tangent[0], corner.tangent[1], corner.tangent[2]}));
        corner.tangent[0] = tangent.x;
        corner.tangent[1] = tangent.y;
        corner.tangent[2] = tangent.z;
        put_corner(source, aspect, &corner, seen);
    }
    put_indices(seen, mesh->indices, mesh->head->indices, from);
    return true;
}

// ---- As a sheet with four corners ----

typedef struct Sheet {
    Vector middle, across, high;
    float wide, tall;
    bool upside_down;
} Sheet;

// It reaches from the particle back along the way it came; or ahead, upside down, where its length is below 0.
static Sheet stretched(const Source *source, const NodePlace *node, const Eye *eye, const Aspect *aspect, Sheet sheet)
{
    Vector way = or_else(aspect->going, node->axes[2]);
    float reaches = sheet.tall * source->by_length + length_of(aspect->going) * source->by_speed;
    sheet.across = or_else(cross(from_to(eye->at, aspect->place), way), eye->right);
    sheet.high = way;
    sheet.middle = sum(aspect->place, scaled(way, -reaches / 2));
    sheet.tall = fabsf(reaches);
    sheet.upside_down = reaches < 0;
    return sheet;
}

static void face(const Source *source, const NodePlace *node, const Eye *eye, const Aspect *aspect, Sheet *sheet)
{
    if (source->drawn == DRAWN_LYING) {
        sheet->across = kRight;
        sheet->high = kAhead;
    } else if (source->drawn == DRAWN_UPRIGHT) {
        sheet->across = or_else(over_ground(eye->right), eye->right);
        sheet->high = kUp;
    } else if (source->faces == FACES_STAGE) {
        sheet->across = kRight;
        sheet->high = kUp;
    } else if (source->faces == FACES_NODE) {
        sheet->across = node->axes[0];
        sheet->high = node->axes[1];
    } else if (source->faces == FACES_EYE || source->faces == FACES_WAY) {
        bool at_eye = source->faces == FACES_EYE;
        Vector to = or_else(at_eye ? from_to(eye->at, aspect->place) : aspect->going, eye->ahead);
        sheet->across = or_else(cross(at_eye ? eye->up : kUp, to), eye->right);
        sheet->high = cross(to, sheet->across);
    }
    Vector turns = aspect->one->turned;
    if (source->turned_apart) {
        Axes flat = {sheet->across, sheet->high, cross(sheet->across, sheet->high)};
        Quaternion turn = turned_by((Vector){turns.x, turns.y, 0});
        sheet->across = out_of(&flat, turned(turn, kRight));
        sheet->high = out_of(&flat, turned(turn, kUp));
    }
    float c = cosf(turns.z), s = sinf(turns.z);  // as a clock goes, where it is above 0
    Vector across = sum(scaled(sheet->across, c), scaled(sheet->high, -s));
    sheet->high = sum(scaled(sheet->across, s), scaled(sheet->high, c));
    sheet->across = across;
}

static bool show_sheet(const Source *source, const NodePlace *node, const Eye *eye, const Aspect *aspect, EffectsSeen *seen)
{
    static const uint32_t kTriangles[] = {0, 2, 1, 0, 3, 2};
    if (!seen_make_room(seen, 4, 6))
        return false;
    Sheet sheet = {aspect->place, eye->right, eye->up, aspect->size.x * node->scale.x, aspect->size.y * node->scale.y, false};
    if (source->drawn == DRAWN_STRETCHED)
        sheet = stretched(source, node, eye, aspect, sheet);
    else
        face(source, node, eye, aspect, &sheet);
    Vector normal = cross(sheet.high, sheet.across);  // towards who looks
    Vector middle = sum(sum(sheet.middle, scaled(sheet.across, source->pivot.x * sheet.wide)),
        sum(scaled(sheet.high, source->pivot.y * sheet.tall), scaled(normal, source->pivot.z * aspect->size.z)));
    uint32_t from = (uint32_t)seen->corner_count;
    for (int i = 0; i < 4; i++) {
        float u = i == 1 || i == 2 ? 1 : 0, v = i >= 2 ? 1 : 0;
        EffectCorner corner = {.normal = normal, .tangent = {sheet.across.x, sheet.across.y, sheet.across.z, 1}, .colour = {1, 1, 1, 1}};
        corner.place = sum(middle, sum(scaled(sheet.across, (u - 0.5f) * sheet.wide), scaled(sheet.high, (v - 0.5f) * sheet.tall)));
        corner.uv[0][0] = corner.uv[1][0] = u;
        corner.uv[1][1] = v;
        corner.uv[0][1] = sheet.upside_down ? 1 - v : v;
        put_corner(source, aspect, &corner, seen);
    }
    put_indices(seen, kTriangles, 6, from);
    return true;
}

// ---- Ribbons ----

static const float kSamePlace = 1e-4f;  // metres

enum { SMOOTHED = 4, MOST_SMOOTHED = (MOST_RIBBON_PLACES + 1) * SMOOTHED };  // places for each that was left

// Which way the curve goes through the middle one of three, in the time from one end of its part to the other. At its ends two of the three are the same.
static Vector passes(Vector before, Vector at, Vector after, float part)
{
    float come = sqrtf(length_of(from_to(before, at))), go = sqrtf(length_of(from_to(at, after)));
    if (come <= 0 && go <= 0)
        return (Vector){};
    if (come <= 0 || go <= 0)
        return scaled(from_to(before, after), part / (come + go));
    Vector way = sum(scaled(from_to(before, at), 1 / come), scaled(from_to(at, after), 1 / go));
    return scaled(sum(way, scaled(from_to(before, after), -1 / (come + go))), part);
}

// Catmull and Rom's, through the second and third. It takes its time by how far apart they are: else it would swing out over a place that has another close
// by, and back, and the band would fold over itself there.
static Vector on_a_curve(const Vector *four, float t)
{
    float t2 = t * t, t3 = t2 * t, part = sqrtf(length_of(from_to(four[1], four[2])));
    Vector leaves = passes(four[0], four[1], four[2], part), arrives = passes(four[1], four[2], four[3], part);
    return sum(sum(scaled(four[1], 2 * t3 - 3 * t2 + 1), scaled(leaves, t3 - 2 * t2 + t)), sum(scaled(four[2], 3 * t2 - 2 * t3), scaled(arrives, t3 - t2)));
}

// Goes on with both edges of the band. Where it bends more tightly than it is wide, the inner one would run back and forth again, and the band cover that spot
// more than once, in spikes: so an edge waits as long as it would come to lie behind the line across the band, as that is seen from the eye.
static void go_on(const Eye *eye, Vector edges[2], const Vector next[2])
{
    Vector was[2], is[2];
    for (int v = 0; v < 2; v++) {
        was[v] = or_else(from_to(eye->at, edges[v]), eye->ahead);
        is[v] = or_else(from_to(eye->at, next[v]), eye->ahead);
    }
    Vector ahead = cross(sum(was[0], was[1]), from_to(was[0], was[1]));
    bool waits[2];
    for (int v = 0; v < 2; v++)
        waits[v] = along(from_to(was[v], is[v]), ahead) < 0;
    for (int v = 0; v < 2; v++)
        if (!waits[v] || waits[1 - v])  // both: it goes back the way it came
            edges[v] = next[v];
}

static Tinge ribbon_colour(const Played *played, const Source *source, const Particle *one)
{
    float at = between(0, one->age / one->lasts, 1);
    Tinge colour = tint_at(played->effects, &source->tints[LIFE_RIBBON_COLOUR], at, drawn_by_lot(one->seed, LOT_RIBBON));
    return colour;
}

static bool show_ribbon(const Played *played, const Source *source, const NodePlace *node, const Eye *eye, const Particle *one, const RibbonPlace *left, EffectsSeen *seen,
    float *nearest)
{
    Vector given[MOST_RIBBON_PLACES + 1], places[MOST_SMOOTHED];
    uint32_t count = 0;
    for (uint32_t i = 0; i < one->ribbon_places; i++)
        given[count++] = source->on_stage || source->ribbon_on_stage ? left[i].at : out_of_node(node, left[i].at);
    Vector head = source->on_stage ? one->at : out_of_node(node, one->at);
    if (count && length_of(from_to(given[count - 1], head)) < kSamePlace)
        count--;
    given[count++] = head;
    if (count < 2)
        return true;
    uint32_t all = 0;
    for (uint32_t i = count - 1; i > 0; i--)  // from where it is now, back
        for (int k = 0; k < SMOOTHED; k++) {
            Vector four[] = {given[i + 1 < count ? i + 1 : i], given[i], given[i - 1], given[i > 1 ? i - 2 : 0]};
            places[all++] = on_a_curve(four, (float)k / SMOOTHED);
        }
    places[all++] = given[0];
    float length = 0, gone = 0;
    for (uint32_t i = 1; i < all; i++)
        length += length_of(from_to(places[i - 1], places[i]));
    if (length < 1e-5f)
        return true;
    if (!seen_make_room(seen, (size_t)all * 2, (size_t)(all - 1) * 6))
        return false;

    float at = between(0, one->age / one->lasts, 1), lot = drawn_by_lot(one->seed, LOT_RIBBON);
    float wide = source->ribbon_as_wide ? size_of(played, source, one, at).x * (source->ribbon_on_stage ? 1 : node->scale.x) : 1;
    Tinge whole_tint = ribbon_colour(played, source, one);
    uint32_t from = (uint32_t)seen->corner_count;
    Vector side = {}, edges[2] = {};
    for (uint32_t i = 0; i < all; i++) {
        Vector way = from_to(places[i ? i - 1 : 0], places[i + 1 < all ? i + 1 : i]), out = from_to(eye->at, places[i]);
        side = or_else(cross(way, out), side);
        *nearest = fminf(*nearest, along(out, eye->ahead));
        gone += i ? length_of(from_to(places[i - 1], places[i])) : 0;
        float part = gone / length, half = wide * number(played, source, LIFE_RIBBON_WIDTH, part, lot) / 2;
        Tinge colour = tint_at(played->effects, &source->tints[RIBBON_COLOUR], part, lot);
        times_colour(&colour, whole_tint);
        for (int k = 0; k < 3; k++)
            colour.part[k] = as_light(colour.part[k]);
        Vector next[] = {sum(places[i], scaled(side, -half)), sum(places[i], scaled(side, half))};
        if (i)
            go_on(eye, edges, next);
        else
            memcpy(edges, next, sizeof edges);
        for (int v = 0; v < 2; v++) {
            SeenCorner *corner = &seen->corners[seen->corner_count++];
            *corner = (SeenCorner){.place = edges[v], .normal = scaled(eye->ahead, -1), .tangent = {1, 0, 0, 1}};
            for (int k = 0; k < 4; k++)
                corner->colour[k] = colour.part[k];
            corner->given[0][0] = source->ribbon_tiled ? gone : part;
            corner->given[0][1] = (float)v;
        }
        if (i)
            put_indices(seen, (uint32_t[]){0, 2, 1, 1, 2, 3}, 6, from + (i - 1) * 2);
    }
    return true;
}

// ---- All of it ----

typedef struct InTurn {
    float away;
    uint32_t which;
} InTurn;

static int by_distance(const void *a, const void *b)
{
    const InTurn *one = a, *other = b;
    if (one->away != other->away)
        return one->away > other->away ? -1 : 1;
    return one->which < other->which ? -1 : one->which > other->which;
}

static Piece piece_of(const Played *played, const Source *source, int32_t material, bool on_stage, size_t first, const EffectsSeen *seen, float away)
{
    return (Piece){.material = (uint32_t)material, .first = (uint32_t)first, .count = (uint32_t)(seen->index_count - first), .order = source->order,
        .queue = played->effects->materials[material].queue, .away = away, .shows = played_shows(played) * (on_stage ? 1 : played->seen), .seconds = (float)played->time / 1e6f};
}

// Takes back what was added since then if all of it is behind the eye. The programs of some materials have a thing nearer to the eye than it is, so that it lies
// before a face: one that is right behind the eye would come out on its other side.
static void leave_out_behind(const Eye *eye, EffectsSeen *seen, size_t first_corner, size_t first)
{
    for (size_t i = first_corner; i < seen->corner_count; i++)
        if (along(from_to(eye->at, seen->corners[i].place), eye->ahead) > 0)
            return;
    seen->corner_count = first_corner;
    seen->index_count = first;
}

static bool show_source(const Played *played, const Source *source, const Flow *flow, const Eye *eye, EffectsSeen *seen)
{
    if (!flow->count)
        return true;
    NodePlace node = node_place(played, source);
    float nearest = INFINITY;
    if (source->drawn != DRAWN_NOT && source->material >= 0 && (source->on_stage || played->seen > 0)) {
        InTurn *turns = malloc(flow->count * sizeof *turns);
        if (!turns)
            return false;
        for (uint32_t i = 0; i < flow->count; i++) {
            Vector place = source->on_stage ? flow->particles[i].at : out_of_node(&node, flow->particles[i].at);
            turns[i] = (InTurn){along(from_to(eye->at, place), eye->ahead), i};
            nearest = fminf(nearest, turns[i].away);
        }
        if (source->furthest_first)
            qsort(turns, flow->count, sizeof *turns, by_distance);
        size_t first = seen->index_count;
        bool shown = true;
        for (uint32_t i = 0; shown && i < flow->count; i++) {
            size_t own_corner = seen->corner_count, own = seen->index_count;
            Aspect aspect = aspect_of(played, source, &node, &flow->particles[turns[i].which]);
            shown = source->drawn == DRAWN_AS_MESH ? show_mesh(played, source, &node, eye, &aspect, seen) : show_sheet(source, &node, eye, &aspect, seen);
            leave_out_behind(eye, seen, own_corner, own);
        }
        free(turns);
        if (!shown || !seen_add_piece(seen, piece_of(played, source, source->material, source->on_stage, first, seen, nearest + source->further)))
            return false;
    }
    bool stays = source->on_stage || source->ribbon_on_stage;
    for (uint32_t i = 0; source->has_ribbon && source->ribbon_material >= 0 && (stays || played->seen > 0) && i < flow->count; i++) {
        size_t first = seen->index_count;
        nearest = INFINITY;
        if (!show_ribbon(played, source, &node, eye, &flow->particles[i], flow->ribbons + (size_t)i * MOST_RIBBON_PLACES, seen, &nearest) ||
            !seen_add_piece(seen, piece_of(played, source, source->ribbon_material, stays, first, seen, nearest)))
            return false;
    }
    return true;
}

bool played_show(const Played *played, const Eye *eye, EffectsSeen *seen)
{
    if (played_shows(played) <= 0)
        return true;
    for (uint32_t i = 0; i < played->effect->sources; i++)
        if (!show_source(played, &played->effects->sources[played->effect->first_source + i], &played->flows[i], eye, seen))
            return false;
    return true;
}
