#include "window.h"

#include "saved_picture.h"
#include "song.h"

#include <windows.h>

#include <math.h>
#include <stdlib.h>
#include <windowsx.h>

// How the pictures follow one another. One is late if the screen could have shown another before it: the owner then sees that something sticks.
typedef struct Timing {
    int64_t wanted;   // microseconds from one to the next, on the screen it is on
    int64_t shown;    // when the last one was, by the counter's ticks; 0 if nothing can be late after it
    int64_t longest;  // microseconds, of the late ones
    unsigned count, late;
    unsigned told;    // of the late ones, in the title
    int64_t told_at;  // ticks
} Timing;

struct Window {
    HWND handle;
    Viewer *viewer;
    Drawing *drawing;
    bool by_script;             // then it is never shown, and the script says how time passes
    bool full_screen;           // as the window is now; the viewer has what the owner asked for
    WINDOWPLACEMENT placement;  // where it was before it went full screen
    bool seen;
    bool failed;
    Reason *why;  // if it failed
    LARGE_INTEGER frequency, opened;
    int64_t told;  // microseconds since it was opened that the viewer has been told of
    Timing timing;
    POINT mouse;    // where it was last, while a button is held
    bool dragging;  // with a button that went down where nothing else was to be pressed
    bool has_mouse;  // hidden, and kept in its middle
    POINT mouse_was;  // before that, on the screen
    bool typed;     // the letter that Windows makes of the key that went down last is to be written
};

static const DWORD kStyle = WS_OVERLAPPEDWINDOW;
static const wchar_t kTitle[] = L"Sunna in C  \u00b7  F11: full screen";

// It has another size or place: how often that screen is drawn. What it took to get there is not late.
static void find_timing(Window *window)
{
    MONITORINFOEXW monitor = {.cbSize = sizeof monitor};
    DEVMODEW mode = {.dmSize = sizeof mode};
    bool known = !window->by_script && GetMonitorInfoW(MonitorFromWindow(window->handle, MONITOR_DEFAULTTONEAREST), (MONITORINFO *)&monitor) &&
                 EnumDisplaySettingsW(monitor.szDevice, ENUM_CURRENT_SETTINGS, &mode) && mode.dmDisplayFrequency > 1;  // 0 and 1 are "the usual"
    window->timing.wanted = 1000000 / (known ? (int64_t)mode.dmDisplayFrequency : 60);
    window->timing.shown = 0;
}

static void fit_viewer(Window *window, int width, int height)
{
    find_timing(window);
    viewer_resize(window->viewer, max(width, 1), max(height, 1), (float)GetDpiForWindow(window->handle) / 96);
}

// Tells the viewer how much time has passed. Counted from the opening and not from the last picture, what is rounded off does not add
// up: otherwise the more pictures there are, the slower a clip would be.
static void pass_time(Window *window)
{
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    int64_t ticks = now.QuadPart - window->opened.QuadPart, a_second = window->frequency.QuadPart;
    int64_t passed = ticks / a_second * 1000000 + ticks % a_second * 1000000 / a_second;
    viewer_wait(window->viewer, passed - window->told);
    window->told = passed;
}

static void tell_of_late(Window *window, int64_t now)
{
    Timing *timing = &window->timing;
    wchar_t title[128];
    swprintf(title, sizeof title / sizeof *title, L"%ls  \u00b7  %u of %u pictures came late", kTitle, timing->late, timing->count);
    SetWindowTextW(window->handle, title);
    timing->told = timing->late;
    timing->told_at = now;
}

// A picture has just been shown.
static void count_picture(Window *window)
{
    Timing *timing = &window->timing;
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    timing->count++;
    int64_t took = timing->shown ? (now.QuadPart - timing->shown) * 1000000 / window->frequency.QuadPart : 0;
    if (took > timing->wanted * 3 / 2) {
        timing->late++;
        timing->longest = max(timing->longest, took);
    }
    timing->shown = window->seen || window->by_script ? now.QuadPart : 0;  // while it is covered nothing waits for the screen
    if (timing->late != timing->told && now.QuadPart - timing->told_at > window->frequency.QuadPart)  // once a second: that takes time itself
        tell_of_late(window, now.QuadPart);
}

