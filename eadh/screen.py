"""The device's screen as a list of words, for a PC with a screen reader.

Android's own program uiautomator writes everything on the screen into a small file: names, kinds, states and places.
This module puts that in the order and the form in which a screen reader would read it, and makes the commands that tap,
hold, scroll and type. What is on a screen is personal, so callers run these commands in the way that is not logged.
"""
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

from . import errors
from .adb import sh_quote

FILE = "/data/local/tmp/eadh_screen.xml"
# --compressed leaves out what app makers marked as decoration, which is also what a screen reader gets. The first rm is
# needed because uiautomator says "dumped" even when it wrote nothing: an old file must never look like the present screen.
READ = f"rm -f {FILE}; uiautomator dump --compressed {FILE} 2>&1; cat {FILE} 2>/dev/null; rm -f {FILE}"

KINDS = [       # the end of Android's class name, the word for it
    (r"EditText|AutoCompleteTextView|SearchView\$SearchAutoComplete", "edit box"), (r"Switch\w*|ToggleButton", "switch"), (r"CheckBox|CheckedTextView", "check box"),
    (r"RadioButton", "radio button"), (r"SeekBar|Slider", "slider"), (r"RatingBar", "rating"), (r"ProgressBar", "progress bar"), (r"Spinner", "drop-down list"),
    (r"ImageButton|\w*Button|Chip", "button"), (r"Tab|TabView", "tab"), (r"ImageView|Image", "picture"),
]
FILTERS = [("all", "Everything"), ("tap", "What can be tapped"), ("text", "Text only"), ("edit", "Edit boxes"), ("nameless", "Buttons without a name")]
KEYS = [("KEYCODE_APP_SWITCH", "Recent apps"), ("notifications", "Open the notifications"), ("quick", "Open the quick settings"), ("collapse", "Close the notifications"),
        ("KEYCODE_ENTER", "Enter"), ("KEYCODE_DPAD_CENTER", "OK on a remote control"), ("KEYCODE_DPAD_UP", "Up"), ("KEYCODE_DPAD_DOWN", "Down"), ("KEYCODE_DPAD_LEFT", "Left"),
        ("KEYCODE_DPAD_RIGHT", "Right"), ("KEYCODE_TAB", "Tab"), ("KEYCODE_VOLUME_UP", "Volume up"), ("KEYCODE_VOLUME_DOWN", "Volume down"),
        ("KEYCODE_MEDIA_PLAY_PAUSE", "Play or pause"), ("KEYCODE_ENDCALL", "End the call"), ("KEYCODE_CALL", "Answer the call"), ("KEYCODE_SLEEP", "Turn the screen off")]
SPECIAL_KEYS = {"notifications": "cmd statusbar expand-notifications", "quick": "cmd statusbar expand-settings", "collapse": "cmd statusbar collapse"}


@dataclass
class Item:
    name: str = ""
    kind: str = ""
    states: list = field(default_factory=list)
    box: tuple = (0, 0, 0, 0)           # left, top, right, bottom
    taps: bool = False
    holds: bool = False
    edits: bool = False
    nameless: bool = False              # can be tapped, and the app's maker gave it no name
    app: str = ""
    inner: str = ""                     # the maker's internal name for it
    java: str = ""
    value: str = ""                     # the text in an edit box; never a password
    point: tuple = (0, 0)
    scroll: tuple = ()                  # the box of the list that it is in

    @property
    def line(self) -> str:
        """How it is read in the list, the name first."""
        name = self.name or "No name"
        words = [name if len(name) <= 300 else name[:300] + " and more"]
        if self.edits and self.value and self.value != self.name:
            words.append(self.value[:200])
        return ", ".join(w for w in [*words, self.kind, *self.states] if w).replace("\n", " ")

    @property
    def about(self) -> str:
        """All about it, for the reading box."""
        out = [self.name or "This has no name. The maker of the app forgot to give it one."]
        if self.edits:
            out.append(f"Text in it: {self.value}" if self.value else "It is empty, or a password that is not shown." if "password" in self.kind else "It is empty.")
        what = ", ".join(w for w in [self.kind, *self.states] if w)
        if what:
            out.append(what[0].upper() + what[1:] + ".")
        out.append("It can be tapped" + (" and held." if self.holds else ".") if self.taps else "It can be held." if self.holds else "It is only text or a picture.")
        if self.nameless or not self.name:
            out.append(f"Internal name: {self.inner or 'none'}. Kind in Android: {self.java}.")
        return "\n".join(out)


