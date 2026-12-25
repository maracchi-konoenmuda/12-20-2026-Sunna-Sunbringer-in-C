#include "outside.h"

#include <stdlib.h>

static const float kClear = 0.05f;  // metres it keeps from them; more than what is cut off right before the camera (figure.hlsl)
static const float kSlope = 2;      // what is this much further aside than that may be twice as much further out than the camera
static const float kEnough = 0.002f;  // metres: more closely it need not be known

bool outside_create(const Character *character, Outside *outside)
{
    size_t vertices = 0, most = 0;
    for (uint32_t i = 0; i < character->part_count; i++) {
        size_t of_part = character->parts[i].head->vertices;
        vertices += of_part;
        most = part_has_shapes(character, i) && of_part > most ? of_part : most;
    }
    *outside = (Outside){
        .character = character,
        .places = malloc((vertices + 1) * sizeof *outside->places),
        .shifted = malloc((most + 1) * sizeof *outside->shifted),
    };
    if (outside->places && outside->shifted)
        return true;
    outside_free(outside);
    return false;
}

void outside_free(Outside *outside)
{
    free(outside->places);
    free(outside->shifted);
    *outside = (Outside){};
}

void outside_moved(Outside *outside) { outside->known = false; }

static void find_places(Outside *outside, const Pose *pose)
{
    Vector *next = outside->places, all = {};
    for (uint32_t i = 0; i < outside->character->part_count; i++) {
        const Part *part = &outside->character->parts[i];
        if (!part_is_seen(part, 0) || !pose_has_size(pose, part))
            continue;
        const Vertex *vertices = part->vertices;
        if (part_has_shapes(outside->character, i)) {
            shifted_vertices(outside->character, i, pose->shapes, outside->shifted);
            vertices = outside->shifted;
        }
        for (uint32_t k = 0; k < part->head->vertices; k++)
            all = sum(all, *next++ = pose_point(pose, part, &vertices[k]));
    }
    outside->middle = scaled(all, 1 / fmaxf((float)(next - outside->places), 1));
    outside->known = true;
}

typedef struct Ray {
    Vector point, way;
} Ray;

// How far out the camera has to be for that one place.
static float needed(const Ray *ray, Vector place)
{
    Vector from = from_to(ray->point, place);
    float out = along(from, ray->way);
    float aside = sqrtf(fmaxf(along(from, from) - out * out, 0));
    return out + kClear - kSlope * fmaxf(aside - kClear, 0);
}

// The same for a whole triangle, if that is more than so far. What is needed changes no faster from place to place than by sqrt(1 + kSlope^2)
// times the way between them: so most triangles are done with by a look at their middle, and the others are divided into four.
static float needed_for(const Ray *ray, Vector a, Vector b, Vector c, float so_far)
{
    Vector middle = scaled(sum(sum(a, b), c), 1 / 3.0f);
    float reach = fmaxf(fmaxf(length_of(from_to(middle, a)), length_of(from_to(middle, b))), length_of(from_to(middle, c))) * sqrtf(1 + kSlope * kSlope);
    float here = needed(ray, middle);
    if (!(here + reach > so_far))
        return so_far;
    if (reach < kEnough)
        return here + reach;
    Vector ab = scaled(sum(a, b), 0.5f), bc = scaled(sum(b, c), 0.5f), ca = scaled(sum(c, a), 0.5f);
    so_far = needed_for(ray, ab, bc, ca, fmaxf(so_far, here));
    so_far = needed_for(ray, a, ab, ca, so_far);
    so_far = needed_for(ray, ab, b, bc, so_far);
    return needed_for(ray, ca, bc, c, so_far);
}

// How far that way from the point all of them ends, if that is more than so far.
static float far_end(const Outside *outside, const Pose *pose, Vector point, Vector way, float so_far)
{
    Ray ray = {point, way};
    const Vector *places = outside->places;
    for (uint32_t i = 0; i < outside->character->part_count; i++) {
        const Part *part = &outside->character->parts[i];
        if (!part_is_seen(part, 0) || !pose_has_size(pose, part))
            continue;
        for (uint32_t k = 0; k < part->head->sections; k++) {
            const Section *section = &part->sections[k];
            const uint32_t *corner = &part->indices[section->first];
            for (uint32_t n = 0; section_is_seen(part, section, 0) && n + 2 < section->count; n += 3)
                so_far = needed_for(&ray, places[corner[n]], places[corner[n + 1]], places[corner[n + 2]], so_far);
        }
        places += part->head->vertices;
    }
    return so_far;
}

float outside_distance(Outside *outside, const Pose *pose, Vector point, Vector way, float wanted)
{
    if (!outside->known)
        find_places(outside, pose);
    if (along(from_to(point, outside->middle), way) > wanted) {
        float near_end = -far_end(outside, pose, point, scaled(way, -1), -wanted);
        if (near_end > 0)  // or else the point is in the midst of them, and there it cannot stay
            return near_end;
    }
    return far_end(outside, pose, point, way, wanted);
}
