// Places, ways and turns in space. Lengths are metres. y is up; as in the game's data the axes are left-handed, and who stands in
// the middle of the stage, at 0 0 0, faces +z.
#pragma once

#include <math.h>

typedef struct Vector {
    float x, y, z;
} Vector;

typedef struct Quaternion {
    float x, y, z, w;
} Quaternion;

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
static inline Vector normalized(Vector a) { return scaled(a, 1 / sqrtf(a.x * a.x + a.y * a.y + a.z * a.z)); }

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
static inline Quaternion back(Quaternion a) { return (Quaternion){-a.x, -a.y, -a.z, a.w}; }
static inline Vector turned(Quaternion by, Vector a)
{
    Vector axis = {by.x, by.y, by.z}, across = scaled(cross(axis, a), 2);
    return sum(sum(a, scaled(across, by.w)), cross(axis, across));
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
