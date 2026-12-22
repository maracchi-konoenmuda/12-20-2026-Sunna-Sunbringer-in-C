#include "particles.h"

#include "swirl.h"

#include <stdlib.h>
#include <string.h>

static const float kFalls = -9.81f;  // metres to the second, each second
static const float kDegree = kHalfRound / 180;

float drawn_by_lot(uint32_t seed, uint32_t lot) { return (float)(stirred(seed * 0x9e3779b9u + stirred(lot + 1)) >> 8) / 16777216.0f; }

static float number(const Played *played, const Source *source, int which, float at, float lot)
{
    return changing_at(played->effects, &source->numbers[which], at, lot);
}

// Three that belong together, all by one lot.
static Vector numbers(const Played *played, const Source *source, int first, float at, float lot)
{
    return (Vector){number(played, source, first, at, lot), number(played, source, first + 1, at, lot), number(played, source, first + 2, at, lot)};
}

static const Source *source_of(const Played *played, uint32_t which) { return &played->effects->sources[played->effect->first_source + which]; }
static float seconds_of(int64_t microseconds) { return (float)microseconds / 1e6f; }

// ---- Nodes ----

Quaternion turned_by(Vector radians)
{
    return both(turn_about((Vector){0, radians.y, 0}), both(turn_about((Vector){radians.x, 0, 0}), turn_about((Vector){0, 0, radians.z})));
}

static Matrix matrix_of(const Placement *placement)
{
    Vector axes[] = {turned(placement->rotation, (Vector){placement->scale.x, 0, 0}), turned(placement->rotation, (Vector){0, placement->scale.y, 0}),
        turned(placement->rotation, (Vector){0, 0, placement->scale.z}), placement->position};
    Matrix matrix;
    for (int i = 0; i < 4; i++) {
        matrix.row[0][i] = axes[i].x;
        matrix.row[1][i] = axes[i].y;
        matrix.row[2][i] = axes[i].z;
    }
    return matrix;
}

static void place_nodes(Played *played, const Matrix *here)
{
    const Effect *effect = played->effect;
    const Bone *nodes = played->effects->nodes + effect->first_node;
    const NodeMove *moves = played->effects->moves + effect->first_move;
    for (uint32_t i = 0; i < effect->nodes; i++) {
        Placement own = nodes[i].built;
        Vector degrees = {};
        bool turns = false;
        for (uint32_t k = 0; k < effect->moves; k++) {
            if (moves[k].node != i)
                continue;
            float *which = moves[k].moves == NODE_PLACE ? &own.position.x : moves[k].moves == NODE_SIZE ? &own.scale.x : &degrees.x;
            which[moves[k].axis] = curve_at(played->effects, moves[k].curve, seconds_of(played->time));
            turns = turns || moves[k].moves == NODE_TURN;
        }
        if (turns)
            own.rotation = turned_by(scaled(degrees, kDegree));
        if (nodes[i].parent < 0) {  // the first: its own place is only where whoever made it had put it
            own.position = (Vector){};
            own.rotation = (Quaternion){.w = 1};
        }
        Matrix matrix = matrix_of(&own);
        played->nodes[i] = combined(nodes[i].parent < 0 ? here : &played->nodes[nodes[i].parent], &matrix);
    }
}

NodePlace node_place(const Played *played, const Source *source)
{
    const Matrix *matrix = &played->nodes[source->node];
    NodePlace node = {.place = {matrix->row[0][3], matrix->row[1][3], matrix->row[2][3]}};
    float size[3];
    for (int i = 0; i < 3; i++) {
        Vector axis = {matrix->row[0][i], matrix->row[1][i], matrix->row[2][i]};
        size[i] = length_of(axis);
        node.axes[i] = size[i] > 1e-8f ? scaled(axis, 1 / size[i]) : (Vector){};
    }
    for (int i = 0; i < 3; i++)  // flat one way: that way is across the other two
        if (size[i] <= 1e-8f)
            node.axes[i] = cross(node.axes[(i + 1) % 3], node.axes[(i + 2) % 3]);
    Vector all = {size[0], size[1], size[2]}, one = {1, 1, 1};
    node.scale = source->scaled == SCALED_BY_ALL    ? all
                 : source->scaled == SCALED_BY_NODE ? played->effects->nodes[played->effect->first_node + source->node].built.scale
                                                    : one;
    node.born_by = source->scaled == SCALED_WHERE_BORN ? all : one;
    return node;
}

