"""Every permission in Android 17 (rule r4): what it does in plain English, and what a PC can do about it."""
import functools
import json
import re

from . import paths

HOW = {
    "grant": "This PC can grant it",
    "appop": "This PC can switch it on",
    "auto": "Given automatically when the app is installed",
    "system": "Reserved for the system",
}
HOW_LONG = {
    "grant": "This PC can give this permission to an app and take it away again, if the app asks for it.",
    "appop": "This PC can switch this on and off for an app, if the app asks for it.",
    "auto": "Android gives this to every app that asks for it. There is nothing to grant.",
    "system": "Android gives this only to apps that are built into the device or come from its maker. This PC cannot grant it, and neither can Shizuku. It needs a rooted device or a changed system.",
}


@functools.lru_cache(maxsize=1)
def data() -> dict:
    return json.loads((paths.package_dir() / "data" / "permissions.json").read_text("utf-8"))


@functools.lru_cache(maxsize=1)
def by_name() -> dict:
    return {p["name"]: p for p in data()["permissions"]}


@functools.lru_cache(maxsize=1)
def plain_words() -> dict:
    """{permission name: what it lets an app do, in simple English}. Written by hand for people who are not programmers."""
    return json.loads((paths.package_dir() / "data" / "plain.json").read_text("utf-8"))


def appops() -> list:
    return json.loads((paths.package_dir() / "data" / "appops.json").read_text("utf-8"))


def keycodes() -> list:
    return json.loads((paths.package_dir() / "data" / "keycodes.json").read_text("utf-8"))


def categories() -> list:
    """[(id, title)]: screen reader essentials first, then every group."""
    return [("reader", "Screen reader essentials"), ("all", "All permissions"),
            ("grantable", "Everything this PC can grant or switch on")] + [tuple(c) for c in data()["categories"]]


def in_category(cat: str) -> list:
    perms = data()["permissions"]
    if cat == "reader":
        return [by_name()[n] for n in data()["screen_reader"]]
    if cat == "all":
        return list(perms)
    if cat == "grantable":
        return [p for p in perms if "grant" in p["how"] or "appop" in p["how"]]
    return [p for p in perms if p["cat"] == cat]


def grantable() -> list:
    return [p for p in data()["permissions"] if "grant" in p["how"]]


def short(name: str) -> str:
    return name.replace("android.permission.", "", 1)


def spoken(name: str) -> str:
    """READ_CONTACTS -> read contacts"""
    return name.split(".")[-1].replace("_", " ").lower()


CAPITALS = {w.lower(): w for w in ("SMS MMS NFC VPN USB TV SIM UWB HDMI MIDI GPS DVB HDR XR VR UI ID API AI NPU GPU CPU IMS SIP RCS IPSEC DNS URI HID OTA IR LED FM PIN PCC UCE ICC TIS VMS EVS ADAS TTS ADB DND").split()}
CAPITALS.update(wifi="Wi-Fi", esim="eSIM", vo2="VO2", ids="IDs", bluetooth="Bluetooth", android="Android", ipsec="IPsec", health="health")


def title(name: str) -> str:
    """The name as words that a speech engine reads well: READ_SMS -> Read SMS"""
    words = [CAPITALS.get(w, w) for w in spoken(name).split()]
    text = " ".join(words)
    return text[:1].upper() + text[1:] if words and words[0].islower() else text


def plain(p: dict) -> str:
    """What the permission lets an app do, in simple words."""
    words = plain_words().get(p["name"])
    if words:
        return words
    owner = f"the app {p['owner']}" if p.get("owner") else "another app or the maker of the device"
    return f"This is not one of Android's own permissions. It was made by {owner}." + (f" Its maker describes it like this: {p['text']}" if p.get("text") else " Its maker gives no description.")


def details(p: dict) -> str:
    """Everything about one permission: plain words first, the technical part last."""
    lines = [plain(p), ""]
    lines += [HOW_LONG[how] for how in p["how"]]
    lines += ["", "Technical details", "Android's name: " + p["name"]]
    if p.get("label"):
        lines.append("Name shown on the phone: " + p["label"])
    if p.get("text") and p["name"] in plain_words():
        lines.append("In the words of Android's makers: " + p["text"])
    if "grant" in p["how"]:
        lines.append("adb commands: pm grant and pm revoke")
    if p.get("op"):
        lines.append("adb command: appops set, with the switch " + p["op"])
    lines.append("Protection level: " + p["level"].replace("|", ", "))
    return "\n".join(lines)


def find(items: list, words: str) -> list:
    """The permissions that hold every word, in their names or in what they do. Those with the words in the name come first."""
    wanted, hits = words.lower().split(), []
    for p in items:
        name = f"{p['name']} {spoken(p['name'])} {p.get('label', '')}".lower()
        if all(w in name for w in wanted):
            hits.append((0, len(hits), p))
        elif all(w in f"{name} {plain(p)} {p['text']}".lower() for w in wanted):
            hits.append((1, len(hits), p))
    return [p for _rank, _place, p in sorted(hits, key=lambda h: h[:2])]


def holders(sh, p: dict) -> list:
    """The apps on the device that have a permission now. sh(command) returns a Result."""
    name, found = p["name"], set()
    if "appop" in p["how"]:
        out = sh(f"cmd appops query-op {p['op']} allow").out
        found.update(re.findall(r"^\s*([A-Za-z]\w*(?:\.\w+)+)\s*$", out, re.M))
    pattern = "^Hidden system packages|^  Package \\[|" + name.replace(".", "\\.") + ": granted=true"
    for longer in ("-t 60 ", ""):                       # a full phone needs more than the usual 10 seconds; old Android versions do not know -t
        out = sh(f"dumpsys {longer}package packages | grep -E '{pattern}'").out
        if "Package [" in out:
            break
    package = ""
    for line in out.splitlines():
        if line.startswith("Hidden system packages"):   # the older copies of updated built-in apps
            break
        m = re.match(r"\s*Package \[([^\]]+)\]", line)
        if m:
            package = m.group(1)
        elif package and line.strip().startswith(name + ": granted=true"):
            found.add(package)
    return sorted(found)


def from_device(text: str) -> list:
    """Permissions in 'pm list permissions -f' that Android itself does not define: the maker's and other apps' own."""
    known, found = by_name(), []
    for part in re.split(r"^\s*\+ permission:", text, flags=re.M)[1:]:
        name = part.split("\n", 1)[0].strip()
        if not name or name in known:
            continue
        def field(key, part=part):
            m = re.search(rf"^\s*{key}:(.*)$", part, re.M)
            value = m.group(1).strip() if m else ""
            return "" if value == "null" else value
        level = field("protectionLevel") or "normal"
        flags = set(re.split(r"[|, ]+", level))
        how = ["grant"] if flags & {"dangerous", "development"} else ["auto"] if "normal" in flags else ["system"]
        found.append({"name": name, "label": field("label"), "text": field("description"), "owner": field("package"),
                      "level": level, "how": how, "cat": "device"})
    return found


def commands(p: dict, package: str, on: bool, user: str = "") -> list:
    from .adb import sh_quote
    q, who = sh_quote(package), f"--user {sh_quote(user)} " if user else ""
    out = []
    if "grant" in p["how"]:
        out.append(f"pm {'grant' if on else 'revoke'} {who}{q} {p['name']}")
    if "appop" in p["how"]:
        uid = "--uid " if p["op"] == "MANAGE_EXTERNAL_STORAGE" else ""
        out.append(f"appops set {who}{uid}{q} {p['op']} {'allow' if on else 'default'}")
    return out