static void draw(Window *window, bool by_clock)
{
    if (by_clock)
        pass_time(window);

    saved_picture_if_asked(window->viewer, window->drawing);
    Frame frame = viewer_frame(window->viewer);
    if (!drawing_draw(window->drawing, &frame, window->why) ||
        !drawing_show(window->drawing, &window->seen, window->why)) {
        window->failed = true;
        PostQuitMessage(1);
    }
    if (by_clock)
        count_picture(window);
    if (!window->by_script)
        song_follow(viewer_performs_for(window->viewer), window->viewer->them.worn->playing.song_began);
    const Reason *why = nullptr;
    int refused = drawing_refused(window->drawing, &why);
    viewer_tell_of_refused(window->viewer, refused, why);
}

static RECT screen_of(HWND handle)
{
    MONITORINFO monitor = {.cbSize = sizeof monitor};
    GetMonitorInfoW(MonitorFromWindow(handle, MONITOR_DEFAULTTONEAREST), &monitor);
    return monitor.rcMonitor;
}

// Changes how the window looks, and leaves it shown or not as it is.
static void set_style(HWND handle, DWORD style)
{
    LONG_PTR shown = GetWindowLongPtrW(handle, GWL_STYLE) & WS_VISIBLE;
    SetWindowLongPtrW(handle, GWL_STYLE, (LONG_PTR)style | shown);
}

static void follow_full_screen(Window *window)
{
    if (window->full_screen == window->viewer->full_screen)
        return;
    window->full_screen = window->viewer->full_screen;
    HWND handle = window->handle;
    if (GetCapture() == handle)
        ReleaseCapture();  // a drag ends here: the window is about to move away under the mouse
    if (window->full_screen) {
        GetWindowPlacement(handle, &window->placement);
        if (!IsWindowVisible(handle))
            window->placement.showCmd = SW_HIDE;  // or putting it back would show it
        RECT screen = screen_of(handle);
        set_style(handle, WS_POPUP);
        SetWindowPos(handle, HWND_TOP, screen.left, screen.top, screen.right - screen.left, screen.bottom - screen.top,
            SWP_FRAMECHANGED | SWP_NOACTIVATE);
    } else {
        set_style(handle, kStyle);
        SetWindowPlacement(handle, &window->placement);
        SetWindowPos(handle, nullptr, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED);
    }
}

static void hear_of_mouse(DWORD how, HWND handle)
{
    RAWINPUTDEVICE mice = {.usUsagePage = 1, .usUsage = 2, .dwFlags = how, .hwndTarget = handle};  // every mouse there is
    RegisterRawInputDevices(&mice, 1, sizeof mice);
}

// Has it stay in one place, so that no click ends up on what lies beside the window or over it.
static void keep_mouse(const Window *window)
{
    RECT inside;
    GetClientRect(window->handle, &inside);
    POINT middle = {inside.right / 2, inside.bottom / 2};
    ClientToScreen(window->handle, &middle);
    ClipCursor(&(RECT){middle.x, middle.y, middle.x + 1, middle.y + 1});
    SetCursorPos(middle.x, middle.y);
}

// Takes the mouse if the owner is to look round with it, and gives it back where it was. By a script the owner's own mouse is left alone.
static void follow_taking(Window *window)
{
    if (window->by_script || window->has_mouse == window->viewer->takes_mouse)
        return;
    window->has_mouse = window->viewer->takes_mouse;
    if (window->has_mouse) {
        ReleaseCapture();
        viewer_point(window->viewer, -1, -1);
        GetCursorPos(&window->mouse_was);
        ShowCursor(FALSE);
        keep_mouse(window);
        hear_of_mouse(0, window->handle);
    } else {
        hear_of_mouse(RIDEV_REMOVE, nullptr);
        ClipCursor(nullptr);
        SetCursorPos(window->mouse_was.x, window->mouse_was.y);
        ShowCursor(TRUE);
    }
}

// How far it has gone, in its own counts. One that says where on the screen it is instead, as over a remote desktop, is not heard.
static void on_mouse_input(Window *window, HRAWINPUT input)
{
    RAWINPUT said;
    UINT size = sizeof said;
    if (window->has_mouse && GetRawInputData(input, RID_INPUT, &said, &size, sizeof(RAWINPUTHEADER)) != (UINT)-1 &&
        said.header.dwType == RIM_TYPEMOUSE && !(said.data.mouse.usFlags & MOUSE_MOVE_ABSOLUTE))
        viewer_look(window->viewer, (float)said.data.mouse.lLastX, (float)said.data.mouse.lLastY);
}

