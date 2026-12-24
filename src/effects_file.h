// The effects that a character's clips begin, in a file of their own beside the character's: ...\NAME.character has ...\NAME.effects. There may
// be none. It is for all of their outfits. All that differs between effects is in it, and all they are drawn with, the game's own compiled
// programs too.
//
// An effect is made of sources (Unity calls them particle systems), each of which bears particles. A source is fixed to a node, and a clip of
// the effect's own may move the nodes. The game's settings that are not used here are not in the file: tools/extract_character
// leaves out what asks for them, and says so in it.
//
// The file is little-endian and laid out as a character's is (character.h), in this order, each list without gaps:
//     FileHead, of kind "EFFECTS!"; EffectsHead
//     CurveKey..., ColourKey..., AlphaKey...
//     textures: TextureEdges, TextureHead, its bytes, and up to 3 more to make them a multiple of 4
//     meshes: EffectMeshHead, EffectCorner..., indices
//     programs: how many bytes, those, and up to 3 more
//     passes: PassHead, and for its vertex program and then its pixel program: buffers: BufferHead, its bytes, Moving...; then TextureUse...
//     EffectMaterial..., nodes: Bone..., NodeMove..., Burst..., Source..., Effect...
//     names of clips: Words...; numbers of those, for Beginning; Beginning..., AfterImages..., Worn..., LeftOut...
// Who changes any of it raises EFFECTS_VERSION, and follows in tools/extract_character/Effects.cs and tests/made_up_effects.py.
#pragma once

#include "character.h"

enum { EFFECTS_VERSION = 7 };
enum { MOST_BUFFERS = 8, MOST_TEXTURES_USED = 16, MOST_STREAMS = 16, MOST_MESHES_USED = 4 };  // of one program; of one source
enum { MOST_AFTER_IMAGES = 10, MOST_LAID_OVER = 4 };

typedef struct EffectsHead {
    uint32_t keys, colour_keys, alpha_keys, textures, meshes, programs, passes, materials, nodes, moves, bursts, sources, effects, clips, stays,
        beginnings, after_images, worn, left_out;
} EffectsHead;

// ---- Numbers and colours that change ----

typedef struct CurveKey {
    float at, value;
    float slope_before, slope_after;
    uint32_t bends;                    // 1: its weight before counts, 2: the one after, 4: its value stays until the next key
    float weight_before, weight_after; // otherwise a third
} CurveKey;

typedef struct Curve {  // some of all keys, by their time; without any it is 0
    uint32_t first, count;
} Curve;

typedef enum ChangesBy {
    CHANGES_NOT = 0,
    CHANGES_ALONG = 1,          // a curve, times most
    CHANGES_BETWEEN_CURVES = 2, // by lot
    CHANGES_BETWEEN = 3,        // by lot between least and most
} ChangesBy;

typedef struct Changing {
    uint32_t by;  // one of ChangesBy
    float most, least;
    Curve high, low;
} Changing;

typedef struct ColourKey {
    float at, colour[3];
} ColourKey;

typedef struct AlphaKey {
    float at, alpha;
} AlphaKey;

typedef enum GradientKind { GRADIENT_BLENDS = 0, GRADIENT_STEPS = 1, GRADIENT_AS_SEEN = 2 } GradientKind;  // the last mixes in Oklab

typedef struct Gradient {
    uint32_t kind;  // one of GradientKind
    uint32_t first_colour, colours, first_alpha, alphas;
} Gradient;

typedef enum TintBy {
    TINT_ONE = 0,
    TINT_ALONG = 1,
    TINT_BETWEEN = 2,            // by lot
    TINT_BETWEEN_GRADIENTS = 3,  // by lot
    TINT_ANY_OF = 4,             // any place of a gradient, by lot
} TintBy;

typedef struct Tint {
    uint32_t by;  // one of TintBy
    float from[4], to[4];
    Gradient high, low;
} Tint;

// ---- What they are drawn with ----

typedef struct TextureEdges {
    uint32_t across, down;  // how it goes on beyond its edges, by Direct3D's numbers (D3D11_TEXTURE_ADDRESS_MODE)
    uint32_t smooth;        // 0: between two of its pixels it is the nearer one
} TextureEdges;

typedef struct EffectTexture {
    const TextureEdges *edges;
    Texture texture;
} EffectTexture;

typedef struct EffectCorner {
    Vector place, normal;
    float tangent[4], colour[4];
    float uv[2][2];
} EffectCorner;

typedef struct EffectMeshHead {
    Name name;
    uint32_t corners, indices;
    Vector size;  // of all of it, for the pivot
} EffectMeshHead;

