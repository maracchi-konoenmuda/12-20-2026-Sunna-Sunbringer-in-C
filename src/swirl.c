#include "swirl.h"

uint32_t stirred(uint32_t number)
{
    number ^= number >> 16;
    number *= 0x7feb352du;
    number ^= number >> 15;
    number *= 0x846ca68bu;
    return number ^ number >> 16;
}

static float slope(uint32_t hash, float x, float y, float z)
{
    uint32_t h = hash & 15;
    float u = h < 8 ? x : y, v = h < 4 ? y : h == 12 || h == 14 ? x : z;
    return (h & 1 ? -u : u) + (h & 2 ? -v : v);
}

static float eased(float t) { return t * t * t * (t * (t * 6 - 15) + 10); }
static float mixed(float a, float b, float share) { return a + (b - a) * share; }

// Smooth noise from -1 to 1 (Perlin's).
static float noise(float x, float y, float z)
{
    float across = floorf(x), up = floorf(y), deep = floorf(z);
    uint32_t i = (uint32_t)(int32_t)across, k = (uint32_t)(int32_t)up, m = (uint32_t)(int32_t)deep;
    x -= across;
    y -= up;
    z -= deep;
    float corner[8];
    for (uint32_t c = 0; c < 8; c++) {
        uint32_t a = c & 1, b = c >> 1 & 1, d = c >> 2;
        uint32_t hash = stirred((i + a) * 73856093u ^ (k + b) * 19349663u ^ (m + d) * 83492791u);
        corner[c] = slope(hash, x - (float)a, y - (float)b, z - (float)d);
    }
    float u = eased(x), v = eased(y), w = eased(z);
    return mixed(mixed(mixed(corner[0], corner[1], u), mixed(corner[2], corner[3], u), v),
        mixed(mixed(corner[4], corner[5], u), mixed(corner[6], corner[7], u), v), w);
}

static float field(int which, Vector p)
{
    float by = (float)which;
    return noise(p.x + 31.4f * by, p.y + 17.7f * by, p.z + 47.3f * by);
}

static float slope_along(int which, Vector p, Vector way)
{
    static const float kNear = 0.05f;
    return (field(which, sum(p, scaled(way, kNear))) - field(which, sum(p, scaled(way, -kNear)))) / (2 * kNear);
}

Vector swirl_at(Vector p)  // the curl of three noises
{
    static const Vector kX = {1, 0, 0}, kY = {0, 1, 0}, kZ = {0, 0, 1};
    return (Vector){slope_along(2, p, kY) - slope_along(1, p, kZ), slope_along(0, p, kZ) - slope_along(2, p, kX),
        slope_along(1, p, kX) - slope_along(0, p, kY)};
}
