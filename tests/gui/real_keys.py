"""Press every documented key on a real keyboard queue and see that the window reacts. This takes over the keyboard, so it
only runs on GitHub's test machines, never on a person's PC. On Linux the keyboard belongs to an X server of its own.
Started by: python tests/run_gui.py --keys"""
import ctypes
import os
import pathlib
import subprocess
import sys
import threading
import time

if os.environ.get("GITHUB_ACTIONS") != "true":
    sys.exit("This test takes over the keyboard. It only runs on GitHub's test machines.")

LINUX = sys.platform.startswith("linux")
if not LINUX:
    import win32con
    import win32gui

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(pathlib.Path(__file__).resolve().parent)]
import conftest  # noqa: E402, F401
import wx  # noqa: E402
from fake import FakeAdb, FakePhone  # noqa: E402
from test_window import METHOD, PRESS  # noqa: E402

from eadh.settings import Settings  # noqa: E402
from eadh.ui.main import MainWindow  # noqa: E402

hits, problems, focus, reached = [], [], [], []

if not LINUX:
    VK = {wx.WXK_TAB: win32con.VK_TAB, wx.WXK_PAGEDOWN: win32con.VK_NEXT, wx.WXK_PAGEUP: win32con.VK_PRIOR, wx.WXK_ESCAPE: win32con.VK_ESCAPE}
    EXTENDED = (win32con.VK_NEXT, win32con.VK_PRIOR)        # without this flag Windows takes them for the keys on the number pad
    press_key = ctypes.windll.user32.keybd_event            # the same function in pywin32 312 sends key 0 on ARM64


def x_key(code, ctrl, shift, pad):
    """The same through the X server of the separate desktop."""
    name = {wx.WXK_TAB: "Tab", wx.WXK_PAGEDOWN: "KP_Next" if pad else "Next", wx.WXK_PAGEUP: "KP_Prior" if pad else "Prior", wx.WXK_ESCAPE: "Escape"}.get(code)
    name = name or (f"F{code - wx.WXK_F1 + 1}" if wx.WXK_F1 <= code <= wx.WXK_F12 else chr(code).lower())
    subprocess.run(["xdotool", "key", "+".join(["ctrl"] * ctrl + ["shift"] * shift + [name])], check=True)
    time.sleep(0.25)


def in_front(window) -> bool:
    if not LINUX:
        return win32gui.GetForegroundWindow() == window.GetHandle()
    return subprocess.run(["xdotool", "getactivewindow", "getwindowname"], capture_output=True, text=True).stdout.strip() == window.GetTitle()


def key(code, ctrl=False, shift=False, pad=False):
    if LINUX:
        return x_key(code, bool(ctrl), bool(shift), pad)
    vk = VK.get(code) or (win32con.VK_F1 + code - wx.WXK_F1 if wx.WXK_F1 <= code <= wx.WXK_F12 else code)
    held = [k for k, on in ((win32con.VK_CONTROL, ctrl), (win32con.VK_SHIFT, shift)) if on]
    flag = win32con.KEYEVENTF_EXTENDEDKEY if vk in EXTENDED and not pad else 0
    for k in [*held, vk]:
        press_key(k, 0, flag if k == vk else 0, 0)
    for k in [vk, *reversed(held)]:
        press_key(k, 0, win32con.KEYEVENTF_KEYUP | (flag if k == vk else 0), 0)
    time.sleep(0.25)


def typist(window):
    time.sleep(1.5)
    for _ in range(20):
        if in_front(window):
            break
        key(wx.WXK_ESCAPE)                                  # closes a menu or welcome window of the machine, and lets this program come to the front
        wx.CallAfter(window.Raise)
        if LINUX:
            time.sleep(0.5)
            continue
        try:
            win32gui.SetForegroundWindow(window.GetHandle())
        except win32gui.error:
            pass
    else:
        problems.append(f"the window is not in front, but {subprocess.run(['xdotool', 'getactivewindow', 'getwindowname'], capture_output=True, text=True).stdout if LINUX else win32gui.GetWindowText(win32gui.GetForegroundWindow())!r}")
    for name, ways in PRESS.items():
        for code, ctrl, shift in ways:
            for pad in (False, True) if code in (wx.WXK_PAGEDOWN, wx.WXK_PAGEUP) else (False,):
                hits.clear()
                key(code, ctrl, shift, pad)
                end = time.monotonic() + 5
                while not hits and name != "devices" and time.monotonic() < end:       # a busy machine may need a moment
                    time.sleep(0.05)
                if name != "devices" and hits != [METHOD.get(name, "on_run")]:
                    problems.append(f"{name}: {code} {'on the number pad ' if pad else ''}gave {hits}")
    wx.CallAfter(window.device_choice.SetFocus)
    time.sleep(0.3)
    for _ in range(12):                                    # Tab goes round
        wx.CallAfter(lambda: focus.append(wx.Window.FindFocus()))
        key(wx.WXK_TAB)
    reached.append(len({id(f) for f in focus if f}))                        # counted while the window still exists
    if reached[0] < 6:
        problems.append(f"Tab reached only {reached[0]} controls")
    wx.CallAfter(window.Destroy)
    wx.CallAfter(wx.GetApp().ExitMainLoop)


if __name__ == "__main__":
    sys.stdout = sys.stderr = open(sys.argv[1], "w", encoding="utf-8", buffering=1)
    app = wx.App(redirect=False)
    settings = Settings()
    settings.update(asked_install=True)
    window = MainWindow(FakeAdb(FakePhone()), settings, poll=False)
    for name in set(METHOD.values()) - {"on_explain"}:
        setattr(window, name, lambda *a, _n=name, **k: hits.append(_n))
    for name in ("on_run", "on_explain"):                   # these belong to the page
        setattr(window.pages[0], name, lambda _n=name: hits.append(_n))
    window.Show()
    window.Raise()
    threading.Thread(target=typist, args=(window,), daemon=True).start()
    app.MainLoop()
    print("\n".join(problems) or f"All {sum(len(w) for w in PRESS.values())} key presses worked, and Tab reached {reached[0]} controls.", flush=True)
    os._exit(1 if problems else 0)