static Vector times(Vector a, Vector b) { return (Vector){a.x * b.x, a.y * b.y, a.z * b.z}; }

Vector way_out_of_node(const NodePlace *node, Vector way)
{
    return sum(sum(scaled(node->axes[0], way.x), scaled(node->axes[1], way.y)), scaled(node->axes[2], way.z));
}

static Vector way_into_node(const NodePlace *node, Vector way)
{
    return (Vector){along(node->axes[0], way), along(node->axes[1], way), along(node->axes[2], way)};
}

Vector out_of_node(const NodePlace *node, Vector at) { return sum(node->place, way_out_of_node(node, times(at, node->scale))); }

// ---- Birth ----

typedef struct Birth {
    Vector at, way;
} Birth;

typedef struct Bearing {  // one particle that is being borne
    uint32_t seed;
    float seconds, part;  // of the source: how far it is, and that from 0 to 1
    int number, all;      // which it is of a burst of so many
} Bearing;

static float shape_lot(const Bearing *born, uint32_t which) { return drawn_by_lot(born->seed, LOT_SHAPE + which); }

// Where between the ends of the shape's arc or edge: from 0 to 1.
static float spot_of(const Played *played, const Source *source, const Bearing *born, bool edge)
{
    float speed = number(played, source, edge ? BORN_ALONG : BORN_ROUND, born->part, 0.5f);
    switch (edge ? source->along : source->round) {
    case SPOT_ROUND:
        return fmodf(born->seconds * speed, 1);
    case SPOT_TO_AND_FRO:
        return fabsf(fmodf(born->seconds * speed, 2) - 1);
    case SPOT_SPREAD:
        if (born->all > 0)
            return (float)born->number / (float)born->all;
        [[fallthrough]];
    default:
        return shape_lot(born, 0);
    }
}

// Where it is born in its source's shape, and which way it goes from there.
static Birth birth_of(const Played *played, const Source *source, const Bearing *born)
{
    Birth birth = {{0, 0, 0}, {0, 0, 1}};
    float angle = spot_of(played, source, born, false) * source->arc * kDegree, hollow = 1 - source->thick;
    Vector about = {cosf(angle), sinf(angle), 0};
    switch (source->shape) {
    case SHAPE_BALL:
    case SHAPE_HALF_BALL: {  // evenly through it, or its shell
        float up = shape_lot(born, 1) * 2 - 1, flat = sqrtf(fmaxf(0, 1 - up * up));
        float out = cbrtf(mixed(hollow * hollow * hollow, 1, shape_lot(born, 2)));
        birth.way = (Vector){flat * about.x, flat * about.y, source->shape == SHAPE_HALF_BALL ? fabsf(up) : up};
        birth.at = scaled(birth.way, out * source->radius);
        break;
    }
    case SHAPE_CONE:
    case SHAPE_WHOLE_CONE: {
        float out = sqrtf(mixed(hollow * hollow, 1, shape_lot(born, 1))), opens = between(0, source->angle, 90) * kDegree, lean = sinf(opens) * out;
        birth.way = normalized((Vector){about.x * lean, about.y * lean, fmaxf(cosf(opens), 1e-6f)});
        birth.at = scaled(about, out * source->radius);
        if (source->shape == SHAPE_WHOLE_CONE)
            birth.at = sum(birth.at, scaled(birth.way, shape_lot(born, 2) * source->length));
        break;
    }
    case SHAPE_BOX:
        birth.at = (Vector){shape_lot(born, 1) - 0.5f, shape_lot(born, 2) - 0.5f, shape_lot(born, 3) - 0.5f};
        break;
    case SHAPE_EDGE:
        birth = (Birth){{(spot_of(played, source, born, true) * 2 - 1) * source->radius, 0, 0}, {0, 1, 0}};
        break;
    default:
        return birth;
    }
    Quaternion turn = turned_by(scaled(source->shape_turned, kDegree));
    birth.at = sum(turned(turn, times(birth.at, source->shape_scale)), source->shape_place);
    birth.way = turned(turn, birth.way);
    return birth;
}