@dataclass
class Screen:
    items: list = field(default_factory=list)
    app: str = ""
    size: tuple = (0, 0)
    problem: str = ""


def _box(text: str) -> tuple:
    m = re.fullmatch(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", text or "")
    return tuple(map(int, m.groups())) if m else (0, 0, 0, 0)


def _yes(node, key: str) -> bool:
    return node.get(key) == "true"


def _kind(node) -> str:
    last = re.split(r"[./]", node.get("class", ""))[-1]
    return next((word for pattern, word in KINDS if re.fullmatch(pattern, last)), "")


def _acts(node) -> bool:
    return _yes(node, "clickable") or _yes(node, "long-clickable") or _yes(node, "checkable") or _kind(node) in ("edit box", "slider")


def _own(node) -> str:
    """The name that the app gives a thing. A description counts more than the text, as for a screen reader."""
    return (node.get("content-desc") or ("" if _yes(node, "password") else node.get("text")) or "").strip()


def _words_inside(node) -> list:
    """The words in a button or list row, without those that belong to another button inside it."""
    out = []
    for child in node:
        if _acts(child):
            continue
        own = _own(child) if _seen(child) else ""
        out += [own] if own else _words_inside(child)
    return out


def _all_acting(node) -> list:
    return [n for n in node.iter("node") if n is not node and _acts(n) and _seen(n)]


def _seen(node) -> bool:
    left, top, right, bottom = _box(node.get("bounds"))
    return right > left and bottom > top


def _point(box: tuple, avoid: list) -> tuple:
    """Where to tap: the middle, unless another button is there."""
    left, top, right, bottom = box
    for x, y in ((0.5, 0.5), (0.25, 0.5), (0.1, 0.5), (0.75, 0.5), (0.5, 0.15), (0.5, 0.85), (0.05, 0.1)):
        p = (int(left + (right - left) * x), int(top + (bottom - top) * y))
        if not any(a[0] <= p[0] < a[2] and a[1] <= p[1] < a[3] for a in avoid):
            return p
    return (left + right) // 2, (top + bottom) // 2


def _item(node, name: str, scroll: tuple) -> Item:
    box, kind, states = _box(node.get("bounds")), _kind(node), []
    if _yes(node, "password"):
        kind = "password edit box"
    elif not kind and (_yes(node, "clickable") or _yes(node, "long-clickable")):
        kind = "can be tapped" if _yes(node, "clickable") else "can be held"
    elif kind == "picture" and _yes(node, "clickable"):
        kind = "button"
    if _yes(node, "checkable"):
        on = _yes(node, "checked")
        states.append(("on" if on else "off") if kind in ("switch", "can be tapped") else "checked" if on else "not checked")
        kind = "switch" if kind == "can be tapped" else kind
    if _yes(node, "selected"):
        states.append("selected")
    if node.get("enabled") == "false":
        states.append("not available")
    if _yes(node, "focused"):
        states.append("the cursor is here" if "edit" in kind else "has the focus")
    item = Item(name, kind, states, box, _yes(node, "clickable") or _yes(node, "checkable") or "edit" in kind, _yes(node, "long-clickable"), "edit" in kind, app=node.get("package", ""),
                inner=node.get("resource-id", "").rpartition("/")[2], java=node.get("class", ""), scroll=scroll)
    if item.edits:
        hint, text = (node.get("hint") or "").strip(), (node.get("text") or "").strip()
        item.name = (node.get("content-desc") or "").strip() or hint
        if "password" in kind:
            if text and text != hint:
                states.append("filled in")
        elif text != hint:
            item.value = text
    item.nameless = (item.taps or item.holds) and not item.name and not item.value
    item.point = _point(box, [_box(n.get("bounds")) for n in _all_acting(node)])
    return item


def parse(text: str) -> Screen:
    """What uiautomator wrote -> the screen. A problem is told in .problem."""
    start = re.search(r"<\?xml|<hierarchy", text)
    if not start:
        if "null root node" in text:
            return Screen(problem="Android shows nothing that can be read now. The screen may be off. What you can do: press Wake the screen, then read it again.")
        if "idle state" in text:
            return Screen(problem="Something on the screen moves all the time, for example a video or an animation. What you can do: stop it, or press Back or Home, then read the screen again.")
        if re.search(r"uiautomator.*(not found|inaccessible)", text):
            return Screen(problem="This device has no program that can read its screen. What you can do: use the screen reader on the device, or press buttons with the page Buttons, touch and typing.")
        return Screen(problem="The device did not give its screen. " + errors.tell(text))
    try:
        root = ET.fromstring(re.sub(r"&#(?:x[0-9a-fA-F]+|\d+);|[\x00-\x08\x0b\x0c\x0e-\x1f]", _safe, text[start.start():]).strip())
    except ET.ParseError:
        return Screen(problem="The device's answer was cut off. What you can do: read the screen again. If it goes on, press F5 and check the cable.")
    screen, apps = Screen(), {}
    edges = [_box(n.get("bounds")) for n in root.iter("node")]
    screen.size = (max((b[2] for b in edges), default=0), max((b[3] for b in edges), default=0))

    def walk(node, scroll):
        if node.tag != "node":
            for child in node:
                walk(child, scroll)
            return
        box, seen = _box(node.get("bounds")), _seen(node)
        if _yes(node, "scrollable") and seen:
            scroll = box
        own, acts = _own(node), _acts(node)
        if acts and not own and not _kind(node) and box[3] - box[1] > screen.size[1] / 2 and _all_acting(node):
            acts = False            # a whole page that takes taps, for example to close the keyboard: no button with all words of the page in its name
        inside = _words_inside(node) if acts and not own else []
        name = own or ", ".join(dict.fromkeys(inside))
        whole = acts and not name and _all_acting(node)          # a frame around other buttons, not a button that lacks a name
        shown = seen and not whole and (acts or own or _kind(node) in ("progress bar", "rating"))
        if shown:
            screen.items.append(_item(node, name, scroll))
            apps[node.get("package", "")] = apps.get(node.get("package", ""), 0) + 1
        for child in node:
            if acts or (own and node.get("content-desc")):          # its words are read already; only the buttons in it are left
                walk_buttons(child, scroll)
            else:
                walk(child, scroll)

    def walk_buttons(node, scroll):
        if _acts(node):
            walk(node, scroll)
        else:
            for child in node:
                walk_buttons(child, scroll)

    walk(root, ())
    screen.app = max(apps, key=apps.get) if apps else ""
    if not screen.items:
        screen.problem = "There is nothing on the screen that can be read. Some games and pictures hold no words for a screen reader."
    return screen


def _safe(match) -> str:
    """Signs that are not allowed in such a file are left out, so that one strange sign does not hide the whole screen."""
    text = match.group(0)
    if not text.startswith("&"):
        return ""
    number = int(text[3:-1], 16) if text[2] == "x" else int(text[2:-1])
    allowed = number in (9, 10, 13) or 0x20 <= number <= 0xD7FF or 0xE000 <= number <= 0xFFFD or 0x10000 <= number <= 0x10FFFF
    return text if allowed else ""


def show(items: list, which: str) -> list:
    tests = {"all": lambda i: True, "tap": lambda i: i.taps or i.holds, "text": lambda i: not i.taps and not i.holds and i.name, "edit": lambda i: i.edits, "nameless": lambda i: i.nameless}
    return [i for i in items if tests[which](i)]


# ----- doing things ------------------------------------------------------------------------------------------------

def tap(item: Item) -> str:
    return f"input tap {item.point[0]} {item.point[1]}"


def hold(item: Item) -> str:
    x, y = item.point
    return f"input swipe {x} {y} {x} {y} 1000"


def scroll(screen: Screen, item, forward: bool) -> str:
    """One page of the list that the item is in, or else of the biggest list on the screen."""
    boxes = [i.scroll for i in screen.items if i.scroll]
    left, top, right, bottom = item.scroll if item and item.scroll else max(boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1])) if boxes else (0, 0, *screen.size)
    x, high, low = (left + right) // 2, int(top + (bottom - top) * 0.2), int(top + (bottom - top) * 0.8)
    return f"input swipe {x} {low if forward else high} {x} {high if forward else low} 500"