static const struct {
    unsigned code;  // as Windows has it
    Key key;
} kKeys[] = {{VK_ESCAPE, KEY_ESCAPE}, {VK_RETURN, KEY_ENTER}, {VK_UP, KEY_UP}, {VK_DOWN, KEY_DOWN}, {VK_PRIOR, KEY_PAGE_UP},
    {VK_NEXT, KEY_PAGE_DOWN}, {VK_F1, KEY_F1}, {VK_F2, KEY_F2}, {VK_F3, KEY_F3}, {VK_F4, KEY_F4}, {VK_F5, KEY_F5}, {VK_F6, KEY_F6}, {VK_F7, KEY_F7},
    {VK_F11, KEY_F11}, {VK_F12, KEY_F12},
    {VK_SPACE, ' '}, {VK_BACK, KEY_BACKSPACE}, {VK_OEM_COMMA, ','}, {VK_OEM_PERIOD, '.'}, {VK_OEM_MINUS, '-'}, {VK_OEM_PLUS, '='}, {VK_END, KEY_END}, {VK_HOME, KEY_HOME},
    {VK_SHIFT, KEY_SHIFT}, {VK_CONTROL, KEY_CONTROL}, {VK_TAB, KEY_TAB}};

static Key key_of(WPARAM code)
{
    if ((code >= '0' && code <= '9') || (code >= 'A' && code <= 'Z'))  // Windows has the same for these
        return (Key)code;
    for (size_t i = 0; i < sizeof kKeys / sizeof *kKeys; i++)
        if (kKeys[i].code == code)
            return kKeys[i].key;
    return KEY_NONE;
}

// The mouse has moved to there with these buttons held.
static void follow_mouse(Window *window, WPARAM held, POINT to)
{
    float right = (float)(to.x - window->mouse.x), down = (float)(to.y - window->mouse.y);
    window->mouse = to;
    if (held & MK_LBUTTON)
        viewer_drag(window->viewer, BUTTON_LEFT, right, down);
    else if (held & MK_RBUTTON)
        viewer_drag(window->viewer, BUTTON_RIGHT, right, down);
}

// A key has gone down, or is kept down. What opens the search does not write itself into it.
static void on_key(Window *window, WPARAM code, bool again)
{
    if (again)
        return;
    window->typed = viewer_is_typing(window->viewer);
    viewer_press(window->viewer, key_of(code));
    follow_full_screen(window);
    follow_taking(window);
}

// The left button has gone down, and takes hold of what is there, or of the camera.
static void on_left_button(Window *window, POINT at)
{
    SetCapture(window->handle);  // so that a drag goes on beyond the edge
    window->mouse = at;
    window->dragging = !viewer_touch(window->viewer, at.x, at.y);
    follow_taking(window);
}

