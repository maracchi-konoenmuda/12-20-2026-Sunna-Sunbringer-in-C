#include "character.h"

#include "reader.h"

#include <windows.h>

#include <inttypes.h>
#include <stdlib.h>
#include <string.h>

// The file holds these as they are, so none may have gaps, and all begin at a multiple of 4.
static_assert(sizeof(FileHead) == 20 && sizeof(Bone) == 108 && sizeof(TextureHead) == 84 && sizeof(Material) == 876);
static_assert(sizeof(Vertex) == 92 && sizeof(Joint) == 52 && sizeof(Section) == 12 && sizeof(PartHead) == 112);
static_assert(sizeof(ShapeHead) == 72 && sizeof(Shift) == 16 && sizeof(ClipHead) == 556 && sizeof(TrackHead) == 12);
static_assert(sizeof(Felt) == 12 && sizeof(ClothHead) == 96 && sizeof(ClothPoint) == 76 && sizeof(ClothBody) == 36 && sizeof(ClothSpring) == 16 &&
              sizeof(ClothSway) == 32);
static_assert(sizeof(DrivingHead) == 160 && sizeof(Partner) == 216 && sizeof(WayOut) == 128 && sizeof(DrivenHead) == 84 && sizeof(Crossing) == 48);

enum { LARGEST_TEXTURE = 16384 };
static const float kMostEnergy = 100000;
static const float kFarthest = 1000;  // metres; also the most that anything is scaled by
static const uint32_t kMostPlayed = 100000;  // poses of a clip played before they may leave it
static const float kLongestBlend = 10;       // seconds over which one clip is mixed into another
static const float kFastest = 1000;     // frames a second
static const float kNarrowest = 0.01f, kWidest = 3;  // radians that a camera sees from the lower to the upper edge
static const float kFarthestRound = 10000;  // of a texture that goes on and on: the game has some vertices 1111 of it off
static const float kShortest = 0.001f;  // seconds

// Eight bytes at a time, each by a table of its own: byte by byte it took most of the time in which the viewer opens, as the files are large.
static uint32_t checksum_of(const uint8_t *bytes, size_t size)
{
    uint32_t tables[8][256];  // what a byte comes to with so many more after it
    for (uint32_t i = 0; i < 256; i++) {
        tables[0][i] = i;
        for (int bit = 0; bit < 8; bit++)
            tables[0][i] = tables[0][i] >> 1 ^ (tables[0][i] & 1 ? 0xEDB88320u : 0);
    }
    for (int after = 1; after < 8; after++)
        for (uint32_t i = 0; i < 256; i++)
            tables[after][i] = tables[after - 1][i] >> 8 ^ tables[0][tables[after - 1][i] & 255];
    uint32_t sum = UINT32_MAX;
    size_t at = 0;
    for (; size - at >= 8; at += 8) {
        uint32_t next = 0;
        for (int i = 0; i < 4; i++)
            next ^= tables[7 - i][(sum >> 8 * i ^ bytes[at + i]) & 255] ^ tables[3 - i][bytes[at + 4 + i]];
        sum = next;
    }
    for (; at < size; at++)
        sum = sum >> 8 ^ tables[0][(sum ^ bytes[at]) & 255];
    return ~sum;
}

static bool check_bones(const Character *character, Reason *why)
{
    for (uint32_t i = 0; i < character->bone_count; i++) {
        const Bone *bone = &character->bones[i];
        if (!good_name(&bone->name))
            return refuse(why, "bone %u has no proper name.", i);
        if (bone->parent < -1 || bone->parent >= (int32_t)i)
            return refuse(why, "bone %s hangs from a bone that does not come before it.", bone->name.text);
        Quaternion q = bone->built.rotation;
        float length = q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w;
        if (!within(&bone->built.position.x, 3, kFarthest) || !within(&bone->built.scale.x, 3, kFarthest) ||
            !(fabsf(length - 1) < 0.01f))
            return refuse(why, "bone %s is nowhere.", bone->name.text);
    }
    return true;
}

bool is_packed(uint32_t format) { return format == TEXTURE_BC6H || format == TEXTURE_BC7 || format == TEXTURE_BC7_AS_SEEN; }

uint64_t size_of_texture(const TextureHead *head)
{
    bool blocks = is_packed(head->format);
    if (!blocks && head->format != TEXTURE_RGBA && head->format != TEXTURE_RGBA_AS_SEEN)
        return 0;
    if (!head->width || !head->height || head->width > LARGEST_TEXTURE || head->height > LARGEST_TEXTURE ||
        (blocks && (head->width % 4 || head->height % 4)))
        return 0;
    if (!head->mips || head->mips > 31 || (max(head->width, head->height) >> (head->mips - 1)) == 0)
        return 0;
    uint64_t size = 0;
    for (uint32_t mip = 0; mip < head->mips; mip++) {
        uint64_t width = max(head->width >> mip, 1), height = max(head->height >> mip, 1);
        size += blocks ? (width + 3) / 4 * ((height + 3) / 4) * 16 : width * height * 4;
    }
    return size;
}

static bool read_textures(Character *character, const Character *defaults, Reader *reader)
{
    for (uint32_t i = 0; i < character->texture_count; i++) {
        if (defaults && character->texture_in_default[i] >= 0) {
            character->textures[i] = defaults->textures[character->texture_in_default[i]];
            continue;
        }
        if (!read_texture(reader, i, &character->textures[i]))
            return false;
    }
    return true;
}

static bool no_such_texture(const Character *character, int32_t texture)
{
    return texture < -1 || (texture >= 0 && (uint32_t)texture >= character->texture_count);
}

static bool check_stuff(const Stuff *stuff)
{
    // All but the two choices are numbers.
    return stuff->streaks <= 1 && stuff->matcap_blend <= 2 && within(stuff->half_shadow, 7, kFarthest) &&
           within(stuff->highlight, 23, kFarthest);
}

// The same for faces and eyes, of whose stuffs only the first few are used.
static bool check_face(const Character *character, const Material *material, Reason *why)
{
    bool eyes = material->look == LOOK_EYES;
    if (material->texture < 0 || material->face_map < 0 || no_such_texture(character, material->face_map) ||
        (eyes && (material->eye_colours < 0 || no_such_texture(character, material->eye_colours))))
        return refuse(why, "material %s has a texture that is not there.", material->name.text);
    bool good = material->shows_through <= 1 && within(&material->line_width, 2, kFarthest) && within(material->nose_line, 2, kFarthest);
    for (int i = 0; i < STUFFS; i++)
        good = good && check_stuff(&material->stuffs[i]);
    return good || refuse(why, "material %s makes no sense.", material->name.text);
}

