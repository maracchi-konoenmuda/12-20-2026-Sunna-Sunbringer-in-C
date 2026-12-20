#include "window.h"

#include <windows.h>

#include <math.h>
#include <stdlib.h>
#include <windowsx.h>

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
    POINT mouse;  // where it was last, while a button is held
};

static const DWORD kStyle = WS_OVERLAPPEDWINDOW;

static void fit_viewer(Window *window, int width, int height)
{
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

static void draw(Window *window)
{
    if (!window->by_script)
        pass_time(window);

    Frame frame = viewer_frame(window->viewer);
    if (!drawing_draw(window->drawing, &frame, window->why) ||
        !drawing_show(window->drawing, &window->seen, window->why)) {
        window->failed = true;
        PostQuitMessage(1);
    }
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

static const struct {
    unsigned code;  // as Windows has it
    Key key;
} kKeys[] = {{VK_ESCAPE, KEY_ESCAPE}, {VK_F11, KEY_F11}, {'0', KEY_STAND}, {'1', KEY_FIRST_DANCE}, {'2', KEY_SECOND_DANCE},
    {'B', KEY_STAGE}};

static Key key_of(WPARAM code)
{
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

static LRESULT CALLBACK on_message(HWND handle, UINT message, WPARAM w, LPARAM l)
{
    Window *window = (Window *)GetWindowLongPtrW(handle, GWLP_USERDATA);
    if (!window)
        return DefWindowProcW(handle, message, w, l);
    switch (message) {
    case WM_SIZE:
        if (w != SIZE_MINIMIZED && !window->failed) {
            fit_viewer(window, GET_X_LPARAM(l), GET_Y_LPARAM(l));
            draw(window);  // at once: while the owner drags the edge, the loop in window_run does not run
        }
        return 0;
    case WM_KEYDOWN:
        if (!(HIWORD(l) & KF_REPEAT)) {
            viewer_press(window->viewer, key_of(w));
            follow_full_screen(window);
        }
        return 0;
    case WM_LBUTTONDOWN:
    case WM_RBUTTONDOWN:
        window->mouse = (POINT){GET_X_LPARAM(l), GET_Y_LPARAM(l)};
        SetCapture(handle);  // so that a drag goes on beyond the edge
        return 0;
    case WM_MOUSEMOVE:
        if (GetCapture() == handle)
            follow_mouse(window, w, (POINT){GET_X_LPARAM(l), GET_Y_LPARAM(l)});
        return 0;
    case WM_LBUTTONUP:
    case WM_RBUTTONUP:
        if (!(w & (MK_LBUTTON | MK_RBUTTON)))  // the other may still be held
            ReleaseCapture();
        return 0;
    case WM_MOUSEWHEEL:
        viewer_scroll(window->viewer, (float)GET_WHEEL_DELTA_WPARAM(w) / WHEEL_DELTA);
        return 0;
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
    return CreateWindowExW(0, kind.lpszClassName, L"Sunna in C  \u00b7  0: stand  \u00b7  1, 2: dance  \u00b7  F11: full screen", kStyle,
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
            draw(window);
            if (!window->seen)  // nothing makes it wait for the screen then
                MsgWaitForMultipleObjects(0, nullptr, FALSE, 50, QS_ALLINPUT);
        }
    bool good = !window->failed;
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

bool window_send(Window *window, unsigned code)
{
    PostMessageW(window->handle, WM_KEYDOWN, code, 1);
    return do_messages(window);
}

bool window_press(Window *window, Key key)
{
    for (size_t i = 0; i < sizeof kKeys / sizeof *kKeys; i++)
        if (kKeys[i].key == key)
            return window_send(window, kKeys[i].code);
    return true;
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

bool window_scroll(Window *window, float notches)
{
    PostMessageW(window->handle, WM_MOUSEWHEEL, MAKEWPARAM(0, (short)lroundf(notches * WHEEL_DELTA)), 0);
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
    fprintf(out, "window shown: %s\n", IsWindowVisible(window->handle) ? "yes" : "no");
}
