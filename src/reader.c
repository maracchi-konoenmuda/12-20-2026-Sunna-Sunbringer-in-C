#include "reader.h"

#include <windows.h>

#include <string.h>

const void *take(Reader *reader, size_t count, size_t size, const char *what)
{
    if (count > reader->left / size) {
        refuse(reader->why, "it ends in the middle of %s.", what);
        return nullptr;
    }
    const void *taken = reader->next;
    reader->next += count * size;
    reader->left -= count * size;
    return taken;
}

bool read_texture(Reader *reader, uint32_t number, Texture *texture)
{
    const TextureHead *head = take(reader, 1, sizeof *head, "a texture");
    if (!head)
        return false;
    if (!good_name(&head->name))
        return refuse(reader->why, "texture %u has no proper name.", number);
    if (!head->size || size_of_texture(head) != head->size)
        return refuse(reader->why, "texture %s is not of a kind or size that can be.", head->name.text);
    const uint8_t *bytes = take(reader, ((size_t)head->size + 3) / 4, 4, "a texture");
    *texture = (Texture){head, bytes};
    return bytes;
}

bool within(const float *numbers, size_t count, float most)
{
    for (size_t i = 0; i < count; i++)
        if (!(fabsf(numbers[i]) <= most))
            return false;
    return true;
}

bool good_words(const char *text, size_t size)
{
    size_t length = strnlen(text, size);
    if (length == size || !MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, text, -1, nullptr, 0))
        return false;
    for (size_t i = 0; i < length; i++)
        if ((unsigned char)text[i] < ' ')
            return false;
    return true;
}

bool good_name(const Name *name) { return *name->text && good_words(name->text, NAME_SIZE); }

bool file_is_there(const char *path)
{
    wchar_t wide[MAX_PATH];
    return MultiByteToWideChar(CP_UTF8, 0, path, -1, wide, MAX_PATH) && GetFileAttributesW(wide) != INVALID_FILE_ATTRIBUTES;
}
