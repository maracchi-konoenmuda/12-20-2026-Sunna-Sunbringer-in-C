// One effect that has begun: its particles, and how they fly, by the rules of Unity, which the game is made with.
//
// It goes on in steps. What comes of them depends on nothing but the effect, the number it began with, and the length of each step with where
// it was then. So whoever takes the same steps again sees the same again. particles_seen.c makes corners and triangles of it.
#pragma once

#include "changing.h"
#include "effects_seen.h"

enum { MOST_RIBBON_PLACES = 48 };  // of one particle's ribbon; beyond that the earliest go

typedef struct Particle {
    uint32_t seed;  // for all that is drawn by lot for it
    float age, lasts;
    Vector at;      // on the stage, or as seen from its node
    Vector going;   // its own speed,
    Vector moved;   // and that with all that pushes it
    Vector axis;    // it turns about, if it turns about one only
    Vector size, turned;
    Tinge colour;
    float blown_up;  // how much larger the noise makes it
    uint32_t ribbon_places;
} Particle;

typedef struct RibbonPlace {
    Vector at;  // as that of its particle, unless the ribbon stays on the stage
    float age;  // of its particle then
} RibbonPlace;

typedef struct Flow {  // what a source has borne
    Particle *particles;
    RibbonPlace *ribbons;  // MOST_RIBBON_PLACES for each particle, the earliest first; null if they have none
    uint32_t count, room;
    uint32_t seed, born;  // how many yet
    float seconds, delay;
    float owed;           // the part of a particle that is not born yet
    bool begun;
    Vector was, going;    // its node, on the stage
} Flow;

typedef struct Played {
    const EffectsFile *effects;
    const Effect *effect;  // null if none has begun
    int64_t time;          // since it began, in microseconds
    int64_t let_go;        // the same, when it is: from then on nothing is born, and it goes
    float seen;            // how much is seen, from 0 to 1, of what does not stay on the stage
    Flow *flows;           // one for each source
    Matrix *nodes;         // on the stage
} Played;

// Where a node is on the stage: its axes, each of length 1, and how large its source's particles are along them.
typedef struct NodePlace {
    Vector axes[3], place;
    Vector scale;    // of particles and the ways they go,
    Vector born_by;  // and of the places where they are born, besides
} NodePlace;

// Begins an effect there; it is to be empty or freed. False if there is no memory for it.
bool played_begin(const EffectsFile *effects, const Effect *effect, uint32_t seed, const Matrix *here, Played *played);
void played_free(Played *played);
bool played_copy(const Played *from, Played *to);  // to is empty, or was a copy of the same effect

// Goes on by one step, at the end of which it is there. It is to be short, so that what is fast goes round its bends.
void played_step(Played *played, int64_t microseconds, const Matrix *here);

void played_place(Played *played, const Matrix *here);  // it is there now, and all that goes along with it

float played_shows(const Played *played);  // how much of it, from 0 to 1
uint32_t played_particles(const Played *played);

// Adds what is seen of it now to what is seen already. False if there is no memory for that.
bool played_show(const Played *played, const Eye *eye, EffectsSeen *seen);

// For particles_seen.c.
Quaternion turned_by(Vector radians);  // about z first, then x, then y
NodePlace node_place(const Played *played, const Source *source);
Vector out_of_node(const NodePlace *node, Vector at);        // a place, to the stage
Vector way_out_of_node(const NodePlace *node, Vector way);   // only turned

typedef enum Lot {  // what is drawn by lot, each by a number of its own
    LOT_DELAY, LOT_LASTS, LOT_SPEED, LOT_COLOUR, LOT_BORN_SIZE, LOT_BORN_TURN, LOT_COUNT = LOT_BORN_TURN + 3, LOT_LIKELY, LOT_FALLS, LOT_TINT, LOT_SIZE,
    LOT_TURN, LOT_PUSH, LOT_ORBIT = LOT_PUSH + 3, LOT_AWAY, LOT_TIMES, LOT_FASTEST, LOT_NOISE, LOT_PICTURE, LOT_ROW, LOT_MESH, LOT_RIBBON, LOT_CARRIED, LOT_EXTRA,
    LOT_SHAPE = LOT_EXTRA + 10, LOT_STAYS = LOT_SHAPE + 8, LOT_VARIES = LOT_STAYS + 4,
} Lot;

float drawn_by_lot(uint32_t seed, uint32_t lot);  // from 0 to 1, but never 1