static bool check_look(const Character *character, const Material *material, Reason *why)
{
    if (material->look > LOOK_EYES)
        return refuse(why, "material %s is drawn in a way that is not known.", material->name.text);
    if (material->look == LOOK_AS_PAINTED)
        return true;
    if (material->look != LOOK_DRAWN)
        return check_face(character, material, why);
    bool missing = material->texture < 0 || material->normals < 0 || material->made_of < 0 || material->finish < 0 ||
                   no_such_texture(character, material->normals) || no_such_texture(character, material->made_of) ||
                   no_such_texture(character, material->finish) || no_such_texture(character, material->shines_where);
    bool good = material->skin <= STUFFS && material->glows <= 1 && material->matcaps_painted <= 1 && material->fades <= 1 && !(material->fades && material->laid_over) &&
                within(&material->bumps, 6, kFarthest) && within(material->shines, 3, kFarthest) && material->edge_is_own <= 1 &&
                within(material->edge, 3, kFarthest);
    for (int i = 0; i < STUFFS; i++) {
        missing = missing || no_such_texture(character, material->matcaps[i]);
        good = good && check_stuff(&material->stuffs[i]);
    }
    if (missing)
        return refuse(why, "material %s has a texture that is not there.", material->name.text);
    return good || refuse(why, "material %s makes no sense.", material->name.text);
}

static bool check_materials(const Character *character, Reason *why)
{
    for (uint32_t i = 0; i < character->material_count; i++) {
        const Material *material = &character->materials[i];
        if (!good_name(&material->name))
            return refuse(why, "material %u has no proper name.", i);
        if (no_such_texture(character, material->texture))
            return refuse(why, "material %s has a texture that is not there.", material->name.text);
        if (material->laid_over > 1 || material->both_sides > 1 || !within(material->colour, 4, kFarthest) ||
            !within(material->piece, 4, kFarthest))
            return refuse(why, "material %s makes no sense.", material->name.text);
        if (!check_look(character, material, why))
            return false;
    }
    return true;
}

static bool is_one_long(const float *way)
{
    return fabsf(way[0] * way[0] + way[1] * way[1] + way[2] * way[2] - 1) < 0.01f;
}

static bool check_vertices(const Part *part, Reason *why)
{
    for (uint32_t i = 0; i < part->head->vertices; i++) {
        const Vertex *vertex = &part->vertices[i];
        float all = 0;
        bool good = within(&vertex->position.x, 3, kFarthest) && within(vertex->uv, 2, kFarthestRound) &&
                    within(vertex->back_uv, 2, kFarthestRound) && within(vertex->line_normal, 2, kFarthest) &&
                    is_one_long(&vertex->normal.x) && is_one_long(vertex->tangent) && fabsf(vertex->tangent[3]) == 1;
        for (int k = 0; k < 4; k++) {
            good = good && vertex->joints[k] < part->head->joints && vertex->weights[k] >= 0;
            all += vertex->weights[k];
        }
        if (!good || !(fabsf(all - 1) < 0.01f))
            return refuse(why, "vertex %u of part %s hangs on nothing, or is nowhere.", i, part->head->name.text);
    }
    return true;
}

static bool check_part(const Character *character, const Part *part, Reason *why)
{
    const PartHead *head = part->head;
    if (head->head != NO_BONE &&
        (head->head >= character->bone_count || !is_one_long(&head->faces.x) || !is_one_long(&head->top.x)))
        return refuse(why, "part %s belongs to a face that is not there.", head->name.text);
    for (uint32_t i = 0; i < head->joints; i++)
        if (part->joints[i].bone >= character->bone_count || !within(part->joints[i].from_mesh.row[0], 12, kFarthest))
            return refuse(why, "part %s hangs on a bone that is not there.", head->name.text);
    if (!check_vertices(part, why))
        return false;
    for (uint32_t i = 0; i < head->indices; i++)
        if (part->indices[i] >= head->vertices)
            return refuse(why, "part %s has a triangle with a corner that is not there.", head->name.text);
    for (uint32_t i = 0; i < head->sections; i++) {
        const Section *section = &part->sections[i];
        if (section->first > head->indices || section->count > head->indices - section->first || section->count % 3)
            return refuse(why, "part %s has triangles that are not there.", head->name.text);
        if (section->material != NO_MATERIAL && section->material != SHADES_FACE && section->material >= character->material_count)
            return refuse(why, "part %s has a material that is not there.", head->name.text);
    }
    return true;
}

static bool read_parts(Character *character, Reader *reader)
{
    for (uint32_t i = 0; i < character->part_count; i++) {
        Part *part = &character->parts[i];
        const PartHead *head = part->head = take(reader, 1, sizeof *head, "a part");
        if (!head)
            return false;
        if (!good_name(&head->name) || head->shown > PART_AS_EFFECT)
            return refuse(reader->why, "part %u makes no sense.", i);
        if (!(part->vertices = take(reader, head->vertices, sizeof *part->vertices, "a part")) ||
            !(part->joints = take(reader, head->joints, sizeof *part->joints, "a part")) ||
            !(part->indices = take(reader, head->indices, sizeof *part->indices, "a part")) ||
            !(part->sections = take(reader, head->sections, sizeof *part->sections, "a part")) ||
            !check_part(character, part, reader->why))
            return false;
    }
    return true;
}

static bool read_shapes(Character *character, Reader *reader)
{
    for (uint32_t i = 0; i < character->shape_count; i++) {
        Shape *shape = &character->shapes[i];
        const ShapeHead *head = shape->head = take(reader, 1, sizeof *head, "a shape");
        if (!head)
            return false;
        if (!good_name(&head->name) || head->part >= character->part_count)
            return refuse(reader->why, "shape %u is of nothing.", i);
        if (!(shape->shifts = take(reader, head->shifts, sizeof *shape->shifts, "a shape")))
            return false;
        for (uint32_t k = 0; k < head->shifts; k++)
            if (shape->shifts[k].vertex >= character->parts[head->part].head->vertices ||
                !within(&shape->shifts[k].by.x, 3, kFarthest))
                return refuse(reader->why, "shape %s shifts what is not there, or to nowhere.", head->name.text);
    }
    return true;
}

uint32_t numbers_in_key(uint32_t moves)
{
    switch (moves) {
    case TRACK_POSITION:
    case TRACK_SCALE:
    case TRACK_WAY:
        return 3;
    case TRACK_ROTATION:
    case TRACK_TURN:
        return 4;
    case TRACK_SHAPE:
    case TRACK_BLINK:
    case TRACK_SEEN:
        return 1;
    case TRACK_CAMERA:
        return 9;
    default:
        return 0;
    }
}