typedef struct EffectMesh {
    const EffectMeshHead *head;
    const EffectCorner *corners;
    const uint32_t *indices;
} EffectMesh;

typedef struct Program {  // as Direct3D takes it
    uint32_t size;
    const uint8_t *bytes;
} Program;

// The numbers of a program that are not the same in every picture. The rest stand in its buffers.
typedef enum MovingKind {
    MOVING_VIEW = 0,             // a matrix, from the stage to who looks, against z: some fade by that. All matrices lie column after column
    MOVING_PROJECTION = 1,       // from there to the picture
    MOVING_TO_PICTURE = 2,       // both
    MOVING_FROM_PICTURE = 3,     // and back
    MOVING_EYE = 4,              // where the camera is
    MOVING_SIZE = 5,             // of the picture: width, height, and one over each
    MOVING_SIZE_AND_MORE = 6,    // width, height, and 1 more than one over each
    MOVING_DEPTH = 7,            // what makes metres of a depth: 1 - far / near, far / near, and both over far
    MOVING_PLANES = 8,           // -1, as the upper edge of the picture is its beginning and yet up is up in it; near, far, one over far
    MOVING_SECONDS = 9,          // since the effect began
    MOVING_SHOWS = 10,           // how much of it shows while it comes or goes: from 0 to 1
    MOVING_GONE = 11,            // how much is gone of what somebody wears (Worn): from 0 to 1
    MOVING_KINDS = 12,
} MovingKind;

typedef struct Moving {
    uint32_t kind;     // one of MovingKind
    uint32_t at;       // bytes from the beginning of the buffer
    uint32_t numbers;  // so many of them
} Moving;

typedef struct BufferHead {
    uint32_t slot, size;  // in bytes
    uint32_t moving;      // how many
} BufferHead;

typedef struct EffectBuffer {
    const BufferHead *head;
    const uint8_t *bytes;
    const Moving *moving;
} EffectBuffer;

// Instead of a texture: how far away it is what is drawn there; or the shadow map, by which nothing is in the shadow.
enum { TEXTURE_IS_DEPTH = -1, TEXTURE_IS_SHADOW = -2 };
#define NO_SAMPLER UINT32_MAX

typedef struct TextureUse {
    uint32_t slot, sampler;  // the second may be NO_SAMPLER
    int32_t texture;
} TextureUse;

typedef struct ProgramUse {
    uint32_t program, buffers, textures;  // which, and how many of the others
} ProgramUse;

typedef enum PassKind {
    PASS_LIGHT = 0,  // laid over or added to the picture
    PASS_BENDS = 1,  // moves what is seen behind it; its program finds out by itself what is before it
} PassKind;

// How it is laid over what is there, by Direct3D's numbers (D3D11_BLEND, _BLEND_OP, _COLOR_WRITE_ENABLE, _COMPARISON_FUNC, _CULL_MODE).
typedef struct PassHead {
    uint32_t kind;  // one of PassKind
    uint32_t own, there, how;
    uint32_t channels;
    uint32_t nearer;  // 0: whatever is before it
    uint32_t hides;   // 1: what is drawn after it and is behind it
    float pushed, pushed_more;  // back by so much where it is steep, and by so many steps of depth
    uint32_t sides;
    ProgramUse uses[2];  // the vertex program, the pixel program
} PassHead;

typedef struct EffectPass {
    const PassHead *head;
    EffectBuffer buffers[2][MOST_BUFFERS];
    const TextureUse *textures[2];
} EffectPass;

typedef struct EffectMaterial {
    Name name;
    int32_t queue;  // the higher, the later it is drawn
    uint32_t first_pass, passes;
} EffectMaterial;

// ---- What an effect is made of ----

typedef enum NodeMoves { NODE_PLACE = 0, NODE_SIZE = 1, NODE_TURN = 2 } NodeMoves;  // the last in degrees: about z first, then x, then y

typedef struct NodeMove {
    uint32_t node;   // of the effect's
    uint32_t moves;  // one of NodeMoves
    uint32_t axis;
    Curve curve;     // by the seconds of the effect
} NodeMove;

typedef struct Burst {
    float at;        // seconds of the source
    Changing count;
    uint32_t times;  // that it comes, 0 for as long as the source lasts,
    float every;     // so many seconds apart
    float likely;
} Burst;