def key(code: str) -> str:
    return SPECIAL_KEYS.get(code) or f"input keyevent {code}"


def can_type(text: str) -> str:
    """The signs in the text that the device command input cannot type."""
    return "".join(dict.fromkeys(c for c in text if not " " <= c <= "~"))


def type_text(text: str) -> list:
    """Android's input command reads %s as a space, so a real %s is typed in two parts."""
    return [f"input text {sh_quote(part.replace(' ', '%s'))}" for part in re.split(r"(?<=%)(?=s)", text) if part]


def fill(item: Item, text: str, enter: bool) -> str:
    """Tap an edit box, replace what is in it, and press Enter when that is wanted."""
    steps = [tap(item), "sleep 1", "input keyevent KEYCODE_MOVE_END"]
    old = min(len(item.value), 400) if item.value else 60 if "filled in" in item.states else 0
    for start in range(0, old, 50):
        steps.append("input keyevent" + " KEYCODE_DEL" * min(50, old - start))
    steps += type_text(text)
    if enter:
        steps.append("input keyevent KEYCODE_ENTER")
    return "; ".join(steps)


WAKE = "input keyevent KEYCODE_WAKEUP; sleep 1; wm dismiss-keyguard; sleep 1"


def unlock(code: str) -> str:
    return "; ".join([WAKE, *type_text(code), "input keyevent KEYCODE_ENTER", "sleep 1"])