// How many things there are that such a track can move.
static uint32_t targets_of(const Character *character, uint32_t moves)
{
    return moves == TRACK_SEEN ? character->part_count : moves == TRACK_SHAPE ? character->shape_count : moves < TRACK_SHAPE ? character->bone_count : 1;
}

static bool read_track(const Character *character, const ClipHead *clip, Track *track, Reader *reader)
{
    const TrackHead *head = track->head = take(reader, 1, sizeof *head, "a clip");
    if (!head)
        return false;
    uint32_t numbers = numbers_in_key(head->moves);
    if (!numbers || head->target >= targets_of(character, head->moves))
        return refuse(reader->why, "clip %s moves what is not there.", clip->name.text);
    if (head->keys != 1 && head->keys != clip->frames)
        return refuse(reader->why, "clip %s has not a key for each of its frames.", clip->name.text);
    if (!(track->keys = take(reader, head->keys, numbers * sizeof *track->keys, "a clip")))
        return false;
    for (uint32_t i = 0; i < head->keys; i++) {
        const float *key = &track->keys[(size_t)i * numbers];
        bool good = within(key, numbers, kFarthest);
        if (good && head->moves == TRACK_SEEN)
            good = *key >= 0 && *key <= 1;
        if (good && head->moves == TRACK_CAMERA)
            good = (key[7] == 0 || (key[7] >= kNarrowest && key[7] <= kWidest)) && (key[8] == 0 || key[8] == 1);
        const float *turn = numbers == 4 ? key : &key[3];
        if (good && numbers >= 4)
            good = fabsf(turn[0] * turn[0] + turn[1] * turn[1] + turn[2] * turn[2] + turn[3] * turn[3] - 1) < 0.01f;
        if (!good)
            return refuse(reader->why, "clip %s leads nowhere at frame %u.", clip->name.text, i);
    }
    return true;
}

// Whether a clip's head says what can be, as far as can be told without the other clips.
static bool good_clip(const ClipHead *head)
{
    return *head->name.text && good_words(head->name.text, WORDS_SIZE) && good_name(&head->plain) && good_name(&head->group) &&
           good_words(head->button.text, NAME_SIZE) && good_words(head->why_not.text, WORDS_SIZE) && head->use >= CLIP_STAND &&
           head->use <= CLIP_OTHER && head->goes_round <= 1 && head->leaves_outfit <= 1 && head->fights <= 1 && head->shows_cat <= 1 &&
           (head->use != CLIP_STAND || (head->goes_round && head->then < 0)) &&
           good_words(head->becomes.text, NAME_SIZE) && (*head->becomes.text ? head->gone_at > 0 && head->gone_at <= head->length : head->gone_at == 0);
}

// Which of the outfit's things each of the default outfit's is; -1 for none.
static int32_t *find_worn(const int32_t *in_default, uint32_t count, uint32_t default_count)
{
    int32_t *worn = malloc(((size_t)default_count + 1) * sizeof *worn);
    for (uint32_t i = 0; worn && i < default_count; i++)
        worn[i] = -1;
    for (uint32_t i = 0; worn && i < count; i++)
        if (in_default[i] >= 0)
            worn[in_default[i]] = (int32_t)i;
    return worn;
}

static bool has_track(const Clip *clip, uint32_t count, uint32_t moves, uint32_t target)
{
    for (uint32_t i = 0; i < count; i++)
        if (clip->tracks[i].head->moves == moves && clip->tracks[i].head->target == target)
            return true;
    return false;
}

// Gives the clip of an outfit what the default outfit's has besides, of all that both have; what it says of parts is of others there. Its tracks come after
// its own. False if they have keys for other frames: a clip of another length than the default outfit's has to have all of its own that changes.
static bool borrow_tracks(Clip *clip, const Clip *from, const int32_t *bones, const int32_t *shapes, uint32_t *count, TrackHead **heads)
{
    uint32_t own = *count;
    for (uint32_t i = 0; i < from->track_count; i++) {
        const Track *track = &from->tracks[i];
        TrackHead head = *track->head;
        int32_t target = head.moves == TRACK_SHAPE ? shapes[head.target] : head.moves < TRACK_SHAPE ? bones[head.target] : (int32_t)head.target;
        if (target < 0 || head.moves == TRACK_SEEN || has_track(clip, own, head.moves, (uint32_t)target))
            continue;
        if (head.keys > 1 && head.keys != clip->head->frames)
            return false;
        head.target = (uint32_t)target;
        **heads = head;
        clip->tracks[(*count)++] = (Track){(*heads)++, track->keys};
    }
    return true;
}

static bool goes_with(const ClipHead *clip, const ClipHead *other)
{
    return clip->goes_round == other->goes_round && clip->use == other->use && !strcmp(clip->name.text, other->name.text) && !clip->frames == !other->frames;
}

// Makes the clips of an outfit whole.
static bool borrow_clips(Character *character, const Character *defaults, Reason *why)
{
    size_t most = 0;
    for (uint32_t i = 0; i < character->clip_count; i++) {
        int32_t which = character->clip_in_default[i];
        if (which < 0)
            continue;
        if (!goes_with(character->clips[i].head, defaults->clips[which].head))
            return refuse(why, "clip %s is not that of the default outfit.", character->clips[i].head->name.text);
        most += defaults->clips[which].track_count;
    }
    int32_t *bones = find_worn(character->bone_in_default, character->bone_count, defaults->bone_count);
    int32_t *shapes = find_worn(character->shape_in_default, character->shape_count, defaults->shape_count);
    TrackHead *heads = character->borrowed = malloc((most + 1) * sizeof *heads);
    bool good = bones && shapes && heads, fits = true;
    for (uint32_t i = 0; good && fits && i < character->clip_count; i++) {
        Clip *clip = &character->clips[i];
        const Clip *from = character->clip_in_default[i] < 0 ? nullptr : &defaults->clips[character->clip_in_default[i]];
        if (!from || !from->track_count)
            continue;
        Track *tracks = realloc(clip->tracks, ((size_t)clip->track_count + from->track_count) * sizeof *tracks);
        good = tracks;
        if (good) {
            clip->tracks = tracks;
            fits = borrow_tracks(clip, from, bones, shapes, &clip->track_count, &heads) ||
                   refuse(why, "clip %s has not all of its own that moves, and is not as long as that of the default outfit.", clip->head->name.text);
        }
    }
    free(bones);
    free(shapes);
    if (!fits)
        return false;
    return good || refuse(why, "there is no memory for it.");
}

