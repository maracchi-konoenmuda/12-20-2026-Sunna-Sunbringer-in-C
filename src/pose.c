#include "pose.h"

static Matrix matrix_of(const Placement *placement)
{
    Quaternion q = placement->rotation;
    Vector p = placement->position, s = placement->scale;
    return (Matrix){{
        {(1 - 2 * (q.y * q.y + q.z * q.z)) * s.x, 2 * (q.x * q.y - q.z * q.w) * s.y, 2 * (q.x * q.z + q.y * q.w) * s.z, p.x},
        {2 * (q.x * q.y + q.z * q.w) * s.x, (1 - 2 * (q.x * q.x + q.z * q.z)) * s.y, 2 * (q.y * q.z - q.x * q.w) * s.z, p.y},
        {2 * (q.x * q.z - q.y * q.w) * s.x, 2 * (q.y * q.z + q.x * q.w) * s.y, (1 - 2 * (q.x * q.x + q.y * q.y)) * s.z, p.z},
    }};
}

void pose_built(const Character *character, Matrix *places)
{
    for (uint32_t i = 0; i < character->bone_count; i++) {
        const Bone *bone = &character->bones[i];
        places[i] = matrix_of(&bone->built);
        if (bone->parent >= 0)
            places[i] = combined(&places[bone->parent], &places[i]);
    }
}

static Vector place_of(const Part *part, const Vertex *vertex, const Matrix *places)
{
    Vector place = {};
    for (int i = 0; i < 4; i++) {
        if (!vertex->weights[i])
            continue;
        const Joint *joint = &part->joints[vertex->joints[i]];
        Vector from_bone = moved(&joint->from_mesh, vertex->position);
        place = sum(place, scaled(moved(&places[joint->bone], from_bone), vertex->weights[i]));
    }
    return place;
}

bool pose_box(const Character *character, const Matrix *places, Vector *low, Vector *high)
{
    *low = (Vector){INFINITY, INFINITY, INFINITY};
    *high = (Vector){-INFINITY, -INFINITY, -INFINITY};
    for (uint32_t i = 0; i < character->part_count; i++) {
        const Part *part = &character->parts[i];
        for (uint32_t k = 0; k < part->head->sections; k++) {
            const Section *section = &part->sections[k];
            for (uint32_t n = 0; section_is_seen(part, section) && n < section->count; n++) {
                Vector at = place_of(part, &part->vertices[part->indices[section->first + n]], places);
                *low = (Vector){fminf(low->x, at.x), fminf(low->y, at.y), fminf(low->z, at.z)};
                *high = (Vector){fmaxf(high->x, at.x), fmaxf(high->y, at.y), fmaxf(high->z, at.z)};
            }
        }
    }
    return low->x <= high->x;
}
