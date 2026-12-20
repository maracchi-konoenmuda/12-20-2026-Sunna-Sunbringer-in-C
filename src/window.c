#include "window.h"

#include <windows.h>

#include <windowsx.h>

typedef struct Window {
    HWND handle;
    Viewer *viewer;
    Drawing *drawing;
    bool full_screen;           // as the window is now; the viewer has what the owner asked for
    WINDOWPLACEMENT placement;  // where it was before it went full screen
    bool seen;
    bool failed;
    Reason *why;  // if it failed
    LARGE_INTEGER frequency, last;
} Window;

static const DWORD kStyle = WS_OVERLAPPEDWINDOW;

static void fit_viewer(Window *window, int width, int height)
{
    viewer_resize(window->viewer, max(width, 1), max(height, 1), (float)GetDpiForWindow(window->handle) / 96);
}

static void draw(Window *window)
{
    LARGE_INTEGER now;
    QueryPerformanceCounter(&now);
    viewer_wait(window->viewer, (now.QuadPart - window->last.QuadPart) * 1000000 / window->frequency.QuadPart);
    window->last = now;

    Frame frame = viewer_frame(window->viewer);
    if (!drawing_draw(window->drawing, &frame, window->why) ||
        !drawing_show(window->drawing, &window->seen, window->why)) {
        window->failed = true;
        PostQuitMessage(1);
    }
}

static void follow_full_screen(Window *window)
{
    if (window->full_screen == window->viewer->full_screen)
        return;
    window->full_screen = window->viewer->full_screen;
    HWND handle = window->handle;
    if (window->full_screen) {
        MONITORINFO monitor = {.cbSize = sizeof monitor};
        GetWindowPlacement(handle, &window->placement);
        GetMonitorInfoW(MonitorFromWindow(handle, MONITOR_DEFAULTTONEAREST), &monitor);
        RECT screen = monitor.rcMonitor;
        SetWindowLongPtrW(handle, GWL_STYLE, (LONG_PTR)(WS_POPUP | WS_VISIBLE));
        SetWindowPos(handle, HWND_TOP, screen.left, screen.top, screen.right - screen.left, screen.bottom - screen.top,
            SWP_FRAMECHANGED);
    } else {
        SetWindowLongPtrW(handle, GWL_STYLE, (LONG_PTR)(kStyle | WS_VISIBLE));
        SetWindowPlacement(handle, &window->placement);
        SetWindowPos(handle, nullptr, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED);
    }
}

static Key key_of(WPARAM code)
{
    switch (code) {
    case VK_ESCAPE:
        return KEY_ESCAPE;
    case VK_F11:
        return KEY_F11;
    default:
        return KEY_NONE;
    }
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
            draw(window);  // at once: while the owner drags the edge, the loop in run_loop does not run
        }
        return 0;
    case WM_KEYDOWN:
        if (!(HIWORD(l) & KF_REPEAT)) {
            viewer_press(window->viewer, key_of(w));
            follow_full_screen(window);
        }
        return 0;
    case WM_GETMINMAXINFO: {
        int dpi = (int)GetDpiForWindow(handle);
        ((MINMAXINFO *)l)->ptMinTrackSize = (POINT){MulDiv(480, dpi, 96), MulDiv(360, dpi, 96)};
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
static HWND open_window(void)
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
    return CreateWindowExW(0, kind.lpszClassName, L"Sunna in C  \u00b7  F11: full screen", kStyle,
        area.left + (area.right - area.left - width) / 2, area.top + (area.bottom - area.top - height) / 2, width, height,
        nullptr, nullptr, program, nullptr);
}

static void run_loop(Window *window)
{
    for (;;) {
        MSG message;
        while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE)) {
            if (message.message == WM_QUIT)
                return;
            TranslateMessage(&message);
            DispatchMessageW(&message);
        }
        if (IsIconic(window->handle)) {
            WaitMessage();
        } else {
            draw(window);
            if (!window->seen)  // nothing makes it wait for the screen then
                MsgWaitForMultipleObjects(0, nullptr, FALSE, 50, QS_ALLINPUT);
        }
    }
}

bool window_run(Viewer *viewer, bool on_processor, Reason *why)
{
    HWND handle = open_window();
    if (!handle)
        return refuse(why, "The window could not be opened (error %lu).", GetLastError());

    Window window = {
        .handle = handle, .viewer = viewer, .placement.length = sizeof(WINDOWPLACEMENT), .seen = true, .why = why};
    QueryPerformanceFrequency(&window.frequency);
    QueryPerformanceCounter(&window.last);
    window.drawing = drawing_create(handle, on_processor, why);
    if (!window.drawing) {
        DestroyWindow(handle);
        return false;
    }
    SetWindowLongPtrW(handle, GWLP_USERDATA, (LONG_PTR)&window);

    RECT inside;
    GetClientRect(handle, &inside);
    fit_viewer(&window, inside.right, inside.bottom);
    ShowWindow(handle, SW_SHOWDEFAULT);
    run_loop(&window);

    drawing_free(window.drawing);
    if (IsWindow(handle)) {  // still there if drawing failed
        SetWindowLongPtrW(handle, GWLP_USERDATA, 0);
        DestroyWindow(handle);
    }
    return !window.failed;
}