// The numbers of a source that may change. Those of birth go by the source's seconds, from 0 to 1, and those of life by the particle's.
typedef enum SourceNumber {
    BORN_AFTER,   // seconds before it begins
    BORN_LASTS,   // seconds
    BORN_SPEED,
    BORN_SIZE,    // three: x, y, z; the first for all unless they are apart
    BORN_TURN = BORN_SIZE + 3,  // three, in radians; the last alone unless they are apart
    BORN_A_SECOND = BORN_TURN + 3,
    BORN_A_METRE, // that its node goes
    BORN_ROUND,   // how fast the place of birth goes round its shape,
    BORN_ALONG,   // or along its edge
    LIFE_FALLS,   // how much of the earth's pull is felt
    LIFE_SIZE,    // three: times the size of birth
    LIFE_TURN = LIFE_SIZE + 3,  // three, in radians to the second
    LIFE_PUSH = LIFE_TURN + 3,  // three: metres to the second besides its own speed
    LIFE_ORBIT = LIFE_PUSH + 3, // three: radians to the second round the middle of its source
    LIFE_AWAY = LIFE_ORBIT + 3, // metres to the second away from there
    LIFE_TIMES,       // the speed
    LIFE_FASTEST,     // what is faster is held back
    LIFE_NOISE,       // how strongly it is blown about
    LIFE_NOISE_FLOWS,
    LIFE_NOISE_MOVES,
    LIFE_NOISE_SIZES,
    LIFE_PICTURE,     // which picture of a sheet is seen, from 0 to 1
    LIFE_FIRST_PICTURE,
    LIFE_RIBBON,      // how much of its own life each place of its ribbon lasts
    LIFE_RIBBON_WIDTH,  // along the ribbon
    LIFE_EXTRA,       // twice four, for the program
    SOURCE_NUMBERS = LIFE_EXTRA + 8,
} SourceNumber;

typedef enum SourceTint {
    BORN_COLOUR,
    LIFE_COLOUR,          // times that
    LIFE_EXTRA_COLOUR,    // twice, for the program
    LIFE_RIBBON_COLOUR = LIFE_EXTRA_COLOUR + 2,
    RIBBON_COLOUR,        // along it, times that
    SOURCE_TINTS,
} SourceTint;

typedef enum ShapeKind {  // where particles are born; by Unity's numbers
    SHAPE_BALL = 0,
    SHAPE_HALF_BALL = 2,
    SHAPE_CONE = 4,       // at its foot
    SHAPE_BOX = 5,
    SHAPE_WHOLE_CONE = 8,
    SHAPE_EDGE = 12,
    SHAPE_POINT = 100,    // Unity has none then
} ShapeKind;

typedef enum SpotKind { SPOT_BY_LOT = 0, SPOT_ROUND = 1, SPOT_TO_AND_FRO = 2, SPOT_SPREAD = 3 } SpotKind;  // over a burst

typedef enum DrawnAs {
    DRAWN_FACING = 0,
    DRAWN_STRETCHED = 1,  // along the way it goes
    DRAWN_LYING = 2,
    DRAWN_UPRIGHT = 3,
    DRAWN_AS_MESH = 4,
    DRAWN_NOT = 5,        // only its ribbon is
} DrawnAs;

typedef enum FacesWhat { FACES_VIEW = 0, FACES_STAGE = 1, FACES_NODE = 2, FACES_EYE = 3, FACES_WAY = 4 } FacesWhat;

typedef enum ScaledBy { SCALED_BY_ALL = 0, SCALED_BY_NODE = 1, SCALED_WHERE_BORN = 2 } ScaledBy;

