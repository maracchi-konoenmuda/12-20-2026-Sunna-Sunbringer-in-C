// The viewer in a window of its own, for as long as the owner keeps it open.
#pragma once

#include "viewer.h"

bool window_run(Viewer *viewer, bool on_processor, Reason *why);
