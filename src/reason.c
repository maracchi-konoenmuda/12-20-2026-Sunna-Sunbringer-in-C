#include "reason.h"

#include <stdarg.h>
#include <stdio.h>
#include <string.h>

bool refuse(Reason *why, const char *format, ...)
{
    va_list values;
    va_start(values, format);
    vsnprintf(why->text, sizeof why->text, format, values);
    va_end(values);
    return false;
}

void tell_more(Reason *told, const char *format, ...)
{
    size_t length = strlen(told->text);
    va_list values;
    va_start(values, format);
    if (length && length + 2 < sizeof told->text)
        strcpy(told->text + length++, "\n");
    vsnprintf(told->text + length, sizeof told->text - length, format, values);
    va_end(values);
}
