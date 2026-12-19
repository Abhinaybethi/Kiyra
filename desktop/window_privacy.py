"""Best-effort Windows display affinity for each separate Tk window."""
import ctypes
from ctypes import wintypes
import sys

EXCLUDE = 0x11


def _exclude(client, user32):
    hwnd = user32.GetAncestor(client, 2)  # GA_ROOT, not GA_ROOTOWNER
    if not hwnd or not user32.SetWindowDisplayAffinity(hwnd, EXCLUDE):
        return False
    actual = wintypes.DWORD()
    return bool(user32.GetWindowDisplayAffinity(hwnd, ctypes.byref(actual))
                and actual.value == EXCLUDE)


def protect_window(win, name, on_failure=None):
    if sys.platform != "win32":
        return

    def mapped(event):
        if event.widget is not win:
            return
        try:
            user = ctypes.WinDLL("user32", use_last_error=True)
            user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
            user.GetAncestor.restype = wintypes.HWND
            user.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
            user.GetWindowDisplayAffinity.argtypes = [
                wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            if sys.getwindowsversion().build >= 19041 and _exclude(win.winfo_id(), user):
                print(f"[Privacy] Windows accepted capture exclusion for {name}")
                return
        except (AttributeError, OSError, ctypes.ArgumentError) as exc:
            print(f"[Privacy] {name}: {exc}")
        print(f"[Privacy] WARNING: capture exclusion unavailable for {name}")
        if on_failure:
            on_failure()

    win.bind("<Map>", mapped, add="+")
