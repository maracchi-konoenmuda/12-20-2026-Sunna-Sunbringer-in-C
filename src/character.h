// A character's data file: her skeleton, meshes, materials, textures and clips, as tools/extract_character takes them out of the game.
// All that differs between characters is in it.
//
// The file is little-endian and consists of the structures below as they are, each list without gaps:
//     FileHead
//     the character's name, as 64 letters, and how many bones, textures, materials, parts, shapes
//         and clips there are
//     Bone...
//     textures: TextureHead, its bytes, and up to 3 more to make them a multiple of 4
//     Material...
//     parts: PartHead, Vertex..., Joint..., indices, Section...
//     shapes: ShapeHead, Shift...
//     clips: ClipHead, and its tracks: TrackHead and its keys
// Who changes any of it raises CHARACTER_VERSION, and follows in tools/extract_character/Program.cs and tests/made_up.py.
#pragma once

#include "reason.h"
#include "vector.h"

#include <stdint.h>

enum { CHARACTER_VERSION = 3, NAME_SIZE = 64, WORDS_SIZE = 128, NO_MATERIAL = UINT32_MAX };

// How a texture's bytes are to be read, by the numbers Direct3D has for it (DXGI_FORMAT). What is AS_SEEN is sRGB, not light.
typedef enum TextureFormat {
    TEXTURE_RGBA = 28,
    TEXTURE_RGBA_AS_SEEN = 29,
    TEXTURE_BC7 = 98,
    TEXTURE_BC7_AS_SEEN = 99,
} TextureFormat;

// UTF-8, ended by at least one zero.
typedef struct Name {
    char text[NAME_SIZE];
} Name;

typedef struct Words {  // the same, but longer, and there may be none
    char text[WORDS_SIZE];
} Words;

typedef struct FileHead {
    char kind[8];       // "CHARACTR"
    uint32_t version;
    uint32_t length;    // of the whole file, in bytes
    uint32_t checksum;  // CRC-32 of all that follows
} FileHead;

// Where a bone is, as seen from its parent.
typedef struct Placement {
    Vector position;
    Quaternion rotation;
    Vector scale;
} Placement;

typedef struct Bone {
    Name name;
    int32_t parent;   // -1 for none; a parent comes before its children
    Placement built;  // in the pose the character was built in
} Bone;

typedef struct TextureHead {
    Name name;
    uint32_t format;  // one of TextureFormat
    uint32_t width, height;
    uint32_t mips;    // each half the size of the one before
    uint32_t size;    // of all of them, in bytes
} TextureHead;

typedef struct Texture {
    const TextureHead *head;
    const uint8_t *bytes;  // mip after mip, rows without gaps
} Texture;

typedef struct Material {
    Name name;
    int32_t texture;      // its colours; -1 for none: then it is colour alone
    uint32_t laid_over;   // 1 if it lies over what is behind it, as much as its texture's alpha says
    uint32_t both_sides;  // 1 if it is seen from behind too
    float colour[4];      // multiplies the texture
    float piece[4];       // the piece of the texture that is used: width and height, left and first row
} Material;

typedef struct Vertex {
    Vector position;
    float uv[2], back_uv[2];  // into the texture, as seen from the front and from behind
    uint16_t joints[4];       // into the joints of its part
    float weights[4];         // how much each of them carries it; together 1
} Vertex;

// Ties a part to a bone.
typedef struct Joint {
    uint32_t bone;
    Matrix from_mesh;  // from where the vertices are given to how the bone sees them
} Joint;

// Triangles that share a material.
typedef struct Section {
    uint32_t first, count;  // indices
    uint32_t material;      // or NO_MATERIAL: never seen as it is
} Section;

typedef struct PartHead {
    Name name;
    uint32_t shown;  // 1 if it is seen while nothing says otherwise; what is only there at times, such as a weapon, is 0
    uint32_t vertices, joints, indices, sections;  // how many
} PartHead;

