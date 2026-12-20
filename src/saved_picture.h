// A picture of what the owner sees, saved when they ask for it: without buttons or anything else laid over it, as large as it is seen,
// under a name of its own.
#pragma once

#include "viewer.h"

// The project's own folder for them, which the repository passes over.
void saved_pictures_own_folder(char *path, int size);

// Saves one if the viewer was asked for it since this was called last, and has the viewer tell the owner where it is, or why there is none.
void saved_picture_if_asked(Viewer *viewer, Drawing *drawing);
