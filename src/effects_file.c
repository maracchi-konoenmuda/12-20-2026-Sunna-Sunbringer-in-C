#include "effects_file.h"

#include "reader.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// The file holds these as they are, so none may have gaps, and all begin at a multiple of 4.
static_assert(sizeof(EffectsHead) == 76 && sizeof(CurveKey) == 28 && sizeof(ColourKey) == 16 && sizeof(AlphaKey) == 8 &&
              sizeof(Changing) == 28 && sizeof(Tint) == 76);
static_assert(sizeof(TextureEdges) == 12 && sizeof(EffectCorner) == 72 && sizeof(EffectMeshHead) == 84 && sizeof(BufferHead) == 12 && sizeof(Moving) == 12 &&
              sizeof(TextureUse) == 12 && sizeof(PassHead) == 64 && sizeof(EffectMaterial) == 76);
static_assert(sizeof(NodeMove) == 20 && sizeof(Burst) == 44 && sizeof(Effect) == 128 && sizeof(Beginning) == 308 && sizeof(AfterImages) == 96 && sizeof(Worn) == 216 && sizeof(LeftOut) == 192);
static_assert(sizeof(Source) == 376 + SOURCE_NUMBERS * sizeof(Changing) + SOURCE_TINTS * sizeof(Tint));

enum { MOST_OF_A_KIND = 1 << 20, LARGEST_BUFFER = 65536, LARGEST_PROGRAM = 1 << 20 };
static const float kFurthest = 1e6f;       // of any number of an effect
static const float kLongestEffect = 20;    // seconds; what is remembered of the past (effects.h) is longer than any effect
static const float kMostAtATime = 2000;    // particles of a source
static const float kShortestRound = 0.05f; // seconds, as in Unity, of a source that goes on and on: each round of it is work

// Whether that many from the first on are among them all.
static bool among(uint32_t first, uint32_t count, uint32_t all) { return first <= all && count <= all - first; }
static bool one_of(int32_t number, uint32_t all) { return number >= -1 && (number < 0 || (uint32_t)number < all); }

static bool good_curve(const EffectsFile *effects, Curve curve)
{
    if (!among(curve.first, curve.count, effects->head->keys))
        return false;
    const CurveKey *keys = effects->keys + curve.first;
    for (uint32_t i = 0; i < curve.count; i++)
        if (!within(&keys[i].at, 4, kFurthest) || !within(&keys[i].weight_before, 2, 1) || keys[i].bends > 7 || (i && keys[i].at < keys[i - 1].at))
            return false;
    return true;
}

static bool good_changing(const EffectsFile *effects, const Changing *changing)
{
    return changing->by <= CHANGES_BETWEEN && within(&changing->most, 2, kFurthest) &&
           good_curve(effects, changing->high) && good_curve(effects, changing->low);
}

static bool good_gradient(const EffectsFile *effects, const Gradient *gradient)
{
    return gradient->kind <= GRADIENT_AS_SEEN && among(gradient->first_colour, gradient->colours, effects->head->colour_keys) &&
           among(gradient->first_alpha, gradient->alphas, effects->head->alpha_keys);
}

static bool good_tint(const EffectsFile *effects, const Tint *tint)
{
    return tint->by <= TINT_ANY_OF && within(tint->from, 8, kFurthest) && good_gradient(effects, &tint->high) && good_gradient(effects, &tint->low);
}

// ---- What they are drawn with ----

static bool read_textures(EffectsFile *effects, Reader *reader)
{
    for (uint32_t i = 0; i < effects->head->textures; i++) {
        EffectTexture *texture = &effects->textures[i];
        const TextureEdges *edges = texture->edges = take(reader, 1, sizeof *edges, "a texture");
        if (!edges || !read_texture(reader, i, &texture->texture))
            return false;
        if (edges->across - 1 > 4 || edges->down - 1 > 4 || edges->smooth > 1)
            return refuse(reader->why, "texture %s goes on in a way that is not known.", texture->texture.head->name.text);
    }
    return true;
}

