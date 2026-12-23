// How noise blows particles about: smoothly, and so that they never gather in one place.
#pragma once

#include "vector.h"

#include <stdint.h>

uint32_t stirred(uint32_t number);  // so that numbers that follow one another become some that have nothing to do with each other

// The way things are blown there: seldom more than 1.5 along any axis. A metre on it is another.
Vector swirl_at(Vector place);