static bool make_room(const Source *source, Flow *flow)
{
    if (flow->count < flow->room)
        return true;
    uint32_t room = flow->room ? flow->room * 2 : 16;
    Particle *particles = realloc(flow->particles, room * sizeof *particles);
    if (!particles)
        return false;
    flow->particles = particles;
    if (source->has_ribbon) {
        RibbonPlace *ribbons = realloc(flow->ribbons, (size_t)room * MOST_RIBBON_PLACES * sizeof *ribbons);
        if (!ribbons)
            return false;
        flow->ribbons = ribbons;
    }
    flow->room = room;
    return true;
}

static void fly(const Played *played, const Source *source, const NodePlace *node, Particle *one, float seconds);

// Bears a particle that was due so many seconds before the end of this step.
static void bear(const Played *played, const Source *source, Flow *flow, const NodePlace *node, float ago, int number_of_burst, int burst)
{
    if (flow->count >= source->most || !make_room(source, flow))
        return;
    Bearing born = {.seed = stirred(flow->seed + ++flow->born * 2654435761u), .number = number_of_burst, .all = burst};
    born.seconds = fmaxf(0, flow->seconds - flow->delay - ago);
    born.part = source->seconds > 0 ? fmodf(born.seconds, source->seconds) / source->seconds : 0;
    uint32_t seed = born.seed;
    float part = born.part;
    Birth birth = birth_of(played, source, &born);
    birth.at = times(birth.at, node->born_by);

    Particle one = {.seed = seed, .lasts = fmaxf(1e-4f, number(played, source, BORN_LASTS, part, drawn_by_lot(seed, LOT_LASTS)))};
    one.at = birth.at;
    one.going = scaled(birth.way, number(played, source, BORN_SPEED, part, drawn_by_lot(seed, LOT_SPEED)));
    if (source->on_stage) {
        one.at = sum(out_of_node(node, one.at), scaled(flow->going, -ago));
        one.going = sum(way_out_of_node(node, times(one.going, node->scale)), scaled(flow->going, source->carried));
    }
    one.moved = one.going;
    one.axis = (Vector){0, 0, 1};
    if (source->shape != SHAPE_POINT) {  // across the way it is born to go
        Vector axis = cross(one.axis, one.going);
        one.axis = length_of(axis) > 1e-4f ? normalized(axis) : (Vector){0, 1, 0};
    }
    one.size = numbers(played, source, BORN_SIZE, part, drawn_by_lot(seed, LOT_BORN_SIZE));
    if (!source->sized_apart)
        one.size.y = one.size.z = one.size.x;
    for (int i = 0; i < 3; i++)
        (&one.turned.x)[i] = number(played, source, BORN_TURN + i, part, drawn_by_lot(seed, LOT_BORN_TURN + (uint32_t)i));
    one.colour = tint_at(played->effects, &source->tints[BORN_COLOUR], part, drawn_by_lot(seed, LOT_COLOUR));
    if (ago > 0)
        fly(played, source, node, &one, ago);
    if (one.age < one.lasts)
        flow->particles[flow->count++] = one;
}