static bool read_meshes(EffectsFile *effects, Reader *reader)
{
    for (uint32_t i = 0; i < effects->head->meshes; i++) {
        EffectMesh *mesh = &effects->meshes[i];
        const EffectMeshHead *head = mesh->head = take(reader, 1, sizeof *head, "a mesh");
        if (!head || !(mesh->corners = take(reader, head->corners, sizeof *mesh->corners, "a mesh")) ||
            !(mesh->indices = take(reader, head->indices, sizeof *mesh->indices, "a mesh")))
            return false;
        bool good = good_name(&head->name) && head->indices % 3 == 0 && within(&head->size.x, 3, kFurthest) &&
                    within(&mesh->corners[0].place.x, (size_t)head->corners * (sizeof(EffectCorner) / sizeof(float)), kFurthest);
        for (uint32_t k = 0; good && k < head->indices; k++)
            good = mesh->indices[k] < head->corners;
        if (!good)
            return refuse(reader->why, "mesh %u makes no sense.", i);
    }
    return true;
}

static bool read_programs(EffectsFile *effects, Reader *reader)
{
    for (uint32_t i = 0; i < effects->head->programs; i++) {
        const uint32_t *size = take(reader, 1, sizeof *size, "a program");
        if (!size)
            return false;
        if (!*size || *size > LARGEST_PROGRAM)
            return refuse(reader->why, "program %u has no size that can be.", i);
        const uint8_t *bytes = take(reader, (*size + 3) / 4, 4, "a program");
        if (!bytes)
            return false;
        effects->programs[i] = (Program){*size, bytes};
    }
    return true;
}

static bool read_buffer(EffectBuffer *buffer, Reader *reader)
{
    const BufferHead *head = buffer->head = take(reader, 1, sizeof *head, "a pass");
    if (!head)
        return false;
    if (head->slot >= 14 || !head->size || head->size % 16 || head->size > LARGEST_BUFFER)  // Direct3D has as many
        return refuse(reader->why, "a buffer of a program makes no sense.");
    if (!(buffer->bytes = take(reader, head->size, 1, "a pass")) || !(buffer->moving = take(reader, head->moving, sizeof *buffer->moving, "a pass")))
        return false;
    for (uint32_t i = 0; i < head->moving; i++) {
        const Moving *moving = &buffer->moving[i];
        if (moving->kind >= MOVING_KINDS || moving->at % 4 || moving->numbers > 16 || !among(moving->at, moving->numbers * 4, head->size))
            return refuse(reader->why, "a buffer of a program has a number that is not known.");
    }
    return true;
}

static bool read_passes(EffectsFile *effects, Reader *reader)
{
    for (uint32_t i = 0; i < effects->head->passes; i++) {
        EffectPass *pass = &effects->passes[i];
        const PassHead *head = pass->head = take(reader, 1, sizeof *head, "a pass");
        if (!head)
            return false;
        if (head->kind > PASS_BENDS || head->own - 1 > 18 || head->there - 1 > 18 || head->how - 1 > 4 || head->channels > 15 || head->nearer > 8 ||
            head->hides > 1 || !within(&head->pushed, 2, kFurthest) || head->sides - 1 > 2)
            return refuse(reader->why, "pass %u is drawn in a way that is not known.", i);
        for (int k = 0; k < 2; k++) {
            const ProgramUse *use = &head->uses[k];
            if (use->program >= effects->head->programs || use->buffers > MOST_BUFFERS || use->textures > MOST_TEXTURES_USED)
                return refuse(reader->why, "pass %u has a program that is not there.", i);
            for (uint32_t n = 0; n < use->buffers; n++)
                if (!read_buffer(&pass->buffers[k][n], reader))
                    return false;
            const TextureUse *textures = pass->textures[k] = take(reader, use->textures, sizeof *textures, "a pass");
            if (!textures)
                return false;
            for (uint32_t n = 0; n < use->textures; n++)
                if (textures[n].slot >= MOST_TEXTURES_USED ||
                    (textures[n].sampler != NO_SAMPLER && textures[n].sampler >= MOST_TEXTURES_USED) || textures[n].texture < TEXTURE_IS_SHADOW ||
                    textures[n].texture >= (int64_t)effects->head->textures)
                    return refuse(reader->why, "pass %u has a texture that is not there.", i);
        }
    }
    return true;
}

