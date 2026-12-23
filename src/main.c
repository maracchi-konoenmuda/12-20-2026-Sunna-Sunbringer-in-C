// The viewer:
//     sunna_viewer                     opens its window
//     sunna_viewer --script FILE       runs hidden and does what the script says (script.h)
//         --window                     does it in the real window, which is not shown
// Either may have:
//     --processor                      draw on the processor alone, without the graphics card
//     --assets FOLDER                  take the game data from there, not from the project's folder "assets"
//     --choices FILE                   keep what the owner chooses there; without it a script neither reads nor changes the owner's own
//     --pictures FOLDER                save there what the owner asks for with F12; without it a script saves none of those
//     --character NAME                 show the one whose file is NAME.character, not the one this program is called after or else the first of all
//     --without-glow                   draw everything but the glow about what is bright, to look at what is beneath it
//     --light-on-stage                 keep the light where it is on the stage, and not where it is as seen from the camera
#include "saved_picture.h"
#include "script.h"
#include "window.h"

#include <windows.h>

#include <string.h>

typedef struct Options {
    const char *script;     // null for the window
    const char *assets;     // null for the project's own
    const char *character;  // null for the one this program is called after, or else the first
    const char *choices;    // null for the owner's own, or for none with a script
    const char *pictures;   // the same
    bool in_window;         // of a script
    bool on_processor;
    bool without_glow;
    bool light_on_stage;
} Options;

static bool read_options(int count, char **arguments, Options *options, Reason *why)
{
    for (int i = 1; i < count; i++) {
        const char *option = arguments[i];
        const char **value = !strcmp(option, "--script")      ? &options->script
                             : !strcmp(option, "--assets")    ? &options->assets
                             : !strcmp(option, "--choices")   ? &options->choices
                             : !strcmp(option, "--pictures")  ? &options->pictures
                             : !strcmp(option, "--character") ? &options->character
                                                              : nullptr;
        if (value) {
            if (++i == count)
                return refuse(why, "%s needs a name after it.", option);
            *value = arguments[i];
        } else if (!strcmp(option, "--processor")) {
            options->on_processor = true;
        } else if (!strcmp(option, "--without-glow")) {
            options->without_glow = true;
        } else if (!strcmp(option, "--light-on-stage")) {
            options->light_on_stage = true;
        } else if (!strcmp(option, "--window")) {
            options->in_window = true;
        } else {
            return refuse(why,
                "The viewer has no option %s. It has --script FILE, --window, --processor, --assets FOLDER, --choices FILE, "
                "--pictures FOLDER, "
                "--character NAME, --without-glow and --light-on-stage.",
                option);
        }
    }
    if (options->in_window && !options->script)
        return refuse(why, "--window goes with --script FILE. Without a script the viewer opens its window anyway.");
    return true;
}

// Whoever runs a script reads what went wrong; the owner is shown it.
static void tell(const Options *options, const Reason *why)
{
    if (options->script) {
        // A program with a window has no place to write to of its own, unless it was given one: then it is that of the prompt.
        if (!GetStdHandle(STD_ERROR_HANDLE) && AttachConsole(ATTACH_PARENT_PROCESS))
            freopen("CONOUT$", "w", stderr);
        fprintf(stderr, "%s\n", why->text);
        return;
    }
    wchar_t text[sizeof why->text];
    MultiByteToWideChar(CP_UTF8, 0, why->text, -1, text, sizeof why->text);
    MessageBoxW(nullptr, text, L"Sunna in C", MB_OK | MB_ICONWARNING);
}

int main(int count, char **arguments)
{
    Options options = {};
    Reason why = {};
    bool good = read_options(count, arguments, &options, &why);
    if (good) {
        char own[1024] = "";
        if (!options.script && !options.choices) {
            choices_own_file(own, sizeof own);
            options.choices = own;
        }
        char pictures[1024];
        if (!options.script && !options.pictures) {
            saved_pictures_own_folder(pictures, sizeof pictures);
            options.pictures = pictures;
        }
        static Viewer viewer;
        viewer_create(&viewer, options.assets, options.character, options.choices);
        viewer.pictures = options.pictures;
        viewer.without_glow = options.without_glow;
        viewer.light_on_stage = options.light_on_stage;
        good = options.script ? script_run(options.script, &viewer, options.in_window, options.on_processor, &why)
                              : window_run(&viewer, options.on_processor, &why);
        viewer_free(&viewer);
    }
    if (!good)
        tell(&options, &why);
    return good ? 0 : 1;
}