// All that are due from one time of the source to another; both count from when its delay is over.
static void bear_all(const Played *played, const Source *source, Flow *flow, const NodePlace *node, float before, float after)
{
    float ends = played->let_go == INT64_MAX ? INFINITY : seconds_of(played->let_go) - flow->delay;
    if (!source->loops)
        ends = fminf(ends, source->seconds);
    if (after < 0 || before >= ends)
        return;
    float from = fmaxf(before, 0), to = fminf(after, ends), length = source->seconds;
    float part = length > 0 ? fmodf(from, length) / length : 0;

    float metres = after > before ? length_of(from_to(flow->was, node->place)) * fmaxf(0, to - from) / (after - before) : 0;
    flow->owed += number(played, source, BORN_A_SECOND, part, drawn_by_lot(flow->seed, LOT_COUNT)) * fmaxf(0, to - from);
    flow->owed += number(played, source, BORN_A_METRE, part, drawn_by_lot(flow->seed, LOT_COUNT)) * metres;
    flow->owed = fminf(flow->owed, (float)source->most + 1);  // there is no room for more
    int steadily = (int)flow->owed;
    flow->owed -= (float)steadily;
    for (int i = 0; i < steadily; i++) {
        float share = between(0, ((float)(i + 1) - flow->owed) / (float)steadily, 1);
        bear(played, source, flow, node, after - from - share * (to - from), 0, 0);
    }

    bool first = !flow->begun;  // what is due at its very beginning is due now
    flow->begun = true;
    for (uint32_t b = 0; b < source->bursts; b++) {
        const Burst *burst = &played->effects->bursts[source->first_burst + b];
        int first_round = length > 0 ? (int)(from / length) : 0, last_round = source->loops && length > 0 ? (int)(to / length) : 0;
        int comes = burst->times ? (int)burst->times : (int)(length / fmaxf(burst->every, 0.01f)) + 1;
        for (int round = first_round; round <= last_round; round++)
            for (int c = 0; c < comes; c++) {
                float within = burst->at + (float)c * burst->every, at = (float)round * length + within;
                if (at > to || within > length)
                    break;
                if (at < before || (at == before && !first))
                    continue;
                uint32_t seed = stirred(flow->seed + b * 131u + (uint32_t)c * 17u + (uint32_t)round * 1009u);
                if (burst->likely < 1 && drawn_by_lot(seed, LOT_LIKELY) >= burst->likely)
                    continue;
                int many = (int)lroundf(changing_at(played->effects, &burst->count, part, drawn_by_lot(seed, LOT_COUNT)));
                for (int i = 0; i < many; i++)
                    bear(played, source, flow, node, after - at, i, many);
            }
    }
}

// ---- Life ----

static Vector blown(const Played *played, const Source *source, Particle *one, float at)
{
    float lot = drawn_by_lot(one->seed, LOT_NOISE), flows = number(played, source, LIFE_NOISE_FLOWS, at, lot) * one->age;
    float strong = 1, often = source->often, all = 0;
    Vector by = {};
    for (uint32_t i = 0; i < source->octaves; i++) {
        Vector place = scaled(one->at, often);
        place.y += flows;
        by = sum(by, scaled(swirl_at(place), strong));
        all += strong;
        strong *= source->octave_weaker;
        often *= source->octave_finer;
    }
    float strength = number(played, source, LIFE_NOISE, at, lot) / (source->often > 0 ? source->often : 1);
    for (int i = 0; i < 3; i++)
        (&by.x)[i] = between(-1, (&by.x)[i] / (1.5f * all), 1) * strength;
    one->blown_up = by.x * number(played, source, LIFE_NOISE_SIZES, at, lot);
    return scaled(by, number(played, source, LIFE_NOISE_MOVES, at, lot));
}

// What is slowed down is its own speed; what pushes it besides stays as it is.
static Vector held_back(const Played *played, const Source *source, const Particle *one, Vector going, Vector pushed, float at, float seconds)
{
    Vector all = sum(going, pushed);
    float speed = length_of(all), fastest = fmaxf(0, number(played, source, LIFE_FASTEST, at, drawn_by_lot(one->seed, LOT_FASTEST)));
    if (speed <= fastest || speed < 1e-6f)
        return going;
    float damped = source->damp >= 1 ? 1 : 1 - powf(1 - source->damp, seconds * 30);  // the same at steps of any length
    return from_to(pushed, scaled(all, mixed(speed, fastest, damped) / speed));
}

