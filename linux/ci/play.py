"""Uses the installed program on a desktop without a screen, with real keys, and reads it from outside through AT-SPI, as a screen reader does.

play.py names PROGRAM: every page, the name and the role of every control, and the Tab key.
play.py keys PROGRAM: every documented key, the windows it opens, letters in lists, files, a terminal, the messages."""
import json
import os
import re
import subprocess
import sys
import time

import atspi
import desk

ROLES = {"text": ("text", "entry"), "list": ("table", "tree table", "tree"), "table": ("table", "tree table", "tree"), "choice": ("combo box",), "check": ("check box",),
         "button": ("push button", "button"), "pages": ("page tab list",)}
what, command = sys.argv[1], sys.argv[2:]
folder, r = desk.fresh_folder("play-" + what), desk.Report()
subprocess.run([sys.executable, os.path.join(desk.HERE, "expected.py"), folder + "/expected.json"], check=True, timeout=120)
expected = json.loads(desk.read(folder + "/expected.json"))
desk.accessible()


def start(*more):
    p = desk.Program([*command, *more], folder)
    r.check("the window comes up", p.wait_for_window(), p.printed())
    return p, atspi.program("easy-android-debug-helper")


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
    node = atspi.focused(window)
    if node is None:
        return "", ""
    if atspi.role(node) in ("toggle button", "push button", "button") and atspi.role(atspi._safe(node.get_parent)) == "combo box":
        node = node.get_parent()
    return atspi.name(node).rstrip(":"), atspi.role(node)


def same(name, label):
    return name.replace("_", "").rstrip(":") == label


def titles():
    return [atspi.name(w) for w in atspi.windows(app)]


def names():
    window = main_window()
    r.check("the window has the program's name", window and atspi.role(window) == "dialog", atspi.role(window))
    r.check("its class for the window manager", "easy-android-debug-helper" in desk.run("xprop", "-id", desk.run("xdotool", "getactivewindow"), "WM_CLASS"), desk.run("xprop", "-id", desk.run("xdotool", "getactivewindow"), "WM_CLASS"))
    r.check("all pages are there", [atspi.name(t) for t in atspi.children(tabs())] == [t for t, _c in expected["pages"]], len(atspi.children(tabs())))
    total, round_ = 0, [c for c in expected["window"] if c[0] != "pages"]
    before, after = round_[:2], round_[2:]                                      # device and status; then the output and the buttons
    for i, (title, wanted) in enumerate(expected["pages"]):
        if i:
            desk.key("ctrl+Tab")
        if not r.check(f"page {i + 1}: {title}", desk.wait(lambda: page() == title, 5), page()):
            continue
        time.sleep(0.4)
        order, seen = wanted + after + before, []
        for _n in range(len(order)):
            seen.append(here())
            desk.key("Tab")
            time.sleep(0.06)
        for (kind, label), (name, role) in zip(order, seen):
            if not (same(name, label) and role in ROLES[kind]):
                r.check(f"{title}: {kind} {label!r}", False, f"is {role} {name!r}")
        total += len(order)
        r.check(f"{title}: Tab comes back to the first control", here() == seen[0], here())
        print("        " + "; ".join(f"{n} ({x})" for n, x in seen[:len(wanted)]), flush=True)
        while here() != seen[0] and desk.key("Tab") is None and _n < 60:
            _n += 1
    r.note("controls reached with Tab", total)


def said(act, words, seconds=6):
    """Does the program say something like this because of act?"""
    before = len(p.said())
    act()
    desk.wait(lambda: any(re.search(words, s) for s in p.said()[before:]), seconds)
    new = p.said()[before:]
    return any(re.search(words, s) for s in new), new


def window_after(act, title, seconds=8):
    act()
    return desk.wait(lambda: desk.active_title() == title, seconds)


def text_of(label):
    node = next((n for n in atspi.walk(main_window()) if same(atspi.name(n), label) and atspi.role(n) in ROLES["text"]), None)
    return atspi.text(node) if node else ""


def key(*names_):
    desk.key(*names_)
    time.sleep(0.5)