// What comes after a clip can be played, and comes to an end: after it there is at most one more.
static bool check_then(const Character *character, Reason *why)
{
    for (uint32_t i = 0; i < character->clip_count; i++) {
        const Clip *clip = &character->clips[i];
        int32_t next = clip->head->then;
        for (int after = 0; next != -1; after++) {
            if (next < 0 || (uint32_t)next >= character->clip_count || after == 2 || *character->clips[next].head->why_not.text)
                return refuse(why, "clip %s is followed by what cannot be.", clip->head->name.text);
            next = character->clips[next].head->then;
        }
    }
    return true;
}

static bool read_clips(Character *character, const Character *defaults, Reader *reader)
{
    for (uint32_t i = 0; i < character->clip_count; i++) {
        Clip *clip = &character->clips[i];
        const ClipHead *head = clip->head = take(reader, 1, sizeof *head, "a clip");
        if (!head)
            return false;
        if (!good_clip(head))
            return refuse(reader->why, "clip %u makes no sense.", i);
        if (*head->why_not.text) {
            if (head->then != -1 || head->use == CLIP_STAND || (head->tracks && !head->frames))
                return refuse(reader->why, "clip %s cannot be played, and yet can.", head->name.text);
            if (!head->frames)
                continue;
        }
        if (!head->frames || !(head->rate > 0 && head->rate <= kFastest) || !(head->length >= kShortest) ||
            !((double)head->length * head->rate < head->frames))
            return refuse(reader->why, "clip %s has not as many frames as it is long.", head->name.text);
        if (head->tracks > reader->left / sizeof(TrackHead))
            return refuse(reader->why, "it ends in the middle of a clip.");
        clip->tracks = calloc((size_t)head->tracks + 1, sizeof *clip->tracks);
        if (!clip->tracks)
            return refuse(reader->why, "there is no memory for it.");
        for (uint32_t k = 0; k < head->tracks; k++)
            if (!read_track(character, head, &clip->tracks[k], reader))
                return false;
        clip->track_count = head->tracks;
    }
    if (defaults && !borrow_clips(character, defaults, reader->why))
        return false;
    return check_then(character, reader->why);
}

// Whether these are all shares of something: from none of it to less than all.
static bool shares(const float *numbers, size_t count)
{
    for (size_t i = 0; i < count; i++)
        if (!(numbers[i] >= 0 && numbers[i] < 1))
            return false;
    return true;
}

static bool hangs_below(const Character *character, uint32_t bone, uint32_t above)
{
    int32_t at = character->bones[bone].parent;
    while (at >= 0 && (uint32_t)at != above)
        at = character->bones[at].parent;
    return at >= 0;
}

static bool good_point(const Character *character, const Cloth *cloth, uint32_t number)
{
    const ClothPoint *point = &cloth->points[number];
    if (point->bone >= character->bone_count || point->hangs_from < -1 || point->hangs_from >= (int32_t)number || point->is_end > 1 ||
        !within(&point->end.x, 3, kFarthest) || !within(&point->facing.x, 3, kFarthest) || !within(&point->radius, 3, kFarthest) ||
        point->radius < 0 || !(point->mass >= 0.001f) || !shares(&point->slowing, 1) || !within(&point->follows, 1, 1) ||
        !shares(&point->to_pose, 3) || !(point->furthest > 0 && point->furthest < 4) || !shares(&point->turn_back, 1))
        return false;
    if (point->hangs_from < 0)
        return !point->is_end;
    const ClothPoint *before = &cloth->points[point->hangs_from];
    if (before->is_end)
        return false;
    return point->is_end ? point->bone == before->bone : hangs_below(character, point->bone, before->bone);
}

// A bone sways that something hangs from, and not the end of one.
static bool good_sway(const Cloth *cloth, const ClothSway *sway)
{
    return sway->point < cloth->head->points && !cloth->points[sway->point].is_end && sway->seconds >= kShortest && sway->seconds <= kFarthest &&
           within(sway->up, 6, 4);
}

static bool read_cloths(Character *character, Reader *reader)
{
    const Felt *felt = character->felt = take(reader, 1, sizeof *felt, "what is felt of her movement");
    if (!felt)
        return false;
    if ((felt->bone != NO_BONE && felt->bone >= character->bone_count) || !within(&felt->way, 2, kFarthest) || felt->way < 0 || felt->turn < 0)
        return refuse(reader->why, "what is felt of her movement makes no sense.");
    for (uint32_t i = 0; i < character->cloth_count; i++) {
        Cloth *cloth = &character->cloths[i];
        const ClothHead *head = cloth->head = take(reader, 1, sizeof *head, "what swings");
        if (!head)
            return false;
        if (!good_name(&head->name) || !within(&head->weight, 4, kFarthest))
            return refuse(reader->why, "cloth %u makes no sense.", i);
        if (!(cloth->points = take(reader, head->points, sizeof *cloth->points, "what swings")) ||
            !(cloth->bodies = take(reader, head->bodies, sizeof *cloth->bodies, "what swings")) ||
            !(cloth->springs = take(reader, head->springs, sizeof *cloth->springs, "what swings")) ||
            !(cloth->sways = take(reader, head->sways, sizeof *cloth->sways, "what swings")))
            return false;
        for (uint32_t k = 0; k < head->points; k++)
            if (!good_point(character, cloth, k))
                return refuse(reader->why, "point %u of cloth %s cannot swing as it says.", k, head->name.text);
        for (uint32_t k = 0; k < head->bodies; k++)
            if (cloth->bodies[k].bone >= character->bone_count || !within(&cloth->bodies[k].a.x, 8, kFarthest) ||
                cloth->bodies[k].radius_a < 0 || cloth->bodies[k].radius_b < 0)
                return refuse(reader->why, "cloth %s keeps out of what is not there.", head->name.text);
        for (uint32_t k = 0; k < head->springs; k++)
            if (cloth->springs[k].a >= head->points || cloth->springs[k].b >= head->points || cloth->springs[k].a == cloth->springs[k].b ||
                !shares(&cloth->springs[k].stretched, 2))
                return refuse(reader->why, "cloth %s ties together what is not there.", head->name.text);
        for (uint32_t k = 0; k < head->sways; k++)
            if (!good_sway(cloth, &cloth->sways[k]))
                return refuse(reader->why, "sway %u of cloth %s makes no sense.", k, head->name.text);
    }
    return true;
}

static bool read_gaze(Character *character, Reader *reader)
{
    const GazeSettings *gaze = character->gaze = take(reader, 1, sizeof *gaze, "how they look at something");
    if (!gaze)
        return false;
    const uint32_t *eyes = gaze->eyes;
    if (gaze->neck == NO_BONE && gaze->head == NO_BONE && eyes[0] == NO_BONE && eyes[1] == NO_BONE)
        return true;
    if (gaze->neck >= character->bone_count || gaze->head >= character->bone_count || eyes[0] >= character->bone_count ||
        eyes[1] >= character->bone_count || !hangs_below(character, gaze->head, gaze->neck) || !hangs_below(character, eyes[0], gaze->head) ||
        !hangs_below(character, eyes[1], gaze->head) || !shares(&gaze->neck_share, 6))
        return refuse(reader->why, "how they look at something makes no sense.");
    return true;
}

