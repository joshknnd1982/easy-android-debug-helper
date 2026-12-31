"""What does a screen reader say in the installed program, and do all keys reach the program while it runs? heard.py orca|linda PROGRAM READER...

Every line shows what was pressed and what the screen reader said because of it."""
import json
import os
import re
import subprocess
import sys
import time

import desk

which, command, reader_command = sys.argv[1], sys.argv[2], sys.argv[3:]
folder, r = desk.fresh_folder("heard-" + which), desk.Report()
subprocess.run([sys.executable, os.path.join(desk.HERE, "expected.py"), folder + "/expected.json"], check=True, timeout=120)
expected = json.loads(desk.read(folder + "/expected.json"))
desk.accessible()
reader = desk.Reader(which, reader_command, folder)
r.check(f"{which} starts", reader.ready(), desk.read(reader.printed)[-1500:])
p = desk.Program([command], folder)
r.check("the window comes up", p.wait_for_window(), p.printed())
time.sleep(4)


def press(*keys, seconds=1.2):
    said = reader.after(lambda: desk.key(*keys), seconds)
    print(f"        {' '.join(keys)}: {said}", flush=True)
    return " | ".join(said)


def write(text, seconds=1.5):
    said = reader.after(lambda: desk.write(text), seconds)
    print(f"        typed {text!r}: {said}", flush=True)
    return " | ".join(said)


def plain(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def hears(what, said, *words):
    missing = [w for w in words if plain(w) not in plain(said)]
    return r.check(what, not missing, f"missing {missing} in {said!r}" if missing else "")


def program_says(act, words):
    """The program itself sends a message like this: the key has reached it."""
    before = len(p.said())
    act()
    return desk.wait(lambda: any(re.search(words, s) for s in p.said()[before:]), 5), p.said()[before:]


start = " | ".join(reader.new())
print("        at the start:", start)
hears("the title of the window", start, desk.TITLE)
hears("the welcome, a message of the program", start, "Welcome to Josh Kennedy's Easy Android Debug Helper")
hears("the first control", start, expected["pages"][0][1][0][1])
r.check("the way of the messages", p.said() and all(s.startswith(f"[{which}]") for s in p.said()), p.said()[:3])

print("--- the first page, control by control")
for kind, label in expected["pages"][0][1][1:]:
    hears(f"{kind} {label!r}", press("Tab"), label)
print("--- every page: its name, and the first control")
press("ctrl+1")
for i, (title, controls) in enumerate(expected["pages"][1:] + expected["pages"][:1]):
    said = press("ctrl+Tab", seconds=1.6)
    kind, label = controls[0]
    hears(f"page {title!r}", said, *([title, label] if kind != "list" else [label]))
print("--- a list of commands")
press("ctrl+f")
write("battery")
hears("the list of results", press("Down"), "Commands")
said = press("Return", seconds=2)
for key in ("Down", "Down", "Up"):
    r.check(f"{key} reads a row", press(key))
press("Tab")
press("Down")
print("--- the list of permissions, with columns")
press("ctrl+4")
for _ in range(5):
    said = press("Tab")
hears("the list and its first row", said, "Permissions", "Write secure settings")
for key in ("Down", "Down", "Up", "End", "Home"):
    said = press(key)
    r.check(f"{key} reads the name and the state", "This PC can" in said or "Reserved" in said or "Given" in said or "Only" in said or "restricted" in said.lower(), said)
said = press("ctrl+e", seconds=3)
r.check("Ctrl+E explains", len(said) > 40, said)
said = press("Tab", seconds=2)
hears("the explanation is after the list", said, "What this permission does")
print("--- a text field")
press("ctrl+4")
hears("typing", write("ab"), "a")
press("BackSpace")
press("Home")
press("ctrl+a")
print("--- a choice")
press("Tab"), press("Tab")
hears("a choice: name and value", press("Tab"), "Category")
for key in ("Down", "Down", "Up", "s", "End"):
    r.check(f"{key} reads the new value", press(key))
print("--- a window of its own")
hears("F1 opens the help", press("F1", seconds=2.5), "Help")
press("Down"), press("Down")
press("Escape")
said = press("F9", seconds=2.5)
hears("a question or message window is read", said, "No Android device is connected")
press("Return")
print("--- messages")
for keys in (("F2",), ("ctrl+i",), ("F2", "F2")):
    hears(f"{' '.join(keys)}: the status", press(*keys, seconds=4), "No Android device is connected")
print("--- every documented key while the screen reader runs")
KEYS = [("F1", "window", "Help"), ("ctrl+h", "window", "Help"), ("F2", "says", "No Android"), ("ctrl+i", "says", "No Android"), ("F3", "window", "Easy Android Debug Helper"), ("ctrl+shift+v", "window", "Easy Android Debug Helper"),
        ("F5", "says", "Looking for devices"), ("ctrl+shift+r", "says", "Looking for devices"), ("F7", "window", "Easy Android Debug Helper"), ("ctrl+shift+a", "window", "Easy Android Debug Helper"),
        ("F8", "window", "Easy Android Debug Helper"), ("ctrl+shift+n", "window", "Easy Android Debug Helper"), ("F9", "window", "Easy Android Debug Helper"), ("ctrl+shift+s", "window", "Easy Android Debug Helper"),
        ("ctrl+shift+f", "window", "Easy Android Debug Helper"), ("ctrl+shift+z", "window", "Easy Android Debug Helper"), ("ctrl+shift+d", "window", "Easy Android Debug Helper"),
        ("ctrl+g", "window", "Go to page"), ("ctrl+f", "window", "Find a command"), ("ctrl+shift+p", "says", "Appear installed from Google Play page"), ("ctrl+shift+e", "says", "Factory reset page"),
        ("ctrl+5", "says", "Sideload apps page"), ("ctrl+Next", "says", "Take back changes page"), ("ctrl+Prior", "says", "Sideload apps page"), ("ctrl+Tab", "says", "Take back changes page"), ("ctrl+shift+Tab", "says", "Sideload apps page"),
        ("ctrl+e", "says", "."), ("Escape", "says", "Nothing is running"), ("ctrl+l", "says", "The output is empty"), ("ctrl+s", "says", "There is no output")]
for key, how, words in KEYS:
    if how == "says":
        ok, new = program_says(lambda: desk.key(key), words)
    else:
        desk.key(key)
        ok = desk.wait(lambda: desk.active_title() == words, 5)
        new = desk.active_title()
        desk.key("Escape")
        desk.wait(lambda: desk.active_title() == desk.TITLE, 5)
        time.sleep(0.3)
    r.check(f"{key} reaches the program", ok, new if not ok else "")
hears("Ctrl+O goes to the output", press("ctrl+o"), "Command output")
hears("F6 goes back and forth", press("F6") + press("F6"), "Command output")
hears("Ctrl+D goes to the devices", press("ctrl+d"), "Device")
hears("Ctrl+R on a page without a command", press("ctrl+1", "ctrl+r", seconds=3), "No Android device is connected")
desk.key("Escape")
time.sleep(1)
ok, new = program_says(lambda: desk.key("alt+l"), "Looking for devices")
r.check("Alt with the letter of a button presses it", ok, new if not ok else "")
desk.key("ctrl+q")
r.check("Ctrl+Q closes the program", desk.wait(lambda: p.process.poll() is not None, 10))
print(p.log()[-2500:] if r.bad else "")
r.end()