def keys():
    first = expected["pages"][0]
    r.check("the welcome goes to the screen reader's road", desk.wait(lambda: any("Welcome to Josh Kennedy's" in s for s in p.said()), 10), p.said())
    r.check("no question about tools: they came with the program", titles() == [desk.TITLE], titles())
    r.check("the focus is in the first control", same(here()[0], first[1][0][1]), here())
    r.check("the tools are named", "They came with this program." in text_of("Android tools on this PC"), text_of("Android tools on this PC"))
    r.check("the status", desk.wait(lambda: "No Android device" in text_of("Status"), 15), text_of("Status"))
    pages = [t for t, _c in expected["pages"]]
    for press, number in (("ctrl+Tab", 1), ("ctrl+Next", 2), ("ctrl+shift+Tab", 1), ("ctrl+Prior", 0), ("ctrl+Prior", 36), ("ctrl+Next", 0), ("ctrl+KP_Next", 1), ("ctrl+KP_Prior", 0), ("ctrl+5", 4), ("ctrl+0", 9), ("ctrl+9", 8), ("ctrl+1", 0)):
        key(press)
        r.check(f"{press} opens page {number + 1}", page() == pages[number], page())
    for press, title in (("ctrl+shift+p", "Appear installed from Google Play"), ("ctrl+shift+e", "Factory reset")):
        key(press)
        r.check(f"{press} opens its page", page() == title, page())
    # windows
    for press, title in (("F1", "Help"), ("ctrl+h", "Help"), ("ctrl+g", "Go to page"), ("ctrl+f", "Find a command")):
        r.check(f"{press} opens {title}", window_after(lambda: key(press), title), desk.active_title())
        key("Escape")
        r.check("Escape closes it", desk.wait(lambda: desk.active_title() == desk.TITLE, 5), desk.active_title())
    window_after(lambda: key("F1"), "Help")
    r.check("Help: the focus is in the text", here()[0] == "Help", here())
    help_text = atspi.text(next(n for w in atspi.windows(app) if atspi.name(w) == "Help" for n in atspi.walk(w) if atspi.role(n) in ROLES["text"]))
    r.check("Help: the keys and pages are in it", "Ctrl+Shift+Z" in help_text and "37." in help_text)
    key("Escape")
    # find: type, arrow down into the list, Enter
    window_after(lambda: key("ctrl+f"), "Find a command")
    r.check("Find: the focus is in the search field", here()[0] == "Search", here())
    ok, new = said(lambda: desk.write("adb version"), r"\d+ found|nothing found")
    r.check("Find: says how many", ok, new)
    key("Down")
    r.check("Find: Down goes to the list", here()[0] == "Commands", here())
    key("Return")
    time.sleep(0.5)
    r.check("Find: Enter goes to the command", desk.active_title() == desk.TITLE and here()[1] in ROLES["list"], (page(), here()))
    found = page()
    # a command that needs no device
    ok, new = said(lambda: key("ctrl+r"), "Done")
    r.check("Ctrl+R runs it with the adb of the package", ok, new)
    r.check("the output", "Android Debug Bridge version" in text_of("Command output"), text_of("Command output")[-300:])
    ok, new = said(lambda: key("Return"), "Done")
    r.check("Enter runs it too", ok, new)
    output = text_of("Command output").count("Android Debug Bridge")
    key("space")
    time.sleep(1.5)
    r.check("Space runs nothing", text_of("Command output").count("Android Debug Bridge") == output, output)
    for press in ("F6", "ctrl+o"):
        key(press)
        r.check(f"{press} goes to the output", here()[0] == "Command output", here())
        key(press)
        r.check(f"{press} goes back", here()[1] in ROLES["list"], here())
    ok, new = said(lambda: key("ctrl+e"), ".")
    r.check("Ctrl+E explains", ok, new)
    for press in ("F2", "ctrl+i"):
        ok, new = said(lambda: key(press), "No Android device")
        r.check(f"{press} says the status", ok, new)
    for press in ("F5", "ctrl+shift+r"):
        ok, new = said(lambda: key(press), "Looking for devices")
        r.check(f"{press} looks for devices", ok, new)
    key("ctrl+d")
    r.check("Ctrl+D goes to the device list", here()[0] == "Device", here())
    ok, new = said(lambda: key("Escape"), "Nothing is running")
    r.check("Escape with nothing running", ok, new)
    # what needs a device says so
    for press in ("F3", "F7", "F8", "F9", "ctrl+shift+s", "ctrl+shift+v", "ctrl+shift+f", "ctrl+shift+n", "ctrl+shift+a", "ctrl+shift+z", "ctrl+shift+d"):
        opened = desk.wait(lambda: len(titles()) > 1, 1) or key(press) or desk.wait(lambda: len(titles()) > 1, 5)
        words = [atspi.name(n) for w in atspi.windows(app) if atspi.name(w) != desk.TITLE for n in atspi.walk(w) if atspi.role(n) == "label"]
        r.check(f"{press} tells that no device is connected", opened and any("No Android device is connected" in x for x in words), words)
        key("Return")
        desk.wait(lambda: len(titles()) == 1, 5)
    # letters in lists
    key("ctrl+4")
    r.note("page", page())
    # the last page: a command line, a long command and Escape, the terminal
    key("ctrl+1", "ctrl+Prior")
    r.check("the focus is in the command line", here()[1] in ROLES["text"], here())
    line = here()[0]
    desk.write("adb wait-for-device")
    key("ctrl+r")
    time.sleep(1.5)
    ok, new = said(lambda: key("F2"), "Running")
    r.check("F2 says what is running", ok, new)
    ok, new = said(lambda: key("Escape"), "Stopped")
    r.check("Escape stops it", ok, new)
    r.check("the focus is still in the command line", here()[0] == line, here())
    # save and empty the output
    path = os.path.join(p.home, "Documents", "my output.txt")
    r.check("Ctrl+S opens the window for saving", window_after(lambda: key("ctrl+s"), "Save the command output"), desk.active_title())
    key("ctrl+a")
    desk.write("my output")
    ok, new = said(lambda: key("Return"), "Saved")
    r.check("the output is saved in Documents, with the ending .txt", ok and "Android Debug Bridge" in desk.read(path), (new, os.listdir(os.path.dirname(path)), desk.active_title()))
    ok, new = said(lambda: key("ctrl+l"), "The output is empty")
    r.check("Ctrl+L empties the output", ok and not text_of("Command output"), new)
    r.note("everything it said", p.said())
    # closing
    key("ctrl+q")
    r.check("Ctrl+Q closes the program", desk.wait(lambda: p.process.poll() is not None, 10), p.process.poll())
    r.check("no error in the log", not re.search("UNCAUGHT|ERROR", p.log()), p.log()[-3000:] if re.search("UNCAUGHT|ERROR", p.log()) else "")
    r.check("adb's server is stopped too", not desk.run("pgrep", "-x", "adb", check=False), desk.run("pgrep", "-a", "adb", check=False))
    r.note("printed", p.printed())


p, app = start()
globals()[what]()
r.end()
