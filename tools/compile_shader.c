// Compiles one function of an HLSL file with the shader compiler that is part of Windows. Warnings count as errors.
//     compile_shader.exe FILE.hlsl FUNCTION OUTPUT      FUNCTION ends in _vs (vertex shader) or _ps (pixel shader)
#define COBJMACROS
#include <windows.h>

#include <d3dcompiler.h>
#include <stdio.h>
#include <string.h>

int main(int count, char **arguments)
{
    if (count != 4) {
        fprintf(stderr, "usage: compile_shader FILE.hlsl FUNCTION OUTPUT\n");
        return 1;
    }
    wchar_t file[MAX_PATH];
    if (!MultiByteToWideChar(CP_ACP, 0, arguments[1], -1, file, MAX_PATH)) {
        fprintf(stderr, "%s: the name is too long\n", arguments[1]);
        return 1;
    }
    const char *function = arguments[2];
    size_t length = strlen(function);
    const char *profile = length > 3 && !strcmp(function + length - 3, "_vs") ? "vs_5_0" : "ps_5_0";

    ID3DBlob *code = nullptr, *said = nullptr;
    HRESULT result = D3DCompileFromFile(file, nullptr, D3D_COMPILE_STANDARD_FILE_INCLUDE, function, profile,
        D3DCOMPILE_ENABLE_STRICTNESS | D3DCOMPILE_WARNINGS_ARE_ERRORS | D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &code, &said);
    if (said)
        fprintf(stderr, "%s", (const char *)ID3D10Blob_GetBufferPointer(said));
    if (FAILED(result)) {
        fprintf(stderr, "%s: %s could not be compiled (0x%08lx)\n", arguments[1], function, (unsigned long)result);
        return 1;
    }
    FILE *out = fopen(arguments[3], "wb");
    size_t size = ID3D10Blob_GetBufferSize(code);
    bool written = out && fwrite(ID3D10Blob_GetBufferPointer(code), 1, size, out) == size;
    if (!out || fclose(out) || !written) {
        fprintf(stderr, "%s cannot be written\n", arguments[3]);
        return 1;
    }
    return 0;
}