// Each bone of a leg hangs on the one before it.
static bool good_legs(const Character *character, const DrivingHead *head)
{
    for (int side = 0; side < 2; side++)
        for (int i = 0; i < 4; i++) {
            uint32_t bone = head->legs[side][i];
            if (bone >= character->bone_count || character->bones[bone].parent != (i ? (int32_t)head->legs[side][i - 1] : character->bones[bone].parent))
                return false;
        }
    int32_t on = character->bones[head->legs[0][0]].parent;
    return on >= 0 && on == character->bones[head->legs[1][0]].parent;
}

static bool good_driving(const DrivingHead *head)
{
    const float *numbers = head->quickly;
    for (size_t i = 0; i < offsetof(DrivingHead, lowest_ball) / sizeof(float) - offsetof(DrivingHead, quickly) / sizeof(float); i++)
        if (!(numbers[i] >= 0.001f && numbers[i] <= kFarthest))
            return false;
    return within(&head->lowest_ball, 2, kFarthest);
}

static bool read_driven(Character *character, uint32_t number, Reader *reader)
{
    Driven *driven = &character->driven[number];
    const DrivenHead *head = driven->head = take(reader, 1, sizeof *head, "how they are driven");
    if (!head || !(driven->marks = take(reader, head->poses, sizeof *driven->marks, "how they are driven")))
        return false;
    if (!good_name(&head->state) || head->clip >= character->clip_count || !head->poses || head->kind > DRIVEN_ACTS || head->pace >= PACES)
        return refuse(reader->why, "driven clip %u makes no sense.", number);
    const ClipHead *clip = character->clips[head->clip].head;
    if (number == 0 ? head->kind != DRIVEN_STANDS || clip->fights : head->kind == DRIVEN_STANDS && !(clip->fights && clip->goes_round))
        return refuse(reader->why, "by driven clip %u nobody can stand.", number);
    bool round = clip->goes_round;
    // As many poses as it is long: one that goes round has none for its end, which is its beginning.
    bool as_long = fabsf(clip->length * clip->rate - (float)(head->poses - !round)) <= 0.5f;
    if (head->poses > clip->frames || !as_long || (number == 0 && clip->use != CLIP_STAND))
        return refuse(reader->why, "driven clip %s cannot be as it says.", clip->name.text);
    if (head->tracks > character->part_count)
        return refuse(reader->why, "driven clip %u makes no sense.", number);
    if (!(driven->tracks = calloc((size_t)head->tracks + 1, sizeof *driven->tracks)))
        return refuse(reader->why, "there is no memory for it.");
    for (uint32_t i = 0; i < head->tracks; i++) {
        if (!read_track(character, clip, &driven->tracks[i], reader))
            return false;
        if (driven->tracks[i].head->moves != TRACK_SEEN)
            return refuse(reader->why, "driven clip %u makes no sense.", number);
    }
    return true;
}

// The pose of the clip it leads into, from that pose of the one it leaves.
static uint32_t entry_of(const Character *character, const Crossing *crossing, uint32_t at)
{
    const ClipHead *from = character->clips[character->driven[crossing->from].head->clip].head;
    const ClipHead *to = character->clips[character->driven[crossing->to].head->clip].head;
    uint32_t poses = character->driven[crossing->to].head->poses;
    float pose = floorf((crossing->start + crossing->by * (float)at / from->rate) * to->rate + 1e-3f);
    if (to->goes_round)
        pose = fmodf(fmodf(pose, (float)poses) + (float)poses, (float)poses);
    return (uint32_t)fminf(fmaxf(pose, 0), (float)(poses - 1));
}

// Whether a crossing is taken from that pose as soon as they are there, with none of its clip played, and no key pressed for it. One that leads out is not: then it is another who goes on.
static bool taken_at_once(const Character *character, const Crossing *crossing, uint32_t at, uint32_t wishes)
{
    return crossing->to < character->driving->clips && crossing->when & wishes && !crossing->pressed && !crossing->played && crossing->first <= at && at <= crossing->last && (!crossing->exits || at == crossing->first);
}

// Whether they could go over from one driven clip into another without end while no time passes: from where a crossing takes them another
// leads on at once, and so on back to the first. What they are to do does not change meanwhile, but for what it takes to turn them that way.
static bool goes_over_for_ever(const Character *character, uint32_t wishes, const uint32_t *first, uint32_t *ways, uint32_t *next)
{
    const DrivingHead *head = character->driving;
    uint32_t poses = first[head->clips], open = 0, done = 0;
    memset(ways, 0, poses * sizeof *ways);  // so many lead to each pose from one that has not been looked at
    for (uint32_t i = 0; i < head->crossings; i++) {
        const Crossing *crossing = &character->crossings[i];
        for (uint32_t at = crossing->first; at <= crossing->last; at++)
            if (taken_at_once(character, crossing, at, wishes))
                ways[first[crossing->to] + entry_of(character, crossing, at)]++;
    }
    for (uint32_t i = 0; i < poses; i++)
        if (!ways[i])
            next[open++] = i;
    for (; done < open; done++) {
        uint32_t from = 0, to = head->clips;
        while (to - from > 1)  // which clip it is of
            *(first[from + (to - from) / 2] <= next[done] ? &from : &to) = from + (to - from) / 2;
        uint32_t at = next[done] - first[from];
        for (uint32_t i = 0; i < head->crossings; i++) {
            const Crossing *crossing = &character->crossings[i];
            if (crossing->from != from || !taken_at_once(character, crossing, at, wishes))
                continue;
            uint32_t there = first[crossing->to] + entry_of(character, crossing, at);
            if (!--ways[there])
                next[open++] = there;
        }
    }
    return done < poses;
}

static bool check_crossings(const Character *character, Reason *why)
{
    static const uint32_t kTogether[] = {WISH_STAND, WISH_STAND_HOLDING, WISH_WALK | WISH_TURN_LEFT | WISH_TURN_RIGHT, WISH_RUN | WISH_TURN_BACK, WISH_SPRINT | WISH_TURN_BACK};
    uint32_t clips = character->driving->clips, first[MOST_DRIVEN + 1] = {};  // the number of the first pose of each clip, among all
    for (uint32_t i = 0; i < clips; i++)
        first[i + 1] = first[i] + character->driven[i].head->poses;
    uint32_t *ways = calloc(first[clips], 2 * sizeof *ways);
    if (!ways)
        return refuse(why, "there is no memory for it.");
    bool good = true;
    for (size_t i = 0; i < sizeof kTogether / sizeof *kTogether; i++)
        good = good && !goes_over_for_ever(character, kTogether[i], first, ways, ways + first[clips]);
    free(ways);
    return good || refuse(why, "driven by it, they would go from clip to clip without end.");
}