// ---- What they are made of ----

static bool good_burst(const EffectsFile *effects, const Burst *burst)
{
    return within(&burst->at, 1, kFurthest) && burst->times <= 1000 && within(&burst->every, 2, kFurthest) && good_changing(effects, &burst->count);
}

static bool good_source(const EffectsFile *effects, const Source *source, uint32_t nodes)
{
    const EffectsHead *head = effects->head;
    static const uint32_t kShapes = 1u << SHAPE_BALL | 1u << SHAPE_HALF_BALL | 1u << SHAPE_CONE | 1u << SHAPE_BOX | 1u << SHAPE_WHOLE_CONE | 1u << SHAPE_EDGE;
    bool good = good_name(&source->name) && source->node < nodes && within(&source->seconds, 1, kFurthest) && source->loops <= 1 &&
                source->seconds >= (source->loops ? kShortestRound : 0) && source->on_stage <= 1 &&
                source->scaled <= SCALED_WHERE_BORN && source->most <= kMostAtATime && source->sized_apart <= 1 && source->turned_apart <= 1 &&
                among(source->first_burst, source->bursts, head->bursts) &&
                (source->shape == SHAPE_POINT || (source->shape < 32 && kShapes >> source->shape & 1)) && within(&source->angle, 5, kFurthest) &&
                source->round <= SPOT_SPREAD && source->along <= SPOT_SPREAD && within(&source->shape_place.x, 11, kFurthest) && source->octaves <= 4 &&
                within(&source->often, 3, kFurthest) && source->across - 1 < 256 && source->down - 1 < 256 && within(&source->rounds, 1, kFurthest) &&
                source->has_ribbon <= 1 && source->ribbon_as_wide <= 1 && source->ribbon_on_stage <= 1 && source->ribbon_tiled <= 1 && within(&source->ribbon_least, 1, kFurthest) && source->extras[0] <= 2 &&
                source->extras[1] <= 2 && source->drawn <= DRAWN_NOT && source->furthest_first <= 1 && source->faces <= FACES_WAY && source->as_seen <= 1 &&
                within(&source->by_speed, 6, kFurthest) && source->streams <= MOST_STREAMS && source->meshes <= MOST_MESHES_USED &&
                one_of(source->material, head->materials) && one_of(source->ribbon_material, head->materials);
    for (uint32_t i = 0; good && i < source->meshes; i++)
        good = source->mesh[i] < head->meshes;
    for (int i = 0; good && i < SOURCE_NUMBERS; i++)
        good = good_changing(effects, &source->numbers[i]);
    for (int i = 0; good && i < SOURCE_TINTS; i++)
        good = good_tint(effects, &source->tints[i]);
    return good;
}

static bool good_node(const Bone *node, uint32_t number)
{
    Quaternion q = node->built.rotation;
    return good_name(&node->name) && node->parent >= -1 && node->parent < (int32_t)number && (node->parent < 0) == !number &&
           within(&node->built.position.x, 3, kFurthest) && within(&node->built.scale.x, 3, kFurthest) &&
           fabsf(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w - 1) < 0.01f;
}

static bool check_effect(const EffectsFile *effects, const Effect *effect, Reason *why)
{
    const EffectsHead *head = effects->head;
    if (!good_name(&effect->name))
        return refuse(why, "an effect has no proper name.");
    const char *name = effect->name.text;
    if (!(effect->seconds >= 0) || !(effect->comes >= 0) || !(effect->goes >= 0) || !(effect->seconds + effect->goes <= kLongestEffect) ||
        !(effect->comes <= kLongestEffect) || !good_curve(effects, effect->coming) || !good_curve(effects, effect->going))
        return refuse(why, "effect %s does not come and go as it should.", name);
    if (!effect->nodes || !among(effect->first_node, effect->nodes, head->nodes) || !among(effect->first_move, effect->moves, head->moves) ||
        !among(effect->first_source, effect->sources, head->sources))
        return refuse(why, "effect %s has a part that is not there.", name);
    for (uint32_t i = 0; i < effect->nodes; i++)
        if (!good_node(&effects->nodes[effect->first_node + i], i))
            return refuse(why, "effect %s has a node that is nowhere.", name);
    for (uint32_t i = 0; i < effect->moves; i++) {
        const NodeMove *move = &effects->moves[effect->first_move + i];
        if (move->node >= effect->nodes || move->moves > NODE_TURN || move->axis > 2 || !good_curve(effects, move->curve))
            return refuse(why, "effect %s moves a node that is not there.", name);
    }
    for (uint32_t i = 0; i < effect->sources; i++)
        if (!good_source(effects, &effects->sources[effect->first_source + i], effect->nodes))
            return refuse(why, "source %u of effect %s makes no sense.", i, name);
    return true;
}