static LRESULT CALLBACK on_message(HWND handle, UINT message, WPARAM w, LPARAM l)
{
    Window *window = (Window *)GetWindowLongPtrW(handle, GWLP_USERDATA);
    if (!window)
        return DefWindowProcW(handle, message, w, l);
    switch (message) {
    case WM_SIZE:
        if (w != SIZE_MINIMIZED && !window->failed) {
            fit_viewer(window, GET_X_LPARAM(l), GET_Y_LPARAM(l));
            if (window->has_mouse)
                keep_mouse(window);
            draw(window, !window->by_script);  // at once: while the owner drags the edge, the loop in window_run does not run
        }
        return 0;
    case WM_KEYDOWN:
        on_key(window, w, HIWORD(l) & KF_REPEAT);
        return 0;
    case WM_KEYUP:
        viewer_release(window->viewer, key_of(w));
        return 0;
    case WM_CHAR:
        if (window->typed)
            viewer_type(window->viewer, (uint32_t)w);
        return 0;
    case WM_KILLFOCUS:
        viewer_look_away(window->viewer);  // or a key would be held for good: it goes up in some other window
        follow_taking(window);
        return 0;
    case WM_INPUT:
        on_mouse_input(window, (HRAWINPUT)l);
        return DefWindowProcW(handle, message, w, l);
    case WM_LBUTTONDOWN:
        if (window->has_mouse || window->viewer->takes_mouse) {
            viewer_press(window->viewer, KEY_LEFT_MOUSE);
            return 0;
        }
        on_left_button(window, (POINT){GET_X_LPARAM(l), GET_Y_LPARAM(l)});
        return 0;
    case WM_RBUTTONDOWN:
        if (window->has_mouse || window->viewer->takes_mouse) {
            viewer_press(window->viewer, KEY_RIGHT_MOUSE);
            return 0;
        }
        window->dragging = true;
        window->mouse = (POINT){GET_X_LPARAM(l), GET_Y_LPARAM(l)};
        SetCapture(handle);  // so that a drag goes on beyond the edge
        return 0;
    case WM_MOUSEMOVE:
        if (window->has_mouse)
            return 0;
        if (GetCapture() != handle) {
            viewer_point(window->viewer, GET_X_LPARAM(l), GET_Y_LPARAM(l));
            if (!window->by_script)  // the owner's own mouse is not over this one
                TrackMouseEvent(&(TRACKMOUSEEVENT){.cbSize = sizeof(TRACKMOUSEEVENT), .dwFlags = TME_LEAVE, .hwndTrack = handle});
        } else if (window->dragging) {
            follow_mouse(window, w, (POINT){GET_X_LPARAM(l), GET_Y_LPARAM(l)});
        } else {  // what it has hold of may go with it
            viewer_point(window->viewer, GET_X_LPARAM(l), GET_Y_LPARAM(l));
        }
        return 0;
    case WM_MOUSELEAVE:
        viewer_point(window->viewer, -1, -1);
        return 0;
    case WM_LBUTTONUP:
    case WM_RBUTTONUP:
        viewer_release(window->viewer, message == WM_LBUTTONUP ? KEY_LEFT_MOUSE : KEY_RIGHT_MOUSE);
        if (message == WM_LBUTTONUP)
            viewer_lift(window->viewer);
        if (!(w & (MK_LBUTTON | MK_RBUTTON)))  // the other may still be held
            ReleaseCapture();
        return 0;
    case WM_MOUSEWHEEL: {
        float notches = (float)GET_WHEEL_DELTA_WPARAM(w) / WHEEL_DELTA;
        WPARAM held = GetCapture() == handle && window->dragging ? GET_KEYSTATE_WPARAM(w) & (MK_LBUTTON | MK_RBUTTON) : 0;
        if (held)
            viewer_scroll_held(window->viewer, held & MK_LBUTTON ? BUTTON_LEFT : BUTTON_RIGHT, notches);
        else
            viewer_scroll(window->viewer, notches);
        return 0;
    }
    case WM_GETMINMAXINFO: {
        int dpi = (int)GetDpiForWindow(handle);
        MINMAXINFO *limits = (MINMAXINFO *)l;
        limits->ptMinTrackSize = (POINT){MulDiv(480, dpi, 96), MulDiv(360, dpi, 96)};
        if (window->by_script)
            limits->ptMaxTrackSize = (POINT){16384, 16384};  // otherwise no larger than the screen there happens to be
        return 0;
    }
    case WM_DPICHANGED: {
        const RECT *to = (const RECT *)l;
        if (!window->full_screen)
            SetWindowPos(handle, nullptr, to->left, to->top, to->right - to->left, to->bottom - to->top,
                SWP_NOZORDER | SWP_NOACTIVATE);
        RECT inside;  // its letters are to be larger or smaller even if it is not
        GetClientRect(handle, &inside);
        fit_viewer(window, inside.right, inside.bottom);
        return 0;
    }
    case WM_EXITSIZEMOVE:
        find_timing(window);
        return 0;
    case WM_ERASEBKGND:
        return 1;
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    default:
        return DefWindowProcW(handle, message, w, l);
    }
}

// Opens it in the middle of the screen, not shown yet.
static HWND create_window(void)
{
    HINSTANCE program = GetModuleHandleW(nullptr);
    WNDCLASSEXW kind = {
        .cbSize = sizeof kind,
        .lpfnWndProc = on_message,
        .hInstance = program,
        .hCursor = LoadCursorW(nullptr, (const wchar_t *)IDC_ARROW),
        .lpszClassName = L"SunnaViewer",
    };
    RegisterClassExW(&kind);

    RECT area;  // of the screen, without the taskbar
    SystemParametersInfoW(SPI_GETWORKAREA, 0, &area, 0);
    int dpi = (int)GetDpiForSystem();
    int width = min(MulDiv(1280, dpi, 96), area.right - area.left);
    int height = min(MulDiv(800, dpi, 96), area.bottom - area.top);
    return CreateWindowExW(0, kind.lpszClassName, kTitle, kStyle,
        area.left + (area.right - area.left - width) / 2, area.top + (area.bottom - area.top - height) / 2, width, height,
        nullptr, nullptr, program, nullptr);
}

// Does what has come in. False if the window was closed, or drawing failed.
static bool do_messages(Window *window)
{
    MSG message;
    while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE)) {
        if (message.message == WM_QUIT)
            return window->failed ? false : refuse(window->why, "The window was closed.");
        TranslateMessage(&message);
        DispatchMessageW(&message);
    }
    return !window->failed;
}