static bool read_energy(Character *character, Reader *reader)
{
    const EnergyHead *head = character->energy = take(reader, 1, sizeof *head, "what their special attacks cost");
    if (!head)
        return false;
    bool has = head->most > 0;
    if (!good_words(head->called.text, NAME_SIZE) || head->changes > MOST_ENERGY_CHANGES || !within(&head->most, 5, kMostEnergy) || head->most < 0 || head->a_second < 0 || head->needs < 0 ||
        head->at_first < 0 || head->again_after < 0 || (!has && head->changes) || (has && !*head->called.text))
        return refuse(reader->why, "what their special attacks cost makes no sense.");
    if (!(character->energy_changes = take(reader, head->changes, sizeof *character->energy_changes, "what their special attacks cost")))
        return false;
    for (uint32_t i = 0; i < head->changes; i++) {
        const EnergyChange *change = &character->energy_changes[i];
        if (change->driven >= character->driving->clips || !within(&change->seconds, 3, kMostEnergy) || change->seconds < 0 || change->opens_for < 0)
            return refuse(reader->why, "change %u of what their special attacks cost is never.", i);
    }
    return true;
}

static bool read_driving(Character *character, Reader *reader)
{
    const DrivingHead *head = character->driving = take(reader, 1, sizeof *head, "how they are driven");
    if (!head)
        return false;
    if (!head->clips && !head->crossings && !head->ways_out && !head->partners)
        return true;
    if (!head->clips || head->clips > MOST_DRIVEN || head->ways_out > MOST_WAYS_OUT || head->partners > MOST_PARTNERS || !good_legs(character, head) || !good_driving(head))
        return refuse(reader->why, "how they are driven makes no sense.");
    if (!(character->driven = calloc(head->clips, sizeof *character->driven)))
        return refuse(reader->why, "there is no memory for it.");
    for (uint32_t i = 0; i < head->clips; i++)
        if (!read_driven(character, i, reader))
            return false;
    if (!(character->crossings = take(reader, head->crossings, sizeof *character->crossings, "how they are driven")))
        return false;
    for (uint32_t i = 0; i < head->crossings; i++) {
        const Crossing *crossing = &character->crossings[i], *before = i ? crossing - 1 : crossing;
        if (crossing->from >= head->clips || crossing->to >= head->clips + head->ways_out || crossing->first > crossing->last ||
            crossing->last >= character->driven[crossing->from].head->poses || crossing->played > kMostPlayed || !crossing->when ||
            crossing->when >= WISH_STAND_HOLDING * 2 || crossing->pressed > PRESS_ALL || crossing->pressed & (crossing->pressed - 1) || crossing->exits > 1 || (crossing->exits && crossing->first != crossing->last) ||
            crossing->only > ONLY_ALL || ((crossing->pressed || crossing->exits) && crossing->only & ~ONLY_WHO_WAS_BEFORE) ||
            (crossing->only & ONLY_WHO_WAS_BEFORE && (!crossing->pressed || crossing->to < head->clips)) ||
            !within(&crossing->start, 2, kFarthest) || !(crossing->blend >= 0 && crossing->blend <= kLongestBlend) || crossing->from < before->from)
            return refuse(reader->why, "crossing %u leads nowhere.", i);
    }
    if (!(character->ways_out = take(reader, head->ways_out, sizeof *character->ways_out, "how they are driven")))
        return false;
    for (uint32_t i = 0; i < head->ways_out; i++)
        if (!good_name(&character->ways_out[i].form) || !good_name(&character->ways_out[i].state))
            return refuse(reader->why, "way out %u leads nowhere.", i);
    if (!(character->partners = take(reader, head->partners, sizeof *character->partners, "how they are driven")))
        return false;
    for (uint32_t i = 0; i < head->partners; i++) {
        const Partner *partner = &character->partners[i];
        if (partner->driven >= head->clips || !good_name(&partner->form) || !*partner->clip.text || !good_words(partner->clip.text, WORDS_SIZE) ||
            !(partner->until > 0 && partner->until <= kFarthest) || !(partner->from >= 0 && partner->from < partner->until) ||
            !(partner->begins >= 0 && partner->begins <= partner->from) || !within(&partner->aside, 2, kFarthest))
            return refuse(reader->why, "partner %u is nobody, or is never there.", i);
    }
    if (!read_energy(character, reader))
        return false;
    return check_crossings(character, reader->why);
}

bool section_is_seen(const Part *part, const Section *section, uint32_t too)
{
    uint32_t how = part->head->shown;
    bool shown = how == PART_SHOWN || (how == PART_IN_FIGHT && too & SEEN_IN_FIGHT) || (how == PART_CAT && too & SEEN_CAT);
    return shown && section->count && section->material != NO_MATERIAL && section->material != SHADES_FACE;
}

bool part_is_seen(const Part *part, uint32_t too)
{
    for (uint32_t i = 0; i < part->head->sections; i++)
        if (section_is_seen(part, &part->sections[i], too))
            return true;
    return false;
}

bool character_has_cat(const Character *character)
{
    for (uint32_t i = 0; i < character->part_count; i++)
        if (part_is_seen(&character->parts[i], SEEN_CAT) && !part_is_seen(&character->parts[i], 0))
            return true;
    return false;
}

static const float kNoSize = 0.01f;    // a clip has what is put away at nothing, or at a ten-thousandth of its size
static const float kBeneath = -0.2f;   // metres: or it has the cat in their own model beneath the ground, where the plain stage hides it and the other does not

bool part_is_there(const Part *part, bool seen, const Matrix *places, uint32_t too)
{
    if (!seen || !part_is_seen(part, too) || part->head->shown == PART_SHOWN)
        return seen && part_is_seen(part, too);
    for (uint32_t i = 0; i < part->head->joints; i++)
        for (int axis = 0; axis < 3; axis++) {
            const Matrix *bone = &places[part->joints[i].bone];
            if (part->head->shown == PART_CAT && bone->row[1][3] < kBeneath)
                break;
            if (fabsf(bone->row[0][axis]) + fabsf(bone->row[1][axis]) + fabsf(bone->row[2][axis]) > kNoSize)
                return true;
        }
    return false;
}

