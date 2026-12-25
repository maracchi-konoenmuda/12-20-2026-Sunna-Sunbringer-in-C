// A character's data file: her skeleton, meshes, materials, textures and clips, as tools/extract_character takes them out of the game.
// All that differs between characters is in it.
//
// The file is little-endian and consists of the structures below as they are, each list without gaps:
//     FileHead
//     the character's name and the outfit's, as 64 letters each; the checksum of the default outfit's file, or 0 in that itself; and how many
//         bones, textures, materials, parts, shapes, clips and cloths there are
//     but in the default outfit's: for each bone, texture, shape and clip which it is in that, or -1
//     Bone...
//     textures, but for those that are in the default outfit's file: TextureHead, its bytes, and up to 3 more to make them a multiple of 4
//     Material...
//     parts: PartHead, Vertex..., Joint..., indices, Section...
//     shapes: ShapeHead, Shift...
//     clips: ClipHead, and its tracks: TrackHead and its keys
//     Felt
//     cloths: ClothHead, ClothPoint..., ClothBody..., ClothSpring..., ClothSway...
//     GazeSettings
//     DrivingHead, driven clips: DrivenHead, its marks, and tracks as a clip has them, Crossing..., WayOut..., Partner..., and if there are driven clips EnergyHead, EnergyChange...
// The character's own file, whose name ends in .character, has the default outfit. Each other one has a file beside it that ends in .outfit
// (NAME.OUTFIT.outfit) and is of use only together with that: a clip which is in both holds only the tracks that are not in the
// default outfit's. Whoever loads it has the whole of it again, as if all lay in one file. Such a clip may be of another length than the default outfit's, if that
// has nothing for it that moves.
// Who changes any of it raises CHARACTER_VERSION, and follows in tools/extract_character/Program.cs and tests/made_up.py.
#pragma once

#include "reason.h"
#include "vector.h"

#include <stddef.h>
#include <stdint.h>

enum { CHARACTER_VERSION = 26, NAME_SIZE = 64, WORDS_SIZE = 128, NO_BONE = UINT32_MAX };
enum { MOST_BONES = 4096, MOST_TEXTURES = 1024, MOST_MATERIALS = 1024, MOST_PARTS = 1024, MOST_SHAPES = 4096, MOST_CLIPS = 4096, MOST_CLOTHS = 1024, MOST_DRIVEN = 256, MOST_WAYS_OUT = 32, MOST_PARTNERS = 256, MOST_ENERGY_CHANGES = 1024 };
enum { NO_MATERIAL = UINT32_MAX, SHADES_FACE = UINT32_MAX - 1 };