Window *window_open(Viewer *viewer, bool by_script, bool on_processor, Reason *why)
{
    // Windows then takes every screen for one of 96 dots to the inch, so that the same script gives the same on all.
    if (by_script)
        SetThreadDpiAwarenessContext(DPI_AWARENESS_CONTEXT_UNAWARE);
    HWND handle = create_window();
    if (!handle) {
        refuse(why, "The window could not be opened (error %lu).", GetLastError());
        return nullptr;
    }
    Window *window = calloc(1, sizeof *window);
    Drawing *drawing = window ? drawing_create(handle, on_processor, why) : nullptr;
    if (!drawing) {
        if (!window)
            refuse(why, "There is no memory for the window.");
        free(window);
        DestroyWindow(handle);
        return nullptr;
    }
    *window = (Window){
        .handle = handle,
        .viewer = viewer,
        .drawing = drawing,
        .by_script = by_script,
        .placement.length = sizeof(WINDOWPLACEMENT),
        .seen = true,
        .why = why,
    };
    QueryPerformanceFrequency(&window->frequency);
    QueryPerformanceCounter(&window->opened);
    SetWindowLongPtrW(handle, GWLP_USERDATA, (LONG_PTR)window);

    RECT inside;
    GetClientRect(handle, &inside);
    fit_viewer(window, inside.right, inside.bottom);
    return window;
}

void window_close(Window *window)
{
    if (!window)
        return;
    drawing_free(window->drawing);
    window->viewer->takes_mouse = false;
    follow_taking(window);
    if (IsWindow(window->handle)) {  // the owner has not closed it
        SetWindowLongPtrW(window->handle, GWLP_USERDATA, 0);
        DestroyWindow(window->handle);
    }
    free(window);
}

bool window_run(Viewer *viewer, bool on_processor, Reason *why)
{
    Window *window = window_open(viewer, false, on_processor, why);
    if (!window)
        return false;
    ShowWindow(window->handle, SW_SHOWDEFAULT);
    while (do_messages(window))
        if (IsIconic(window->handle)) {
            WaitMessage();
        } else {
            draw(window, true);
            if (!window->seen)  // nothing makes it wait for the screen then
                MsgWaitForMultipleObjects(0, nullptr, FALSE, 50, QS_ALLINPUT);
        }
    bool good = !window->failed;
    song_follow(-1, 0);
    window_close(window);
    return good;
}

bool window_resize(Window *window, int width, int height)
{
    RECT around = {0, 0, width, height};
    AdjustWindowRectExForDpi(&around, kStyle, FALSE, 0, GetDpiForWindow(window->handle));
    SetWindowPos(window->handle, nullptr, 0, 0, around.right - around.left, around.bottom - around.top,
        SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE);
    RECT inside;
    GetClientRect(window->handle, &inside);
    if (inside.right != width || inside.bottom != height)
        return refuse(window->why, "The window does not take a size of %d x %d: it is %ld x %ld.", width, height,
            inside.right, inside.bottom);
    return do_messages(window);
}

bool window_play(Window *window, int64_t microseconds)
{
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    window->opened = now;  // the script said how time passed until now
    window->told = window->timing.shown = 0;
    while (window->told < microseconds) {
        draw(window, true);
        if (!do_messages(window))
            return false;
    }
    QueryPerformanceCounter(&now);
    if (window->timing.late)
        tell_of_late(window, now.QuadPart);
    return true;
}

bool window_send(Window *window, unsigned code)
{
    PostMessageW(window->handle, WM_KEYDOWN, code, 1);
    return do_messages(window);
}

static unsigned code_of(Key key)
{
    for (size_t i = 0; i < sizeof kKeys / sizeof *kKeys; i++)
        if (kKeys[i].key == key)
            return kKeys[i].code;
    return (unsigned)key;
}

static bool post(Window *window, UINT message, WPARAM w, LPARAM l)
{
    PostMessageW(window->handle, message, w, l);
    return do_messages(window);
}

static LPARAM middle_of(const Window *window) { return MAKELPARAM(window->viewer->width / 2, window->viewer->height / 2); }

bool window_hold(Window *window, Key key)
{
    if (key == KEY_LEFT_MOUSE)
        return post(window, WM_LBUTTONDOWN, MK_LBUTTON, middle_of(window));
    if (key == KEY_RIGHT_MOUSE)
        return post(window, WM_RBUTTONDOWN, MK_RBUTTON, middle_of(window));
    return window_send(window, code_of(key));
}