static void fly(const Played *played, const Source *source, const NodePlace *node, Particle *one, float seconds)
{
    one->age += seconds;
    if (seconds <= 0)
        return;
    float at = between(0, one->age / one->lasts, 1);
    uint32_t seed = one->seed;
    Vector going = one->going, place = one->at;
    Vector down = {0, kFalls * number(played, source, LIFE_FALLS, at, drawn_by_lot(seed, LOT_FALLS)) * seconds, 0};
    going = sum(going, source->on_stage ? down : way_into_node(node, down));

    Vector pushed = {number(played, source, LIFE_PUSH, at, drawn_by_lot(seed, LOT_PUSH)),
        number(played, source, LIFE_PUSH + 1, at, drawn_by_lot(seed, LOT_PUSH + 1)), number(played, source, LIFE_PUSH + 2, at, drawn_by_lot(seed, LOT_PUSH + 2))};
    Vector orbit = numbers(played, source, LIFE_ORBIT, at, drawn_by_lot(seed, LOT_ORBIT));
    if (source->on_stage) {
        pushed = way_out_of_node(node, pushed);
        orbit = way_out_of_node(node, orbit);
    }
    float faster = number(played, source, LIFE_TIMES, at, drawn_by_lot(seed, LOT_TIMES));
    float away = number(played, source, LIFE_AWAY, at, drawn_by_lot(seed, LOT_AWAY));
    if (away != 0 || along(orbit, orbit) > 0) {  // round its source's middle, and away from there
        Vector middle = source->on_stage ? node->place : (Vector){};
        Quaternion turn = turn_about(scaled(orbit, seconds * faster));
        Vector out = turned(turn, from_to(middle, place));
        if (length_of(out) > 1e-6f)
            out = sum(out, scaled(normalized(out), away * seconds * faster));
        place = sum(middle, out);
        going = turned(turn, going);
    }
    if (source->damp > 0)
        going = held_back(played, source, one, going, pushed, at, seconds);
    one->going = going;
    one->moved = scaled(sum(going, pushed), faster);
    one->at = place;
    if (source->octaves)
        one->moved = sum(one->moved, blown(played, source, one, at));
    one->at = sum(place, scaled(one->moved, seconds));
    one->turned = sum(one->turned, scaled(numbers(played, source, LIFE_TURN, at, drawn_by_lot(seed, LOT_TURN)), seconds));
}

static void leave_ribbon(const Played *played, const Source *source, const NodePlace *node, Particle *one, RibbonPlace *places)
{
    float part = between(0, one->age / one->lasts, 1);
    float keeps = number(played, source, LIFE_RIBBON, part, drawn_by_lot(one->seed, LOT_RIBBON)) * one->lasts;
    uint32_t gone = 0;
    while (gone < one->ribbon_places && one->age - places[gone].age > keeps)
        gone++;
    if (!gone && one->ribbon_places == MOST_RIBBON_PLACES)
        gone = 1;
    one->ribbon_places -= gone;
    memmove(places, places + gone, one->ribbon_places * sizeof *places);
    Vector at = source->ribbon_on_stage && !source->on_stage ? out_of_node(node, one->at) : one->at;
    if (!one->ribbon_places || length_of(from_to(places[one->ribbon_places - 1].at, at)) >= source->ribbon_least)
        places[one->ribbon_places++] = (RibbonPlace){at, one->age};
}

// Its node is where it is at the end of this step.
static void flow_on(const Played *played, const Source *source, Flow *flow, float seconds)
{
    NodePlace node = node_place(played, source);
    flow->going = seconds > 0 ? scaled(from_to(flow->was, node.place), 1 / seconds) : (Vector){};
    for (uint32_t i = 0; i < flow->count;) {
        Particle *one = &flow->particles[i];
        fly(played, source, &node, one, seconds);
        if (one->age < one->lasts) {
            i++;
            continue;
        }
        *one = flow->particles[--flow->count];  // the last takes its place
        if (flow->ribbons)
            memcpy(flow->ribbons + (size_t)i * MOST_RIBBON_PLACES, flow->ribbons + (size_t)flow->count * MOST_RIBBON_PLACES,
                MOST_RIBBON_PLACES * sizeof *flow->ribbons);
    }
    float before = flow->seconds - flow->delay;
    flow->seconds += seconds;
    bear_all(played, source, flow, &node, before, flow->seconds - flow->delay);
    for (uint32_t i = 0; source->has_ribbon && i < flow->count; i++)
        leave_ribbon(played, source, &node, &flow->particles[i], flow->ribbons + (size_t)i * MOST_RIBBON_PLACES);
    flow->was = node.place;
}