// Where a camera was before is not kept. So what goes with one is to go with it all the time, with all that it has.
static bool can_go_with_a_camera(const EffectsFile *effects, const Beginning *beginning)
{
    const Effect *effect = &effects->effects[beginning->effect];
    bool goes = beginning->on_camera == 1 && !*beginning->bone.text && effect->with_place && effect->with_turn;
    for (uint32_t i = 0; goes && i < effect->sources; i++) {
        const Source *source = &effects->sources[effect->first_source + i];
        goes = !source->on_stage && !source->ribbon_on_stage;
    }
    return goes;
}

static bool check_beginning(const EffectsFile *effects, const Beginning *beginning)
{
    const EffectsHead *head = effects->head;
    if (!good_name(&beginning->figure) || !good_words(beginning->outfit.text, NAME_SIZE) || !good_words(beginning->bone.text, NAME_SIZE) || !good_words(beginning->state.text, NAME_SIZE) || beginning->clip >= head->clips || !(beginning->seconds >= 0 && beginning->seconds <= kFurthest) ||
        beginning->effect >= head->effects || !within(&beginning->from_there.x, 6, kFurthest) ||
        !among(beginning->first_stay, beginning->stays, head->stays) || (beginning->on_camera && !can_go_with_a_camera(effects, beginning)))
        return false;
    for (uint32_t i = 0; i < beginning->stays; i++)
        if (effects->stays[beginning->first_stay + i] >= head->clips)
            return false;
    return true;
}

static bool good_after_images(const EffectsFile *effects, const AfterImages *images)
{
    return good_name(&images->figure) && images->clip < effects->head->clips && within(&images->from, 4, kFurthest) && images->from >= 0 && images->every > 0 &&
           images->lasts > 0 && images->most <= MOST_AFTER_IMAGES && good_curve(effects, images->shows);
}

static bool good_worn(const EffectsFile *effects, const Worn *worn)
{
    bool good = good_name(&worn->figure) && good_name(&worn->outfit) && good_name(&worn->part) && worn->mesh < effects->head->meshes && worn->materials - 1 < MOST_LAID_OVER;
    for (uint32_t i = 0; good && i < worn->materials; i++)
        good = worn->material[i] < effects->head->materials;
    return good;
}