bool window_release(Window *window, Key key)
{
    if (key_is_of_mouse(key))
        return post(window, key == KEY_LEFT_MOUSE ? WM_LBUTTONUP : WM_RBUTTONUP, 0, middle_of(window));
    return post(window, WM_KEYUP, code_of(key), (LPARAM)0xC0000001);
}
bool window_point(Window *window, int x, int y)
{
    return post(window, WM_MOUSEMOVE, GetCapture() == window->handle ? MK_LBUTTON : 0, MAKELPARAM(x, y));
}
bool window_touch(Window *window, int x, int y) { return post(window, WM_LBUTTONDOWN, MK_LBUTTON, MAKELPARAM(x, y)); }
bool window_let_go(Window *window, int x, int y) { return post(window, WM_LBUTTONUP, 0, MAKELPARAM(x, y)); }

bool window_type(Window *window, unsigned letter)
{
    window->typed = true;  // as if its key had gone down while the owner was typing
    return post(window, WM_CHAR, letter, 1);
}

bool window_drag(Window *window, Button button, int right, int down)
{
    bool left = button == BUTTON_LEFT;
    WPARAM held = left ? MK_LBUTTON : MK_RBUTTON;
    int x = window->viewer->width / 2, y = window->viewer->height / 2;
    PostMessageW(window->handle, left ? WM_LBUTTONDOWN : WM_RBUTTONDOWN, held, MAKELPARAM(x, y));
    PostMessageW(window->handle, WM_MOUSEMOVE, held, MAKELPARAM(x + right, y + down));
    PostMessageW(window->handle, left ? WM_LBUTTONUP : WM_RBUTTONUP, 0, MAKELPARAM(x + right, y + down));
    PostMessageW(window->handle, WM_MOUSEMOVE, 0, MAKELPARAM(x, y));  // not held any more: nothing comes of it
    return do_messages(window);
}

bool window_look_away(Window *window) { return post(window, WM_KILLFOCUS, 0, 0); }

bool window_scroll(Window *window, float notches)
{
    PostMessageW(window->handle, WM_MOUSEWHEEL, MAKEWPARAM(0, (short)lroundf(notches * WHEEL_DELTA)), 0);
    return do_messages(window);
}

bool window_scroll_held(Window *window, Button button, float notches)
{
    bool left = button == BUTTON_LEFT;
    WPARAM held = left ? MK_LBUTTON : MK_RBUTTON;
    LPARAM middle = MAKELPARAM(window->viewer->width / 2, window->viewer->height / 2);
    PostMessageW(window->handle, left ? WM_LBUTTONDOWN : WM_RBUTTONDOWN, held, middle);
    PostMessageW(window->handle, WM_MOUSEWHEEL, MAKEWPARAM(held, (short)lroundf(notches * WHEEL_DELTA)), 0);
    PostMessageW(window->handle, left ? WM_LBUTTONUP : WM_RBUTTONUP, 0, middle);
    return do_messages(window);
}

Drawing *window_drawing(Window *window) { return window->drawing; }

void window_report(const Window *window, FILE *out)
{
    RECT inside, around, screen = screen_of(window->handle);
    GetWindowRect(window->handle, &around);
    GetClientRect(window->handle, &inside);
    fprintf(out, "window size: %ld x %ld\n", inside.right, inside.bottom);
    fprintf(out, "window place: %ld, %ld\n", around.left, around.top);
    MapWindowPoints(window->handle, nullptr, (POINT *)&inside, 2);  // what is inside its frame, as it lies on the screen
    fprintf(out, "window fills its screen: %s\n", EqualRect(&inside, &screen) ? "yes" : "no");
    fprintf(out, "the window has the mouse: %s\n", window->has_mouse ? "yes" : "no");
    fprintf(out, "window shown: %s\n", IsWindowVisible(window->handle) ? "yes" : "no");
    wchar_t title[128] = L"";
    char told[sizeof title * 2] = "";
    GetWindowTextW(window->handle, title, sizeof title / sizeof *title);
    WideCharToMultiByte(CP_UTF8, 0, title, -1, told, sizeof told, nullptr, nullptr);
    fprintf(out, "window title: %s\n", told);
    fprintf(out, "pictures late: %u of %u, longest %.1f ms\n", window->timing.late, window->timing.count, (double)window->timing.longest / 1000);
}