# ----- for the maker of the app ------------------------------------------------------------------------------------

def origin(sh, app: str) -> tuple:
    """(version of the app, name of its present screen)"""
    version = re.search(r"versionName=(\S+)", sh(f"dumpsys package {sh_quote(app)} | grep -m 1 versionName=").out)
    activity = re.search(rf"{re.escape(app)}/([\w.$]+)", sh("dumpsys activity activities | grep -m 1 -E 'ResumedActivity'").out)
    return version.group(1) if version else "", activity.group(1) if activity else ""


def report(screen: Screen, version: str, activity: str, device: str) -> str:
    """Only the buttons without a name. Nothing else that is on the screen goes into this text."""
    missing = [i for i in screen.items if i.nameless]
    taps = sum(1 for i in screen.items if i.taps or i.holds)
    lines = ["Buttons that screen readers cannot name", "",
             f"App: {screen.app}" + (f", version {version}" if version else ""), f"Screen: {activity or 'unknown'}", f"Device: {device}",
             f"{len(missing)} of {taps} things on this screen that can be tapped have no text and no content description. A person who uses TalkBack or another screen reader "
             "hears only \"unlabeled\" for them and has to guess.", ""]
    for n, i in enumerate(missing, 1):
        left, top, right, bottom = i.box
        lines.append(f"{n}. {i.java}, resource id: {i.inner or 'none'}, bounds: left {left}, top {top}, right {right}, bottom {bottom}")
    lines += ["", "How to repair it: give each of them a short name with android:contentDescription in the layout, or with contentDescription in the semantics or Icon in Jetpack Compose. "
              "For an edit box use android:hint or a label with android:labelFor. Android's guide: https://developer.android.com/guide/topics/ui/accessibility/apps"]
    return "\n".join(lines) + "\n"
