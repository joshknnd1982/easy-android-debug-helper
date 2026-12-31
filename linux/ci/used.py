"""The window of the installed program, used and read from outside: real keys, AT-SPI, and the program's own log."""
import re
import time

import atspi
import desk

ROLES = {"text": ("text", "entry", "password text"), "list": ("table", "tree table", "tree"), "table": ("table", "tree table", "tree"), "choice": ("combo box",), "check": ("check box",),
         "button": ("push button", "button"), "pages": ("page tab list",)}
TEXTS, LISTS = ROLES["text"], ROLES["list"]
p = app = None


def start(folder, report, *command, **environment):
    """Start the program and wait for its window."""
    global p, app
    p = desk.Program(command, folder, **environment)
    report.check("the window comes up", p.wait_for_window(), p.printed())
    app = atspi.program("easy-android-debug-helper")
    return p


def main_window():
    return next((w for w in atspi.windows(app) if atspi.name(w) == desk.TITLE), None)


def tabs():
    return next((n for n in atspi.walk(main_window()) if atspi.role(n) == "page tab list"), None)


def page() -> str:
    """The title of the open page."""
    chosen = [t for t in atspi.children(tabs()) if atspi.has(t, atspi.S.SELECTED)]
    return atspi.name(chosen[0]) if chosen else ""


def here():
    """(name, role) of the control with the focus."""
    window = next((w for w in reversed(atspi.windows(app)) if atspi.has(w, atspi.S.ACTIVE)), None) or main_window()
    node = atspi.focused(window) or atspi.last_focus()                          # a choice itself never says that it has the focus now, only that it got it
    if node is None:
        return "", ""
    return atspi.name(node).rstrip(":"), atspi.role(node)


def same(name, label):
    return name.replace("_", "").rstrip(":") == label


def titles():
    return [atspi.name(w) for w in atspi.windows(app)]


def said(act, words, seconds=6):
    """Does the program say something like this because of act?"""
    before = len(p.said())
    act()
    desk.wait(lambda: heard(words, before), seconds)
    return heard(words, before), p.said()[before:]


def heard(words, since=0):
    return any(re.search(words, s.split("] ", 1)[-1]) for s in p.said()[since:])


def window_after(act, title, seconds=8):
    act()
    return desk.wait(lambda: desk.active_title() == title, seconds)


def find(label, roles, window=None):
    """The control with this name."""
    return next((n for n in atspi.walk(window or main_window()) if same(atspi.name(n), label) and atspi.role(n) in roles), None)


def text_of(label):
    node = find(label, TEXTS)
    return atspi.text(node) if node else ""


def rows_of(label):
    """(headings, rows, how many) of a list."""
    node = find(label, LISTS)
    return atspi.rows(node) if node else ([], [], 0)


def key(*names_, pause=0.5):
    desk.key(*names_)
    time.sleep(pause)


def press_button(label, window=None):
    """Go to a button and press it with Space. Some Alt keys belong to two buttons, on Windows too."""
    find(label, ROLES["button"], window).grab_focus()
    time.sleep(0.4)
    key("space")


def message():
    """The words of an open message window."""
    return " ".join(atspi.name(n) for w in atspi.windows(app) if atspi.name(w) != desk.TITLE for n in atspi.walk(w) if atspi.role(n) == "label")