static bool check_all(const EffectsFile *effects, Reason *why)
{
    const EffectsHead *head = effects->head;
    for (uint32_t i = 0; i < head->colour_keys; i++)
        if (!within(&effects->colour_keys[i].at, 4, kFurthest))
            return refuse(why, "a colour makes no sense.");
    for (uint32_t i = 0; i < head->alpha_keys; i++)
        if (!within(&effects->alpha_keys[i].at, 2, kFurthest))
            return refuse(why, "a colour makes no sense.");
    for (uint32_t i = 0; i < head->materials; i++)
        if (!good_name(&effects->materials[i].name) || !among(effects->materials[i].first_pass, effects->materials[i].passes, head->passes))
            return refuse(why, "material %u makes no sense.", i);
    for (uint32_t i = 0; i < head->bursts; i++)
        if (!good_burst(effects, &effects->bursts[i]))
            return refuse(why, "a burst of particles makes no sense.");
    for (uint32_t i = 0; i < head->effects; i++)
        if (!check_effect(effects, &effects->effects[i], why))
            return false;
    for (uint32_t i = 0; i < head->clips; i++)
        if (!*effects->clips[i].text || !good_words(effects->clips[i].text, WORDS_SIZE))
            return refuse(why, "a clip has no proper name.");
    for (uint32_t i = 0; i < head->beginnings; i++)
        if (!check_beginning(effects, &effects->beginnings[i]))
            return refuse(why, "beginning %u is of an effect or a clip that is not there, or at a place where that cannot be.", i);
    for (uint32_t i = 0; i < head->after_images; i++)
        if (!good_after_images(effects, &effects->after_images[i]))
            return refuse(why, "the after-images of a clip make no sense.");
    for (uint32_t i = 0; i < head->worn; i++)
        if (!good_worn(effects, &effects->worn[i]))
            return refuse(why, "what somebody wears is drawn with something that is not there.");
    for (uint32_t i = 0; i < head->left_out; i++)
        if (!good_name(&effects->left_out[i].what) || !good_words(effects->left_out[i].why.text, WORDS_SIZE))
            return refuse(why, "what is left out has no proper name.");
    return true;
}

// ---- All of it ----

static bool read_effects(EffectsFile *effects, Reader *reader)
{
    const EffectsHead *head = effects->head = take(reader, 1, sizeof *head, "its head");
    if (!head)
        return false;
    const uint32_t *counts = &head->keys;
    for (size_t i = 0; i < sizeof *head / sizeof *counts; i++)
        if (counts[i] > MOST_OF_A_KIND || (size_t)counts[i] * 4 > reader->left)  // nothing in it is smaller than that
            return refuse(reader->why, "it says there is more in it than there is.");
    effects->textures = calloc(head->textures + 1, sizeof *effects->textures);
    effects->meshes = calloc(head->meshes + 1, sizeof *effects->meshes);
    effects->programs = calloc(head->programs + 1, sizeof *effects->programs);
    effects->passes = calloc(head->passes + 1, sizeof *effects->passes);
    if (!effects->textures || !effects->meshes || !effects->programs || !effects->passes)
        return refuse(reader->why, "there is no memory for it.");
#define LIST(name) (effects->name = take(reader, head->name, sizeof *effects->name, "its " #name))
    if (!LIST(keys) || !LIST(colour_keys) || !LIST(alpha_keys) || !read_textures(effects, reader) || !read_meshes(effects, reader) ||
        !read_programs(effects, reader) || !read_passes(effects, reader) || !LIST(materials) || !LIST(nodes) || !LIST(moves) || !LIST(bursts) ||
        !LIST(sources) || !LIST(effects) || !LIST(clips) || !LIST(stays) || !LIST(beginnings) || !LIST(after_images) || !LIST(worn) || !LIST(left_out))
        return false;
#undef LIST
    if (reader->left)
        return refuse(reader->why, "there is more in it than it says.");
    return check_all(effects, reader->why);
}

bool effects_load(const char *character_file, EffectsFile *effects, Reason *why)
{
    *effects = (EffectsFile){};
    const char *ending = strrchr(character_file, '.');
    char path[sizeof effects->path];
    int length = ending ? snprintf(path, sizeof path, "%.*s.effects", (int)(ending - character_file), character_file) : -1;
    if (length < 0 || (size_t)length >= sizeof path)
        return true;
    memcpy(effects->path, path, sizeof path);
    if (!file_is_there(path))
        return true;
    size_t size = 0;
    uint8_t *file = read_data_file(path, &(DataKind){"EFFECTS!", EFFECTS_VERSION, "an effect's"}, &size, why);
    if (file) {
        effects->file = file;
        Reader reader = {file + sizeof(FileHead), size - sizeof(FileHead), why};
        if (!read_effects(effects, &reader))
            effects_unload(effects);
    }
    memcpy(effects->path, path, sizeof path);
    return effects->file;
}

void effects_unload(EffectsFile *effects)
{
    free(effects->textures);
    free(effects->meshes);
    free(effects->programs);
    free(effects->passes);
    free(effects->file);
    *effects = (EffectsFile){};
}
