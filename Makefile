# Builds build\sunna_viewer.exe. Started by build.cmd, which puts the compiler on the path.
SHELL := cmd.exe
.SHELLFLAGS := /c
.DELETE_ON_ERROR:
.SILENT:  # "mingw32-make -n" prints what it would run

CC := x86_64-w64-mingw32-clang
CFLAGS := -std=c23 -D_WIN32_WINNT=0x0A00 -DNTDDI_VERSION=0x0A000006 -O2 -g -Wall -Wextra -Wpedantic -Wshadow -Wvla -Wimplicit-fallthrough -Werror
LIBS := -ld3d11 -ldxgi -ldxguid -luuid -lole32 -lwindowscodecs -lgdi32 -luser32 -lshell32

OUT := build/objects
OBJECTS := $(patsubst src/%.c,$(OUT)/%.o,$(wildcard src/*.c))
SHADERS := $(OUT)/full_vs.cso $(OUT)/stage_ps.cso $(OUT)/figure_vs.cso $(OUT)/figure_ps.cso $(OUT)/overlay_ps.cso

build/sunna_viewer.exe: $(OBJECTS) $(OUT)/viewer_manifest.o
	$(CC) -mwindows -Wl,--fatal-warnings $^ -o $@ $(LIBS)

$(OUT)/%.o: src/%.c Makefile
	$(CC) $(CFLAGS) -MMD -MP -c $< -o $@

# The compiled shaders are put into the program by #embed.
$(OUT)/drawing_d3d11.o: private CFLAGS += --embed-dir=$(OUT)
$(OUT)/drawing_d3d11.o: $(SHADERS)

# full_vs.cso is the function full_vs of drawing.hlsl, a vertex shader; stage_ps.cso is stage_ps, a pixel shader.
$(OUT)/%.cso: src/drawing.hlsl $(OUT)/compile_shader.exe
	build\objects\compile_shader.exe $< $* $@

$(OUT)/compile_shader.exe: tools/compile_shader.c Makefile
	$(CC) $(CFLAGS) $< -o $@ -ld3dcompiler_47

$(OUT)/viewer_manifest.o: src/viewer_manifest.rc src/viewer.manifest
	x86_64-w64-mingw32-windres $< -o $@

-include $(OBJECTS:.o=.d)