// How a texture's bytes are to be read, by the numbers Direct3D has for it (DXGI_FORMAT). What is AS_SEEN is sRGB, not light.
typedef enum TextureFormat {
    TEXTURE_RGBA = 28,
    TEXTURE_RGBA_AS_SEEN = 29,
    TEXTURE_BC6H = 95,  // without negative numbers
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

// How a material is drawn. What uses more than its colours is in src/figure.hlsl.
typedef enum Look {
    LOOK_AS_PAINTED = 0,  // its colours as they are
    LOOK_DRAWN = 1,       // in the game's drawn style: body, clothes and hair
    LOOK_FACE = 2,        // and a face with its brows and mouth
    LOOK_EYES = 3,        // and what lies in its eyes, piece upon piece
} Look;

// What one part of a material's texture is like. Colours are light. The shaders take it as it is: rows of four.
typedef struct Stuff {
    float half_shadow[3], softness;    // the first step of shadow multiplies the colours by this; how softly the steps meet
    float shadow[3];                   // and the second
    uint32_t streaks;                  // 1: its highlight has the shape that is painted for it; 0: a round spot
    float highlight[3], range;         // how far round the light the highlight goes
    float glow[3], streak_softness;
    float line[3], spot;               // what the outline's colour is multiplied by; how large the round spot is
    float rim[3], matcap_opacity;      // the light along its edges
    float sun[3], matcap_strength;     // the hue that light leans to
    float matcap_tint[3];
    uint32_t matcap_blend;             // 0: mixed in, 1: added, 2: overlaid
} Stuff;

enum { STUFFS = 5 };  // the parts a texture may be divided into

typedef struct Material {
    Name name;
    int32_t texture;      // its colours; -1 for none: then it is colour alone
    uint32_t laid_over;   // 1 if it lies over what is behind it, as much as its texture's alpha says
    uint32_t both_sides;  // 1 if it is seen from behind too
    float colour[4];      // multiplies the texture
    float piece[4];       // the piece of the texture that is used: width and height, left and first row
    uint32_t look;        // one of Look. LOOK_AS_PAINTED uses nothing further

    // For LOOK_DRAWN, three more textures, which lie as the first does. docs/look.md says what is painted in all these.
    int32_t normals, made_of, finish;
    int32_t matcaps[STUFFS];    // what each stuff mirrors: a picture of a ball; -1 for none
    uint32_t skin;              // which stuff is skin; STUFFS for none
    uint32_t glows;             // 1 if finish says what shines by itself
    uint32_t matcaps_painted;   // 1 if finish says where the matcaps are seen; 0: everywhere
    float bumps, metallic, glossiness;       // how much of what is painted counts
    float highlights;                        // how bright they are
    float line_width, line_back;  // of the outline: times its usual width, and how far it may be pushed back, in metres
    Stuff stuffs[STUFFS];        // a face has three and eyes one, of which half_shadow, softness, shadow and line count

    int32_t face_map;            // for LOOK_FACE and LOOK_EYES: how far round the light may go before a point is in shadow
    int32_t eye_colours;         // for LOOK_EYES: a table of 16 by 16 colours; each piece of the eyes is multiplied by one
    float nose_line[2];          // how squarely a face has to be looked at for its nose line to be seen: from below, and level
    uint32_t fades;              // for LOOK_DRAWN: 1 if it lets brows and eyes through, as much as finish says
    uint32_t shows_through;      // for LOOK_FACE: 1 if it is seen through what fades

    // For LOOK_DRAWN: so much of its colours shines by itself, whatever the light, where the red of that texture says; -1 for nowhere
    int32_t shines_where;
    float shines[3];
    uint32_t edge_is_own;        // 1 if the light along its edges is this, the same all round and whatever the light,
    float edge[3];               // and not what the light and its stuffs make of it
} Material;

typedef struct Vertex {
    Vector position;
    float uv[2], back_uv[2];  // into the texture, as seen from the front and from behind
    uint16_t joints[4];       // into the joints of its part
    float weights[4];         // how much each of them carries it; together 1
    Vector normal;
    float tangent[4];     // the way u grows; the last is the sign of the way v does
    uint8_t marks[4];     // painted on it for the drawn look: docs/look.md says what
    float line_normal[2]; // the way the outline is pushed, along the tangent and across it
} Vertex;

// Ties a part to a bone.
typedef struct Joint {
    uint32_t bone;
    Matrix from_mesh;  // from where the vertices are given to how the bone sees them
} Joint;

// Triangles that share a material.
typedef struct Section {
    uint32_t first, count;  // indices
    uint32_t material;      // or NO_MATERIAL: never seen as it is; or SHADES_FACE: that too, but the hair's shadow on the face has its form
} Section;

typedef enum PartShown {
    PART_HIDDEN = 0,
    PART_SHOWN = 1,
    PART_IN_FIGHT = 2,  // only in a fight, such as a weapon: which frames of a clip have it (TRACK_SEEN), and how large its bones are there, down to nothing
    PART_CAT = 3,       // the cat in their own model, only in clips that show it: these too have its bones at no size while it is not there
    PART_AS_EFFECT = 4, // as PART_IN_FIGHT, but drawn as an effect is, by the file of those (Worn in effects_file.h), such as a flag of light on a weapon
} PartShown;

typedef struct PartHead {
    Name name;
    uint32_t shown;  // one of PartShown
    uint32_t vertices, joints, indices, sections;  // how many
    uint32_t head;      // the bone that the face it belongs to turns with, or NO_BONE
    Vector faces, top;  // the way that face looks, and the way its top is, as that bone has them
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
    Words why_not;  // it cannot be picked in this outfit; nothing if it can. It then has neither frames nor tracks, unless it can be in another: this
                    // outfit goes along in it (playing.h)
    uint32_t use;
    uint32_t goes_round;  // 1 if at its length it is where it was at 0, and begins again; otherwise it ends there
    int32_t then;         // the clip that comes after it, -1 for none. One that goes round is left for it when she is let go. An expression
                          // has the same face here as it blinks. But an expression may have three parts, as a mood has: one that ends and has the
                          // expression after it is the clip that it comes by, and the one after the expression, if it ends, is then the clip that it
                          // goes by. Of these two the shapes alone count (expression.h)
    uint32_t frames, tracks;  // how many
    float rate;               // frames a second
    float length;             // in seconds; no frame further on than the last one is needed for it
    uint32_t leaves_outfit;   // 1 if the outfit has clips of its own, and none for this one: then what only that outfit has is moved by no key: it swings, or stays as it was built
    Name becomes;             // the form they change into by it, if any: she comes by the clip that is called the same in her file, at the same moment
    float gone_at;            // of such a clip, in seconds: until then they are seen in it, and then only she is
    uint32_t fights;          // 1 if the game plays it in a fight
    uint32_t shows_cat;       // 1 if the game shows the cat in their own model in it. Others may leave it lying somewhere
} ClipHead;

typedef enum TrackMoves {
    TRACK_POSITION = 0,  // of a bone, as seen from its parent: 3 numbers to a key
    TRACK_ROTATION = 1,  // 4
    TRACK_SCALE = 2,     // 3
    TRACK_SHAPE = 3,     // how much of a shape there is, from 0 to 1 for the whole: 1. Clips are keyed beyond both, to no effect
    TRACK_WAY = 4,       // where the figure as a whole has gone to on the stage: 3. This and the turn are in the bones as well
    TRACK_TURN = 5,      // how it has turned as a whole: 4
    TRACK_BLINK = 6,     // how far the eyes are shut by a blink, from 0 to 1: 1
    TRACK_SEEN = 7,      // how much of a part is seen, from each frame until the next: 1, from 0 to 1. Without one all of it is, if it is ever seen in such a clip
    TRACK_CAMERA = 8,    // the game's own camera (shot.h): 9. Where it is as seen from where they stood as the clip began, 3; how it is turned, its z ahead, 4; and
                         // the angle that it sees from the lower to the upper edge, in radians, or 0 once the game no longer looks through it; and 1 while
                         // all that is behind them is dark, or 0. Those two are so from each frame until the next
} TrackMoves;

typedef struct TrackHead {
    uint32_t moves;   // one of TrackMoves
    uint32_t target;  // which bone, shape or part; 0 for the others
    uint32_t keys;    // one for each frame, or a single one that holds for all
} TrackHead;

typedef struct Track {
    const TrackHead *head;
    const float *keys;
} Track;

// What a clip has no track for stays as it was built.
typedef struct Clip {
    const ClipHead *head;
    uint32_t track_count;  // of all; its head has how many stand in its file
    Track *tracks;
} Clip;

// How much of her own movement reaches what swings on her: only so much of that bone's within one of the game's steps
// (swing.c). With more than that all goes along with her, as when she is suddenly elsewhere.
typedef struct Felt {
    uint32_t bone;  // or NO_BONE: all of it is felt
    float way;      // in metres
    float turn;     // in radians
} Felt;

// Something that swings where a clip leaves it still, such as a tail of hair or a skirt, by the settings the game has for it: lines from
// point to point, each of which a bone lies along. What a share is of, and within which time, is in swing.c.
typedef struct ClothHead {
    Name name;  // as the game calls it
    uint32_t points, bodies, springs, sways;  // how many
    float weight;        // how much of its weight it feels
    float sideways, up;  // the shares of the movement of what it hangs on that it goes along with, without swinging,
    float turning;       // and of its turning
} ClothHead;

// One of its bones, or the end of the last one in a line, which is no bone.
typedef struct ClothPoint {
    uint32_t bone;       // of an end: the one it is the end of
    int32_t hangs_from;  // an earlier point of the same cloth; -1 for none: then it stays where the clip has it
    uint32_t is_end;     // 1 if it is one
    Vector end;          // where that is, as seen from the bone
    Vector facing;       // where the bone's flat side faces, as seen from it
    float radius;        // how far it keeps from a body
    float mass;          // which of two neighbours gives way more
    float drop;          // the share of the cloth's weight that it feels
    float slowing;       // the share it loses of the speed it has over against her,
    float follows;       // for which so much of how she moves it counts
    // Of the line to it from what it hangs from, the shares of the way to where it is drawn that it goes:
    float to_pose;       // into the direction the clip gives it,
    float straight;      // in line with the one before,
    float flat;          // into the plane in which its flat side faces,
    float furthest;      // and back if it is further than this from the direction of the clip, in radians:
    float turn_back;     // so much of what is beyond that
} ClothPoint;

// What the points stay out of: round, from one end to the other.
typedef struct ClothBody {
    uint32_t bone;
    Vector a;  // one end, as seen from the bone
    float radius_a;
    Vector b;
    float radius_b;
} ClothBody;

// Holds two points of a cloth as far apart as the clip has them, such as those of a skirt beside one another: the share of the way back that they go
// if they are too far apart, and if they are too near.
typedef struct ClothSpring {
    uint32_t a, b;  // points
    float stretched, squeezed;
} ClothSpring;

// One of its bones sways by itself, for ever: to and fro between two angles, about where the clip has it. Up is the way its flat side faces.
typedef struct ClothSway {
    uint32_t point;
    float seconds;                // from one time to the next
    float up[2], sideways[2];     // from which angle to which, in radians
    float up_starts, side_starts; // at which share of the way there and back again it is at time 0
} ClothSway;

typedef struct Cloth {
    const ClothHead *head;
    const ClothPoint *points;
    const ClothBody *bodies;
    const ClothSpring *springs;
    const ClothSway *sways;
} Cloth;

// How they look at something, by the game's settings for it (LookAtIK): which bones turn to it, how much of the way, and from where on they give
// way again the further round it is, so that they look ahead when it is behind them. All are there, or none.
typedef struct GazeSettings {
    uint32_t neck, head, eyes[2];  // bones, the head on the neck and the eyes in the head; or NO_BONE
    float neck_share, head_share, eyes_share;
    float neck_clamp, head_clamp, eyes_clamp;  // that last part of half a turn: 0.5 for all that is further round than a quarter
} GazeSettings;

// How fast somebody who is driven is asked to go.
typedef enum Pace {
    PACE_WALK = 0,
    PACE_RUN = 1,
    PACE_SPRINT = 2,
    PACES = 3,
} Pace;

// How somebody is driven by keys, by clips of their own; tools/extract_character/Driving.cs finds it all. Angles are radians, lengths
// metres, times seconds.
typedef struct DrivingHead {
    uint32_t clips, crossings;  // how many; without any clip they cannot be driven
    uint32_t ways_out;          // and into how many states of other forms some of these lead
    uint32_t partners;          // and how often another form is seen beside them in one of these
    uint32_t legs[2][4];        // the bones of the left and the right: thigh, calf, foot, ball of the foot, each on the one before
    float quickly[1 + PACES];   // how quickly they come round while they stand or set off, and at each pace: the share of the way to a second,
    float at_most[1 + PACES];   // and no faster than this
    float astray;       // a foot that comes down so far from where the clip has it steps on,
    float left_behind;  // and so does one that they have got so far past,
    float left_far;     // or while the other does so already, so far;
    float step_takes;   // for so long
    float lets_go;      // in which a foot that is up gets most of the way to where the clip has it
    // What goes by their body. Of a foot and its leg:
    float furthest, furthest_turned;  // a foot is kept no further than that from where the clip has it, nor turned further
    float on_the_ground;    // no higher is the ball of one that stands,
    float near_the_ground;  // and below this one that comes down astray begins to step
    float comes_down_in;    // so far above the lowest one that goes lower is slowed
    float lowest_step, highest_step;  // how high a step goes
    float deepest;          // by which the hips give way at most
    float astray_at_rest, turned_at_rest;  // at rest a foot steps that is further than this from where the clip has it, or turned by some times as much
    // And of their clips:
    float sets_off_for;     // so long into one that sets off they turn as from standing
    float turns_back_from, turns_round_from;  // asked to go further round than this, they do so by the clips for it: in their stride, or standing
    float lowest_ball, lowest_ankle;  // how near the ground the clips have them
} DrivingHead;

typedef enum DrivenKind {
    DRIVEN_STANDS = 0,       // the first of them; and of those of a fight, the one they stand by there
    DRIVEN_SETS_OFF = 1,
    DRIVEN_GOES = 2,
    DRIVEN_STOPS = 3,
    DRIVEN_TURNS_BACK = 4,   // in their stride
    DRIVEN_TURNS_ROUND = 5,  // where they stand
    DRIVEN_ACTS = 6,         // they attack or evade: where that takes them is the clip's alone, but for the way they begin it
} DrivenKind;

// One of the clips they are driven by. Its marks are one for each pose, and say which feet are down there and stay: 1 for the left, 2 for
// the right.
typedef struct DrivenHead {
    Name state;           // as the game's controller calls it; in a fight and out of one there can be two of a name
    uint32_t clip;
    uint32_t kind, pace;  // what they do in it, and which pace it belongs to
    uint32_t poses;       // of one that goes round, without its last, which is its first again
    uint32_t tracks;      // how many of its own it has, all TRACK_SEEN: of those parts they count, and not the clip's, as another state may play that too
} DrivenHead;

typedef struct Driven {
    const DrivenHead *head;
    const uint32_t *marks;
    Track *tracks;
} Driven;

// What they are to do next.
typedef enum Wish {
    WISH_STAND = 1,
    WISH_WALK = 2,
    WISH_RUN = 4,
    WISH_SPRINT = 8,
    WISH_TURN_BACK = 16,
    WISH_TURN_LEFT = 32,
    WISH_TURN_RIGHT = 64,
    WISH_STAND_HOLDING = 128,  // to stand, but the key for evading is kept down: in a fight alone
} Wish;

// What can be asked of them by a key that is pressed once. What each says to the game's controller is in tools/extract_character/Fighting.cs.
typedef enum Press {
    PRESS_ATTACK = 1,
    PRESS_EVADE = 2,
    PRESS_SPECIAL = 4,
    PRESS_EX_SPECIAL = 8,
    PRESS_SECOND_EX_SPECIAL = 16,
    PRESS_COUNTER = 32,
    PRESS_ULTIMATE = 64,
    PRESS_CHAIN_ATTACK = 128,
    PRESS_HEAVY_BLOW = 256,  // that they meet: by a key of its own
    PRESS_ALL = 511,           // that a crossing can be for
    PRESS_WHICHEVER_SPECIAL = 512,  // of the three the second EX special attack if it is open to them, or else the first if there is enough for it, or else the special attack (energy.h)
} Press;

// What else has to be so for a crossing: that takes no press but for the last.
typedef enum Only {
    ONLY_HOLDING_ATTACK = 1,  // the key to attack is kept down
    ONLY_NOT_MASHING = 2,     // it was not pressed just now: who presses it again and again stays in the clip for longer
    ONLY_WHO_WAS_BEFORE = 4,  // it leads to the form who was there before them, by a key that is pressed
    ONLY_ALL = 7,
} Only;

// A place where one of the driven clips can be left for another. They stand by the clip they leave, and by the pose they leave it at.
// Where they leave one clip for another, as the game's controller has it (Unity's transition). Those of one clip are in the order the game
// tries them: the first that may be taken is.
typedef struct Crossing {
    uint32_t from;         // which clip,
    uint32_t first, last;  // from which pose of it to which,
    uint32_t played;       // once so many poses of it have been played since they went into it,
    uint32_t when;         // for which wishes,
    uint32_t pressed;      // and only once this was pressed: one of Press, or 0 for nothing
    uint32_t to;           // another; or, counted on after the last of the clips, a way out
    uint32_t exits;        // 1: only just as that pose, the first, is passed
    uint32_t only;         // bits of Only that have to be so
    float start, by;       // they go into the other so many seconds in, and so many more for each second they were into this one
    float blend;           // seconds over which the one is mixed into the other
} Crossing;

// Into another of their forms, who shares neither bones nor clips with them: she is there at once, in that state, and they are gone.
typedef struct WayOut {
    Name form, state;
} WayOut;

// Another of their forms is seen beside them while they are in that state of a fight, by a clip of hers that begins as theirs does or at a later moment of it, from
// where they stood as theirs began or so far from there, facing as they did.
typedef struct Partner {
    uint32_t driven;  // in which of the driven clips
    Name form;
    Words clip;
    float from, until;  // while so many seconds of theirs are over: from the first number to the second
    float begins;       // at so many her clip does
    float aside, ahead; // metres, to the right and forwards as they faced
} Partner;

// What their special attacks cost (energy.h).
typedef struct EnergyHead {
    Name called;       // as the game calls it
    uint32_t changes;
    uint32_t open_for;  // by which bit the second EX special attack is open to them
    float most, a_second;  // how much there can be, and how much comes back in a fight. All of it is 0 for who has none
    float needs;       // from so much on the key brings the first EX special attack
    float at_first, again_after;  // what they have at once as a fight begins, and after how many seconds again
} EnergyHead;

// So many seconds into one of the driven clips.
typedef struct EnergyChange {
    uint32_t driven;
    uint32_t opens, shuts;  // the second EX special attack, for whom these bits are
    float seconds;
    float by;          // so much they earn, or it takes, if below 0
    float opens_for;   // seconds; 0 for as long as it takes
} EnergyChange;

// A character in one of their outfits.
typedef struct Character {
    void *file;  // all that is pointed to below lies in it, or in that of the default outfit
    uint32_t checksum;
    const char *name, *outfit;
    const int32_t *bone_in_default, *texture_in_default, *shape_in_default, *clip_in_default;  // null in the default outfit itself
    TrackHead *borrowed;  // of the tracks that are the default outfit's: they name its bones and shapes by other numbers
    uint32_t bone_count, texture_count, material_count, part_count, shape_count, clip_count, cloth_count;
    const Bone *bones;
    Texture *textures;
    const Material *materials;
    Part *parts;
    Shape *shapes;
    Clip *clips;
    const Felt *felt;
    Cloth *cloths;
    const GazeSettings *gaze;
    const DrivingHead *driving;
    Driven *driven;
    const Crossing *crossings;
    const WayOut *ways_out;
    const Partner *partners;
    const EnergyHead *energy;  // null for who is not driven
    const EnergyChange *energy_changes;
    bool *put_away;    // of each bone, whether a clip of a fight puts away by it what is seen in one alone
    bool *of_cat;      // and whether only the cat in their own model hangs on it,
    bool *of_weapons;  // or only what is seen in a fight alone
} Character;

// What a file is to say of itself in its FileHead, and in words: "a character's".
typedef struct DataKind {
    const char *kind;
    uint32_t version;
    const char *whose;
} DataKind;

// Reads a file that begins with a FileHead, to be freed by the caller; null if it is not whole or not of that kind, and why.
uint8_t *read_data_file(const char *path, const DataKind *kind, size_t *size, Reason *why);

// Whether such a texture is packed: 16 bytes for every 4 x 4.
bool is_packed(uint32_t format);

// How many bytes a texture has by its size and format; 0 if it can be none.
uint64_t size_of_texture(const TextureHead *head);

// Checks all of the file before anything of it is used. If it is not whole, makes no sense or has nothing to be seen, this says why
// and gives nothing. An outfit's is loaded with the default outfit, which stays for as long as it does.
bool character_load(const char *path, const Character *defaults, Character *character, Reason *why);
// The same from a whole file of the default outfit that lies in memory, such as within another, and stays with whoever has it.
bool character_take(const uint8_t *file, size_t size, Character *character, Reason *why);
void character_free(Character *character);

// What is seen besides what always is: any of these together.
typedef enum SeenToo {
    SEEN_IN_FIGHT = 1,
    SEEN_CAT = 2,  // the one in their own model
} SeenToo;

// Whether that section of a part is ever seen, and whether anything of the part is, with these seen too.
bool section_is_seen(const Part *part, const Section *section, uint32_t too);
bool part_is_seen(const Part *part, uint32_t too);
bool character_has_cat(const Character *character);  // in their own model

// Whether it is seen with its bones there, if the clip has it seen now: one that is not always seen is not while none of them has any size.
bool part_is_there(const Part *part, bool seen, const Matrix *places, uint32_t too);

// Whether any shape is of that part, and a copy of the part's vertices, shifted by so much of each of the character's shapes.
bool part_has_shapes(const Character *character, uint32_t part);
void shifted_vertices(const Character *character, uint32_t part, const float *shapes, Vertex *vertices);

uint32_t numbers_in_key(uint32_t moves);  // of a track that moves this; 0 if there is no such thing