typedef struct Part {
    const PartHead *head;
    const Vertex *vertices;
    const Joint *joints;
    const uint32_t *indices;  // clockwise as seen from the front
    const Section *sections;
} Part;

// Something a part can be made to do in itself, such as a face to shut its eyes: some of its vertices are shifted, before any bone
// moves them.
typedef struct ShapeHead {
    Name name;
    uint32_t part;
    uint32_t shifts;  // how many
} ShapeHead;

typedef struct Shift {
    uint32_t vertex;  // of its part
    Vector by;        // for the whole of it
} Shift;

typedef struct Shape {
    const ShapeHead *head;
    const Shift *shifts;
} Shape;

// What a clip is for, so that a key can find it.
typedef enum ClipUse {
    CLIP_STAND = 1,  // while nothing is asked of her
    CLIP_DANCE = 2,  // the first in the file is her first dance, and so on
    CLIP_MOOD = 3,   // a mood's beginning; what comes after it is in then
    CLIP_EXPRESSION = 4,  // for the face alone, to be laid over any other
    CLIP_OTHER = 5,
} ClipUse;

typedef struct ClipHead {
    Words name;   // as the game calls it
    Name plain;   // what the owner is to read
    Name group;   // those of one stand one after the other
    Name button;  // what its button says, if it is to have one
    Words why_not;  // it cannot be played; nothing if it can. It then has neither frames nor tracks
    uint32_t use;
    uint32_t goes_round;  // 1 if at its length it is where it was at 0, and begins again; otherwise it ends there
    int32_t then;         // the clip that comes after it, -1 for none. One that goes round is left for it when she is let go. An expression
                          // has the same face here as it blinks
    uint32_t frames, tracks;  // how many
    float rate;               // frames a second
    float length;             // in seconds; no frame further on than the last one is needed for it
} ClipHead;

typedef enum TrackMoves {
    TRACK_POSITION = 0,  // of a bone, as seen from its parent: 3 numbers to a key
    TRACK_ROTATION = 1,  // 4
    TRACK_SCALE = 2,     // 3
    TRACK_SHAPE = 3,     // how much of a shape there is, from 0 to 1 for the whole: 1. Clips are keyed beyond both, to no effect
    TRACK_WAY = 4,       // where the figure as a whole has gone to on the stage: 3. This and the turn are in the bones as well
    TRACK_TURN = 5,      // how it has turned as a whole: 4
    TRACK_BLINK = 6,     // how far the eyes are shut by a blink, from 0 to 1: 1
} TrackMoves;

typedef struct TrackHead {
    uint32_t moves;   // one of TrackMoves
    uint32_t target;  // which bone or shape; 0 for the others
    uint32_t keys;    // one for each frame, or a single one that holds for all
} TrackHead;

typedef struct Track {
    const TrackHead *head;
    const float *keys;
} Track;

// What a clip has no track for stays as it was built.
typedef struct Clip {
    const ClipHead *head;
    Track *tracks;
} Clip;

typedef struct Character {
    void *file;  // all that is pointed to below lies in it
    const char *name;
    uint32_t bone_count, texture_count, material_count, part_count, shape_count, clip_count;
    const Bone *bones;
    Texture *textures;
    const Material *materials;
    Part *parts;
    Shape *shapes;
    Clip *clips;
} Character;

// Checks all of the file before anything of it is used. If it is not whole, makes no sense or has nothing to be seen, this says why
// and gives nothing.
bool character_load(const char *path, Character *character, Reason *why);
void character_free(Character *character);

// Whether that section of a part is seen, and whether anything of the part is.
bool section_is_seen(const Part *part, const Section *section);
bool part_is_seen(const Part *part);

// Whether any shape is of that part, and a copy of the part's vertices, shifted by so much of each of the character's shapes.
bool part_has_shapes(const Character *character, uint32_t part);
void shifted_vertices(const Character *character, uint32_t part, const float *shapes, Vertex *vertices);

uint32_t numbers_in_key(uint32_t moves);  // of a track that moves this; 0 if there is no such thing
