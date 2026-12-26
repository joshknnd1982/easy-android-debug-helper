"""Every permission in Android 17 (rule r4), with what a PC can do about each one."""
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
    "grant": "adb can grant and revoke this permission with pm grant and pm revoke. The app must ask for it in its own manifest.",
    "appop": "adb can switch this on and off with appops set. The app must ask for it in its own manifest.",
    "auto": "Android gives this to every app that asks for it. There is nothing to grant.",
    "system": "Android gives this only to apps signed by the phone's maker or built into the phone. adb cannot grant it, and neither can Shizuku. It needs a rooted phone or a changed system.",
}


@functools.lru_cache(maxsize=1)
def data() -> dict:
    return json.loads((paths.package_dir() / "data" / "permissions.json").read_text("utf-8"))


@functools.lru_cache(maxsize=1)
def by_name() -> dict:
    return {p["name"]: p for p in data()["permissions"]}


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


def details(p: dict) -> str:
    lines = [p["name"]]
    if p.get("label"):
        lines.append("Name shown on the phone: " + p["label"])
    lines.append(p["text"] or "Android's own source has no description for this permission.")
    for how in p["how"]:
        lines.append(HOW_LONG[how])
    if p.get("op"):
        lines.append("Switch name for appops: " + p["op"])
    lines.append("Protection level: " + p["level"].replace("|", ", "))
    return "\n".join(lines)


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
        found.append({"name": name, "label": field("label"), "text": field("description") or f"Defined by the app {field('package')}.",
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