// ---- All of it ----

bool played_begin(const EffectsFile *effects, const Effect *effect, uint32_t seed, const Matrix *here, Played *played)
{
    *played = (Played){.effects = effects, .effect = effect, .let_go = INT64_MAX, .seen = 1};
    played->nodes = calloc(effect->nodes, sizeof *played->nodes);
    played->flows = calloc(effect->sources + 1, sizeof *played->flows);
    if (!played->nodes || !played->flows) {
        played_free(played);
        return false;
    }
    place_nodes(played, here);
    for (uint32_t i = 0; i < effect->sources; i++) {
        const Source *source = source_of(played, i);
        Flow *flow = &played->flows[i];
        flow->seed = stirred(seed + i * 7919u);
        flow->delay = number(played, source, BORN_AFTER, 0, drawn_by_lot(flow->seed, LOT_DELAY));
        flow->was = node_place(played, source).place;
        flow_on(played, source, flow, 0);
    }
    return true;
}

void played_place(Played *played, const Matrix *here) { place_nodes(played, here); }

void played_step(Played *played, int64_t microseconds, const Matrix *here)
{
    played->time += microseconds;
    place_nodes(played, here);
    for (uint32_t i = 0; i < played->effect->sources; i++)
        flow_on(played, source_of(played, i), &played->flows[i], seconds_of(microseconds));
}

void played_free(Played *played)
{
    for (uint32_t i = 0; played->flows && i < played->effect->sources; i++) {
        free(played->flows[i].particles);
        free(played->flows[i].ribbons);
    }
    free(played->flows);
    free(played->nodes);
    *played = (Played){};
}

static bool copy_flow(const Source *source, const Flow *from, Flow *to)
{
    Flow kept = *to;
    *to = *from;
    to->particles = kept.particles;
    to->ribbons = kept.ribbons;
    to->room = kept.room;
    to->count = 0;
    while (to->room < from->count) {
        to->count = to->room;
        if (!make_room(source, to))
            return false;
    }
    to->count = from->count;
    if (from->count)
        memcpy(to->particles, from->particles, from->count * sizeof *to->particles);
    if (from->count && from->ribbons)
        memcpy(to->ribbons, from->ribbons, (size_t)from->count * MOST_RIBBON_PLACES * sizeof *to->ribbons);
    return true;
}

bool played_copy(const Played *from, Played *to)
{
    if (to->effect != from->effect) {
        played_free(to);
        to->nodes = calloc(from->effect->nodes, sizeof *to->nodes);
        to->flows = calloc(from->effect->sources + 1, sizeof *to->flows);
        to->effect = from->effect;
        if (!to->nodes || !to->flows) {
            played_free(to);
            return false;
        }
    }
    to->effects = from->effects;
    to->time = from->time;
    to->let_go = from->let_go;
    memcpy(to->nodes, from->nodes, from->effect->nodes * sizeof *to->nodes);
    for (uint32_t i = 0; i < from->effect->sources; i++)
        if (!copy_flow(source_of(from, i), &from->flows[i], &to->flows[i])) {
            played_free(to);
            return false;
        }
    return true;
}

float played_shows(const Played *played)
{
    const Effect *effect = played->effect;
    float shows = 1;
    if (effect->comes > 0 && seconds_of(played->time) < effect->comes) {
        float part = seconds_of(played->time) / effect->comes;
        shows = effect->coming.count ? curve_at(played->effects, effect->coming, part) : part;
    }
    if (played->time >= played->let_go) {
        float part = effect->goes > 0 ? seconds_of(played->time - played->let_go) / effect->goes : 1;
        shows *= part >= 1 ? 0 : effect->going.count ? curve_at(played->effects, effect->going, part) : 1 - part;
    }
    return between(0, shows, 1);
}

uint32_t played_particles(const Played *played)
{
    uint32_t all = 0;
    for (uint32_t i = 0; played->effect && i < played->effect->sources; i++)
        all += played->flows[i].count;
    return all;
}