typedef struct Source {
    Name name;
    uint32_t node;      // of the effect's
    float seconds;
    uint32_t loops;
    uint32_t on_stage;  // 1: its particles stay on the stage where they were born, 0: they go with the node
    uint32_t scaled;    // one of ScaledBy
    uint32_t most;      // particles at a time
    uint32_t sized_apart, turned_apart;  // 1: each axis has its own
    uint32_t first_burst, bursts;

    uint32_t shape;  // one of ShapeKind
    float angle, length, radius, thick, arc;  // degrees, metres; how much of it is not hollow
    uint32_t round, along;                    // one of SpotKind each
    Vector shape_place, shape_turned, shape_scale;  // degrees
    float carried;   // how much of its node's speed a particle has from birth

    float damp;      // how much of what is too fast is taken off, thirty times a second
    uint32_t octaves;  // of the noise; 0 for none
    float often, octave_weaker, octave_finer;
    uint32_t across, down;  // the pictures of its sheet
    float rounds;           // that it shows them
    uint32_t has_ribbon, ribbon_as_wide;  // as wide as the particle
    uint32_t ribbon_on_stage;  // 1: it stays on the stage where it was left, also if the particle goes with the node: what Unity calls a trail
    uint32_t ribbon_tiled;     // 1: its picture is there once for each metre, 0: once along all of it
    float ribbon_least;     // metres between two of its places
    uint32_t extras[2];     // for the program: 0 nothing, or 1 four numbers, or 2 a colour

    uint32_t drawn;     // one of DrawnAs
    uint32_t furthest_first;  // of its particles
    uint32_t faces;     // one of FacesWhat
    uint32_t as_seen;   // 1: its colours are, and not light
    int32_t order;      // the higher, the later it is drawn
    float by_speed, by_length;  // how it is stretched
    float further;      // metres that it counts as further away than it is, when drawn in turn
    Vector pivot;
    uint32_t streams, stream[MOST_STREAMS];  // what the program is given of each corner, by Unity's numbers
    uint32_t meshes, mesh[MOST_MESHES_USED]; // one of these, by lot
    int32_t material, ribbon_material;       // -1 for none

    Changing numbers[SOURCE_NUMBERS];
    Tint tints[SOURCE_TINTS];
} Source;

typedef struct Effect {
    Name name;
    float seconds;    // until it is let go
    float comes, goes;  // seconds: to be there, and to be gone once it is let go
    Curve coming, going;  // how much of it shows meanwhile; without keys evenly
    uint32_t with_place, with_turn;  // 1: it goes with who began it
    uint32_t as_bone;    // 1: where it hangs on a bone it is turned as that is, and as large; 2: only turned so; 0: it stays upright, turned as they face
    uint32_t first_node, nodes, first_move, moves, first_source, sources;
} Effect;

typedef struct Beginning {
    Name figure;    // whose clip it is
    Name outfit;    // in which alone it begins; empty for any
    Name bone;      // of theirs, on which it hangs; empty: it is where they stand
    Name state;     // of several that play the same clip, in which alone it begins; empty for any
    uint32_t without_state;  // 1: and also when they are not driven by the clip, as one that was picked
    uint32_t clip;  // which name
    float seconds;  // of the clip
    uint32_t effect;
    uint32_t on_camera;  // 1: it goes with the camera that looks, wherever they are, and is turned as that is. It is on no bone then
    Vector from_there;  // it begins so far from there, as it is turned itself
    float flies, slows, flight;  // ahead, metres to the second; how much slower it gets each second; for so many seconds
    uint32_t first_stay, stays;  // it is let go when they go into a clip that is none of these; without any it lasts whatever they do
} Beginning;

// In a clip somebody leaves behind how they are just then, again and again; and each of those fades where it is.
typedef struct AfterImages {
    Name figure;    // whose clip it is
    uint32_t clip;  // which name
    float from, until;    // seconds of the clip
    float every, lasts;   // seconds
    uint32_t most;        // that there are at a time, up to MOST_AFTER_IMAGES
    Curve shows;          // how much of one there is, while it lasts: from 0 to 1, by the share of that
} AfterImages;

// A part of a figure that is drawn as an effect is, such as a flag of light on a weapon. Where it is and how much of it is seen says the character's file (PART_AS_EFFECT);
// the corners of its mesh are that part's vertices, one after the other.
typedef struct Worn {
    Name figure, outfit;  // who wears it, and in which outfit
    Name part;
    uint32_t mesh;
    uint32_t materials, material[MOST_LAID_OVER];  // each is laid over the one before
} Worn;

typedef struct LeftOut {
    Name what;
    Words why;
} LeftOut;

typedef struct EffectsFile {
    void *file;  // null if there is none
    char path[260];  // where it is, or the one that cannot be used; empty if there is none
    const EffectsHead *head;
    const CurveKey *keys;
    const ColourKey *colour_keys;
    const AlphaKey *alpha_keys;
    EffectTexture *textures;
    EffectMesh *meshes;
    Program *programs;
    EffectPass *passes;
    const EffectMaterial *materials;
    const Bone *nodes;  // the parent of each is of its own effect
    const NodeMove *moves;
    const Burst *bursts;
    const Source *sources;
    const Effect *effects;
    const Words *clips;
    const uint32_t *stays;
    const Beginning *beginnings;
    const AfterImages *after_images;
    const Worn *worn;
    const LeftOut *left_out;
} EffectsFile;

// Of the character of that file. False if there is one that cannot be used, and why; if there is none that is no fault.
bool effects_load(const char *character_file, EffectsFile *effects, Reason *why);
void effects_unload(EffectsFile *effects);
