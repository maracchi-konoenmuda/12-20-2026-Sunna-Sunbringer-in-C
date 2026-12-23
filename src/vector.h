// Places, ways and turns in space. Lengths are metres. y is up; as in the game's data the axes are left-handed, and who stands in
// the middle of the stage, at 0 0 0, faces +z.
#pragma once

#include <math.h>

static const float kHalfRound = 3.14159265f;  // in radians

typedef struct Vector {
    float x, y, z;
} Vector;

typedef struct Quaternion {
    float x, y, z, w;
} Quaternion;

static inline float between(float least, float value, float most) { return fminf(fmaxf(value, least), most); }
static inline float way_round(float radians) { return remainderf(radians, 2 * kHalfRound); }  // the short one to the same

static inline float along(Vector a, Vector b) { return a.x * b.x + a.y * b.y + a.z * b.z; }

// Takes a point from one space to another: each row times (x, y, z, 1) gives one of its new x, y and z.
typedef struct Matrix {
    float row[3][4];
} Matrix;

static inline Vector scaled(Vector a, float by) { return (Vector){a.x * by, a.y * by, a.z * by}; }
static inline Vector sum(Vector a, Vector b) { return (Vector){a.x + b.x, a.y + b.y, a.z + b.z}; }
static inline Vector from_to(Vector a, Vector b) { return (Vector){b.x - a.x, b.y - a.y, b.z - a.z}; }
static inline Vector cross(Vector a, Vector b)
{
    return (Vector){a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
static inline float length_of(Vector a) { return sqrtf(along(a, a)); }
static inline Vector normalized(Vector a) { return scaled(a, 1 / length_of(a)); }
static inline Vector over_ground(Vector a) { return (Vector){a.x, 0, a.z}; }

static inline Vector moved(const Matrix *by, Vector a)
{
    const float(*m)[4] = by->row;
    return (Vector){
        m[0][0] * a.x + m[0][1] * a.y + m[0][2] * a.z + m[0][3],
        m[1][0] * a.x + m[1][1] * a.y + m[1][2] * a.z + m[1][3],
        m[2][0] * a.x + m[2][1] * a.y + m[2][2] * a.z + m[2][3],
    };
}

// Turns, each of length 1. The first: what second does and then first.
static inline Quaternion both(Quaternion a, Quaternion b)
{
    return (Quaternion){
        a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y,
        a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
        a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w,
        a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z,
    };
}
static inline Quaternion whole(Quaternion a)  // of length 1 again
{
    float length = sqrtf(a.x * a.x + a.y * a.y + a.z * a.z + a.w * a.w);
    return length > 1e-12f ? (Quaternion){a.x / length, a.y / length, a.z / length, a.w / length} : (Quaternion){.w = 1};
}
static inline Quaternion turn_about_up(float radians) { return (Quaternion){.y = sinf(radians / 2), .w = cosf(radians / 2)}; }  // to the right
static inline Quaternion back(Quaternion a) { return (Quaternion){-a.x, -a.y, -a.z, a.w}; }
static inline Vector turned(Quaternion by, Vector a)
{
    Vector axis = {by.x, by.y, by.z}, across = scaled(cross(axis, a), 2);
    return sum(sum(a, scaled(across, by.w)), cross(axis, across));
}

// A turn as its axis, as long as its angle in radians, the short way round; and the turn that such an axis stands for.
static inline Vector axis_of(Quaternion a)
{
    float sign = a.w < 0 ? -1 : 1, across = length_of((Vector){a.x, a.y, a.z});
    float by = across < 1e-9f ? 2 : 2 * atan2f(across, sign * a.w) / across;
    return scaled((Vector){a.x, a.y, a.z}, sign * by);
}
static inline Quaternion turn_about(Vector axis)
{
    float angle = length_of(axis), by = angle > 1e-9f ? sinf(angle / 2) / angle : 0.5f;
    return (Quaternion){axis.x * by, axis.y * by, axis.z * by, cosf(angle / 2)};
}

// So much of the second instead of the first, from 0 to 1; of two turns, the short way round.
static inline Vector mixed_vector(Vector a, Vector b, float share) { return sum(a, scaled(from_to(a, b), share)); }
static inline Quaternion mixed_turn(Quaternion a, Quaternion b, float share)
{
    float sign = a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w < 0 ? -1.0f : 1.0f, rest = 1 - share;
    share *= sign;
    return whole((Quaternion){a.x * rest + b.x * share, a.y * rest + b.y * share, a.z * rest + b.z * share, a.w * rest + b.w * share});
}

// What first does second and then first.
static inline Matrix combined(const Matrix *first, const Matrix *second)
{
    Matrix result;
    for (int i = 0; i < 3; i++)
        for (int k = 0; k < 4; k++) {
            float all = k == 3 ? first->row[i][3] : 0;
            for (int j = 0; j < 3; j++)
                all += first->row[i][j] * second->row[j][k];
            result.row[i][k] = all;
        }
    return result;
}