bool part_has_shapes(const Character *character, uint32_t part)
{
    for (uint32_t i = 0; i < character->shape_count; i++)
        if (character->shapes[i].head->part == part)
            return true;
    return false;
}

void shifted_vertices(const Character *character, uint32_t part, const float *shapes, Vertex *vertices)
{
    memcpy(vertices, character->parts[part].vertices, character->parts[part].head->vertices * sizeof *vertices);
    for (uint32_t i = 0; i < character->shape_count; i++) {
        const Shape *shape = &character->shapes[i];
        if (shape->head->part != part || !shapes[i])
            continue;
        for (uint32_t k = 0; k < shape->head->shifts; k++) {
            Vector *position = &vertices[shape->shifts[k].vertex].position;
            *position = sum(*position, scaled(shape->shifts[k].by, shapes[i]));
        }
    }
}

static bool anything_to_see(const Character *character)
{
    for (uint32_t i = 0; i < character->part_count; i++)
        if (part_is_seen(&character->parts[i], 0))
            return true;
    return false;
}

static bool has_no_size(const Track *track)  // at some moment
{
    for (uint32_t i = 0; i < track->head->keys; i++)
        if (fmaxf(fabsf(track->keys[3 * i]), fmaxf(fabsf(track->keys[3 * i + 1]), fabsf(track->keys[3 * i + 2]))) < kNoSize)
            return true;
    return false;
}

// The bones on which something hangs that is shown otherwise than that, and what those hang on.
static void find_others(const Character *character, PartShown shown, bool *others)
{
    for (uint32_t i = 0; i < character->part_count; i++)
        for (uint32_t k = 0; character->parts[i].head->shown != shown && k < character->parts[i].head->joints; k++)
            others[character->parts[i].joints[k].bone] = true;
    for (uint32_t i = character->bone_count; i-- > 0;)
        if (others[i] && character->bones[i].parent >= 0)
            others[character->bones[i].parent] = true;
}

// The bones on which something hangs that is shown so, and nothing of the others.
static void find_own(const Character *character, PartShown shown, const bool *others, bool *own)
{
    for (uint32_t i = 0; i < character->part_count; i++)
        for (uint32_t k = 0; character->parts[i].head->shown == shown && k < character->parts[i].head->joints; k++)
            for (int32_t bone = (int32_t)character->parts[i].joints[k].bone; bone >= 0 && !others[bone]; bone = character->bones[bone].parent)
                own[bone] = true;
}

// The bones by which the clips of a fight put away what is seen in one alone: such a clip gives them no size, and nothing else hangs on them. And all of
// that, and of the cat in their own model.
static bool find_what_comes_and_goes(Character *character, Reason *why)
{
    bool *others = calloc((size_t)character->bone_count + 1, sizeof *others), *not_cat = calloc((size_t)character->bone_count + 1, sizeof *not_cat);
    character->put_away = calloc((size_t)character->bone_count + 1, sizeof *character->put_away);
    character->of_cat = calloc((size_t)character->bone_count + 1, sizeof *character->of_cat);
    character->of_weapons = calloc((size_t)character->bone_count + 1, sizeof *character->of_weapons);
    if (!others || !not_cat || !character->put_away || !character->of_cat || !character->of_weapons) {
        free(others);
        free(not_cat);
        return refuse(why, "there is no memory for it.");
    }
    find_others(character, PART_IN_FIGHT, others);
    find_others(character, PART_CAT, not_cat);
    find_own(character, PART_IN_FIGHT, others, character->of_weapons);
    find_own(character, PART_CAT, not_cat, character->of_cat);
    free(not_cat);
    for (uint32_t i = 0; i < character->clip_count; i++) {
        const Clip *clip = &character->clips[i];
        for (uint32_t k = 0; clip->head->fights && k < clip->track_count; k++) {
            const Track *track = &clip->tracks[k];
            if (track->head->moves == TRACK_SCALE && !others[track->head->target] && has_no_size(track))
                character->put_away[track->head->target] = true;
        }
    }
    free(others);
    return true;
}

// Which things of the default outfit an outfit's are: each is only one of them.
static const int32_t *take_in_default(Reader *reader, uint32_t count, uint32_t default_count)
{
    const int32_t *in_default = take(reader, count, sizeof *in_default, "what it has of the default outfit");
    bool *there = calloc((size_t)default_count + 1, sizeof *there);
    bool good = in_default && there;
    for (uint32_t i = 0; good && i < count; i++) {
        int32_t which = in_default[i];
        good = which >= -1 && which < (int32_t)default_count && !(which >= 0 && there[which]);
        if (good && which >= 0)
            there[which] = true;
    }
    if (in_default && !good)
        refuse(reader->why, there ? "it has something of the default outfit that is not there." : "there is no memory for it.");
    free(there);
    return good ? in_default : nullptr;
}

static bool read_what_is_in_default(Character *character, const Character *defaults, Reader *reader)
{
    return (character->bone_in_default = take_in_default(reader, character->bone_count, defaults->bone_count)) &&
           (character->texture_in_default = take_in_default(reader, character->texture_count, defaults->texture_count)) &&
           (character->shape_in_default = take_in_default(reader, character->shape_count, defaults->shape_count)) &&
           (character->clip_in_default = take_in_default(reader, character->clip_count, defaults->clip_count));
}

// Somebody goes over from one outfit into another while they are driven: so both have to be driven alike. And whoever opens a way out in one opens that of the same number in all.
static bool check_driven_alike(const Character *character, const Character *defaults, Reason *why)
{
    bool good = character->driving->clips == defaults->driving->clips && character->driving->ways_out == defaults->driving->ways_out;
    for (uint32_t i = 0; good && i < character->driving->clips; i++)
        good = character->driven[i].head->kind == defaults->driven[i].head->kind && character->driven[i].head->pace == defaults->driven[i].head->pace &&
               !strcmp(character->driven[i].head->state.text, defaults->driven[i].head->state.text);
    for (uint32_t i = 0; good && i < character->driving->ways_out; i++)
        good = !strcmp(character->ways_out[i].form.text, defaults->ways_out[i].form.text) && !strcmp(character->ways_out[i].state.text, defaults->ways_out[i].state.text);
    return good || refuse(why, "in it they are driven otherwise than in the default outfit.");
}

