# Builds build\sunna_viewer.exe. Started by build.cmd, which puts the compiler on the path.
SHELL := cmd.exe
.SHELLFLAGS := /c
.DELETE_ON_ERROR:
.SILENT:  # "mingw32-make -n" prints what it would run

CC := x86_64-w64-mingw32-clang
CFLAGS := -std=c23 -D_WIN32_WINNT=0x0A00 -DNTDDI_VERSION=0x0A000006 -O2 -g -Wall -Wextra -Wpedantic -Wshadow -Wvla -Wimplicit-fallthrough -Werror
LIBS := -ld3d11 -ldxgi -ldxguid -luuid -lole32 -lwindowscodecs -lgdi32 -luser32 -lshell32 -lwinmm

OUT := build/objects
OBJECTS := $(patsubst src/%.c,$(OUT)/%.o,$(wildcard src/*.c))
SHADERS := $(addprefix $(OUT)/,full_vs.cso stage_ps.cso backdrop_ps.cso overlay_ps.cso)
FIGURE_SHADERS := $(addprefix $(OUT)/,figure_vs.cso painted_ps.cso drawn_ps.cso depth_ps.cso line_vs.cso line_ps.cso shadow_vs.cso)
GLOW_SHADERS := $(addprefix $(OUT)/,gather_ps.cso smaller_ps.cso larger_ps.cso glow_ps.cso)
EFFECT_SHADERS := $(addprefix $(OUT)/,effect_whole_vs.cso take_up_ps.cso floor_ps.cso take_depth_ps.cso take_bright_ps.cso shrink_ps.cso grow_ps.cso lay_over_ps.cso)
FACE_SHADERS := $(addprefix $(OUT)/,face_ps.cso eyes_ps.cso face_line_ps.cso hair_shade_vs.cso hair_shade_ps.cso)

build/sunna_viewer.exe: $(OBJECTS) $(OUT)/viewer_manifest.o
	$(CC) -mwindows -Wl,--fatal-warnings $^ -o $@ $(LIBS)

$(OUT)/%.o: src/%.c Makefile
	$(CC) $(CFLAGS) -MMD -MP -c $< -o $@

# The compiled shaders are put into the program by #embed.
$(OUT)/drawing_d3d11.o $(OUT)/effects_d3d11.o: private CFLAGS += --embed-dir=$(OUT)
$(OUT)/drawing_d3d11.o: $(SHADERS) $(FIGURE_SHADERS) $(FACE_SHADERS) $(GLOW_SHADERS)
$(OUT)/effects_d3d11.o: $(EFFECT_SHADERS)

# full_vs.cso is the function full_vs, a vertex shader; stage_ps.cso is stage_ps, a pixel shader.
$(SHADERS): src/drawing.hlsl src/marks.hlsl
$(FIGURE_SHADERS): src/figure.hlsl
$(FACE_SHADERS): src/face.hlsl src/figure.hlsl  # which it includes
$(GLOW_SHADERS): src/glow.hlsl
$(EFFECT_SHADERS): src/effect.hlsl
$(SHADERS) $(FIGURE_SHADERS) $(FACE_SHADERS) $(GLOW_SHADERS) $(EFFECT_SHADERS): $(OUT)/%.cso: src/view.hlsl src/shadow.hlsl $(OUT)/compile_shader.exe
	build\objects\compile_shader.exe $(firstword $(filter-out src/view.hlsl src/shadow.hlsl src/marks.hlsl,$(filter %.hlsl,$^))) $* $@

$(OUT)/compile_shader.exe: tools/compile_shader.c Makefile
	$(CC) $(CFLAGS) $< -o $@ -ld3dcompiler_47

$(OUT)/viewer_manifest.o: src/viewer_manifest.rc src/viewer.manifest
	x86_64-w64-mingw32-windres $< -o $@

-include $(OBJECTS:.o=.d)
