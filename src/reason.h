// Why something could not be done, in words for the owner.
#pragma once

typedef struct Reason {
    char text[2048];
} Reason;

// Writes the reason and returns false, for: return refuse(why, "...", ...);
[[gnu::format(printf, 2, 3)]] bool refuse(Reason *why, const char *format, ...);