// All of what stands behind the file's head.
static bool read_character(Character *character, const Character *defaults, Reader *reader)
{
    const Name *name = take(reader, 2, sizeof *name, "its name");
    const uint32_t *of = name ? take(reader, 1, sizeof *of, "its first numbers") : nullptr;
    const uint32_t *counts = of ? take(reader, 7, sizeof *counts, "its first numbers") : nullptr;
    if (!counts)
        return false;
    if (!good_name(name) || !good_name(&name[1]))
        return refuse(reader->why, "nobody is named in it.");
    if (!defaults && *of)
        return refuse(reader->why, "it is that of an outfit, and not of a character.");
    if (defaults && (*of != defaults->checksum || strcmp(name->text, defaults->name)))
        return refuse(reader->why, "it was not made together with the file of the default outfit.");
    if (counts[0] > MOST_BONES || counts[1] > MOST_TEXTURES || counts[2] > MOST_MATERIALS || counts[3] > MOST_PARTS ||
        counts[4] > MOST_SHAPES || counts[5] > MOST_CLIPS || counts[6] > MOST_CLOTHS)
        return refuse(reader->why, "it claims to hold more than any character has.");
    character->name = name->text;
    character->outfit = name[1].text;
    character->bone_count = counts[0];
    character->texture_count = counts[1];
    character->material_count = counts[2];
    character->part_count = counts[3];
    character->shape_count = counts[4];
    character->clip_count = counts[5];
    character->cloth_count = counts[6];
    character->textures = calloc((size_t)character->texture_count + 1, sizeof *character->textures);
    character->parts = calloc((size_t)character->part_count + 1, sizeof *character->parts);
    character->shapes = calloc((size_t)character->shape_count + 1, sizeof *character->shapes);
    character->clips = calloc((size_t)character->clip_count + 1, sizeof *character->clips);
    character->cloths = calloc((size_t)character->cloth_count + 1, sizeof *character->cloths);
    if (!character->textures || !character->parts || !character->shapes || !character->clips || !character->cloths)
        return refuse(reader->why, "there is no memory for it.");

    if (defaults && !read_what_is_in_default(character, defaults, reader))
        return false;
    if (!(character->bones = take(reader, character->bone_count, sizeof *character->bones, "the bones")) ||
        !check_bones(character, reader->why) || !read_textures(character, defaults, reader) ||
        !(character->materials = take(reader, character->material_count, sizeof *character->materials, "the materials")) ||
        !check_materials(character, reader->why) || !read_parts(character, reader) ||
        !read_shapes(character, reader) || !read_clips(character, defaults, reader) || !find_what_comes_and_goes(character, reader->why) || !read_cloths(character, reader) ||
        !read_gaze(character, reader) || !read_driving(character, reader) ||
        (defaults && !check_driven_alike(character, defaults, reader->why)))
        return false;
    if (reader->left)
        return refuse(reader->why, "there is more in it than belongs there.");
    return anything_to_see(character) || refuse(reader->why, "nothing of %s is to be seen.", character->name);
}

// The whole file, to be freed by the caller; null if it cannot be read.
static uint8_t *read_file(const char *path, size_t *size, Reason *why)
{
    wchar_t wide[MAX_PATH];
    HANDLE file = INVALID_HANDLE_VALUE;
    if (MultiByteToWideChar(CP_UTF8, 0, path, -1, wide, MAX_PATH))
        file = CreateFileW(wide, GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    LARGE_INTEGER length;
    if (file == INVALID_HANDLE_VALUE || !GetFileSizeEx(file, &length)) {
        refuse(why, "it cannot be opened (error %lu).", GetLastError());
        if (file != INVALID_HANDLE_VALUE)
            CloseHandle(file);
        return nullptr;
    }
    uint8_t *bytes = nullptr;
    DWORD read = 0;
    if (length.QuadPart > INT32_MAX)
        refuse(why, "it is larger than any character's file is.");
    else if (!(bytes = malloc((size_t)length.QuadPart + 1)))
        refuse(why, "there is no memory for it.");
    else if (!ReadFile(file, bytes, (DWORD)length.QuadPart, &read, nullptr) || read != (DWORD)length.QuadPart) {
        refuse(why, "it cannot be read to its end (error %lu).", GetLastError());
        free(bytes);
        bytes = nullptr;
    }
    CloseHandle(file);
    *size = read;
    return bytes;
}

static bool check_head(const uint8_t *file, size_t size, const DataKind *kind, Reason *why)
{
    const FileHead *head = (const FileHead *)file;
    if (size < sizeof *head || memcmp(head->kind, kind->kind, sizeof head->kind))
        return refuse(why, "it is not %s data file.", kind->whose);
    if (head->version != kind->version)
        return refuse(why, "it is of version %" PRIu32 ", and this viewer reads version %" PRIu32 ". Make it anew.", head->version,
            kind->version);
    if (size < head->length)
        return refuse(why, "it is cut off: %zu of its %" PRIu32 " bytes are there.", size, head->length);
    if (size > head->length)
        return refuse(why, "there is more in it than belongs there.");
    if (checksum_of(file + sizeof *head, size - sizeof *head) != head->checksum)
        return refuse(why, "it is damaged: its checksum is wrong.");
    return true;
}

uint8_t *read_data_file(const char *path, const DataKind *kind, size_t *size, Reason *why)
{
    uint8_t *file = read_file(path, size, why);
    if (file && !check_head(file, *size, kind, why)) {
        free(file);
        file = nullptr;
    }
    return file;
}

static const DataKind kCharacter = {"CHARACTR", CHARACTER_VERSION, "a character's"};

// The file is whole, and stays where it is.
static bool read_whole(const uint8_t *file, size_t size, const Character *defaults, Character *character, Reason *why)
{
    character->checksum = ((const FileHead *)file)->checksum;
    Reader reader = {file + sizeof(FileHead), size - sizeof(FileHead), why};
    if (read_character(character, defaults, &reader))
        return true;
    character_free(character);
    return false;
}

bool character_load(const char *path, const Character *defaults, Character *character, Reason *why)
{
    *character = (Character){};
    size_t size = 0;
    uint8_t *file = read_data_file(path, &kCharacter, &size, why);
    if (!file)
        return false;
    character->file = file;
    return read_whole(file, size, defaults, character, why);
}

bool character_take(const uint8_t *file, size_t size, Character *character, Reason *why)
{
    *character = (Character){};
    return check_head(file, size, &kCharacter, why) && read_whole(file, size, nullptr, character, why);
}

void character_free(Character *character)
{
    for (uint32_t i = 0; character->clips && i < character->clip_count; i++)
        free(character->clips[i].tracks);
    free(character->clips);
    free(character->borrowed);
    free(character->cloths);
    for (uint32_t i = 0; character->driven && i < character->driving->clips; i++)
        free(character->driven[i].tracks);
    free(character->driven);
    free(character->put_away);
    free(character->of_cat);
    free(character->of_weapons);
    free(character->shapes);
    free(character->textures);
    free(character->parts);
    free(character->file);
    *character = (Character){};
}
