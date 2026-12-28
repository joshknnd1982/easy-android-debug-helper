"""Remember how a device was before this program changed it, and put all of it back.

Before a command changes something, its former state is read from the device and written to a small file on this PC. Only
the first state is kept: that is the one to go back to. The record is made before the change, so a pulled cable or a
closed program loses nothing. What is shown and taken back is always the difference between the record and the device as
it is now, so things that somebody already put back by hand are left alone.

Speech comes first when everything is taken back. The screen reader that shall speak afterwards is turned on and checked
before permissions are taken away, because Android ends an app's process when it loses a permission.
"""
import hashlib
import json
import os
import re
import shlex
import threading
import time
from dataclasses import dataclass, field

from . import errors, log, newreader, origin, paths, permissions, rescue, screenreader
from .adb import looks_failed, sh_quote
from .screenreader import POWERS, full_component, is_helper, reader_name, split_services

SERVICES = "enabled_accessibility_services"
SPEECH = ("tts_default_synth", "tts_default_rate", "tts_default_pitch", "tts_default_locale", SERVICES, "accessibility_enabled", *rescue.SHORTCUT)
ACCESS = ("permission", "op", "battery", "data", "listener", "dnd")            # what one app may do
KEEP_OPS = ("ACCESS_RESTRICTED_SETTINGS", "BIND_ACCESSIBILITY_SERVICE", "ACCESS_ACCESSIBILITY")     # a screen reader that stays on needs these
UID_OPS = ("MANAGE_EXTERNAL_STORAGE",)
CONNECTION = ("adb_wifi_enabled", "adb_enabled", "development_settings_enabled")      # without them the PC may lose the device
SETTING_NAMES = {
    "tts_default_synth": "Speech engine", "tts_default_rate": "Speech rate", "tts_default_pitch": "Speech pitch", "tts_default_locale": "Speech language",
    SERVICES: "Screen reader and other accessibility services", "accessibility_enabled": "Screen reader and other accessibility services",
    "accessibility_shortcut_target_service": "Volume key shortcut", "accessibility_shortcut_on_lock_screen": "Volume key shortcut on the lock screen",
    "accessibility_shortcut_dialog_shown": "Volume key shortcut without a question first",
    "hidden_api_policy": "Android's hidden functions for all apps", "adb_allowed_connection_time": "How long the device trusts this PC", "adb_wifi_enabled": "Wireless debugging",
}
STREAM_NAMES = {"0": "phone call", "1": "system sound", "2": "ringtone", "3": "media", "4": "alarm", "5": "notification", "8": "dial tone", "10": "accessibility", "11": "assistant"}


class Unknown(Exception):
    """The device has no such thing."""


class Silent(Exception):
    """The device does not answer at all, for example because the cable was pulled."""


def must_answer(sh) -> None:
    """No answer must never be taken for: everything is as before."""
    if "still here" not in sh("echo still here").out:
        raise Silent


# ----- which things does a command change --------------------------------------------------------------------------

def split_commands(text: str) -> list:
    """A line for the device's shell as lists of words, one for each command in it."""
    try:
        lexer = shlex.shlex(text.replace("\n", ";"), posix=True, punctuation_chars=True)
        lexer.whitespace_split, lexer.commenters = True, ""
        words = list(lexer)
    except ValueError:
        return []
    out = [[]]
    for word in words:
        if word and set(word) <= set("();<>|&"):
            out.append([])
        else:
            out[-1].append(word)
    return [c for c in out if c]


def _user(args: list):
    """Take --user N out of the words."""
    args, user = list(args), ""
    if "--user" in args:
        i = args.index("--user")
        user = args[i + 1] if i + 1 < len(args) else ""
        del args[i:i + 2]
    return user, args


SAME = {"package": ["pm"], "settings": ["settings"], "appops": ["appops"], "activity": ["am"], "window": ["wm"], "deviceidle": ["dumpsys", "deviceidle"]}


def touches(command: str) -> list:
    """Keys of everything that a device command changes and this program can put back."""
    found = []
    for a in split_commands(command):
        if a[0] == "cmd" and len(a) > 1 and a[1] in SAME:
            a = SAME[a[1]] + a[2:]
        user, a = _user(a)
        verb = a[1] if len(a) > 1 else ""
        if a[0] == "settings" and verb in ("put", "delete") and len(a) > 3:
            found.append(("setting", user, a[2], a[3]))
        elif a[0] == "pm" and verb in ("grant", "revoke") and len(a) == 4 and "--all-permissions" not in a:
            found.append(("permission", user, a[2], a[3]))
        elif a[0] == "pm" and verb in ("enable", "disable", "disable-user", "disable-until-used", "default-state") and len(a) == 3 and "/" not in a[2]:
            found.append(("state", user, a[2]))
        elif a[0] == "pm" and verb == "uninstall" and user:                 # a built-in app taken away from one user
            found.append(("removed", user, a[-1]))
        elif a[0] == "eadh_source" and len(a) > 1 and "." in verb:          # see origin.py
            found.append(("source", user, verb))
        elif a[0] == "appops" and verb == "set":
            rest = [w for w in a[2:] if w != "--uid"]
            if len(rest) == 3 and "." in rest[0]:
                found.append(("op", user, rest[0], rest[1], "uid" if "--uid" in a else ""))
        elif a[:3] == ["dumpsys", "deviceidle", "whitelist"]:
            found += [("battery", w[1:]) for w in a[3:] if w[:1] in ("+", "-") and len(w) > 1]
        elif a[:2] == ["cmd", "netpolicy"] and len(a) == 5 and a[2] in ("add", "remove") and a[3].startswith("restrict-background-") and a[4].isdigit():
            found.append(("data", a[4]))
        elif a[:2] == ["cmd", "notification"] and len(a) > 3 and a[2] in ("allow_listener", "disallow_listener"):
            found.append(("listener", full_component(a[3])))
        elif a[:2] == ["cmd", "notification"] and len(a) > 3 and a[2] in ("allow_dnd", "disallow_dnd"):
            found.append(("dnd", a[3]))
        elif (a[:3] == ["cmd", "media_session", "volume"] or a[:2] == ["media", "volume"]) and "--stream" in a[:-1] and ("--set" in a or "--adj" in a):
            found.append(("volume", a[a.index("--stream") + 1]))
        elif a[0] == "wm" and verb in ("density", "size") and len(a) == 3:
            found.append((verb,))
        if (a[0] == "am" and verb == "force-stop") or (found and found[-1][0] in ("state", "removed")):
            found.append(("setting", "", "secure", SERVICES))               # Android turns a stopped screen reader off
    return list(dict.fromkeys(found))


# ----- reading the device ------------------------------------------------------------------------------------------

def granted_for(dump: str, user: str = "") -> set:
    """Granted permissions in the text of dumpsys package, for one user."""
    text = dump.split("\nHidden system packages:")[0]
    common, *users = re.split(r"^\s+User (\d+):", text, flags=re.M)
    own = next((body for number, body in zip(users[::2], users[1::2]) if number == (user or "0")), "")
    return screenreader.granted_permissions(common + "\n" + own)


class State:
    """The device as it is now. Every question is asked once."""

    def __init__(self, sh):
        self.sh, self.answers, self.ops, self.notifications = sh, {}, {}, None

    def ask(self, command: str) -> str:
        if command not in self.answers:
            r = self.sh(command)
            if r.code != 0:
                raise Unknown(r.out)
            self.answers[command] = r.out
        return self.answers[command]

    def packages(self, flag: str) -> set:
        return set(re.findall(r"^package:([\w.]+)", self.ask(f"pm list packages {flag}".strip()), re.M))

    def load_ops(self, user: str, package: str, names) -> None:
        """Ask for switches by name. The full list of an app mixes values of the app and of its number."""
        wanted = [n for n in dict.fromkeys(names) if (user, package, n) not in self.ops and re.fullmatch(r"[\w:]+", n)]
        if not wanted:
            return
        who = f"--user {sh_quote(user)} " if user else ""
        out = self.sh(f'for o in {" ".join(wanted)}; do echo "@ $o"; appops get {who}{sh_quote(package)} $o 2>&1; done').out
        for block in re.split(r"^@ ", out, flags=re.M)[1:]:
            name, _, text = block.partition("\n")
            if re.search(r"^Error|Exception|Unknown|not found|No UID", text, re.M):
                continue
            mode = {bool(m.group(1)): m.group(2) for m in re.finditer(r"^\s*(Uid mode: )?[\w:]+: (allow|ignore|deny|default|foreground)", text, re.M)}
            self.ops[(user, package, name.strip())] = (mode.get(False, "default"), mode.get(True, "default"))

    def read(self, key: tuple):
        """The present value of one thing. Raises Unknown."""
        kind = key[0]
        if kind == "setting":
            _k, user, space, name = key
            value = self.ask(f"settings get {f'--user {sh_quote(user)} ' if user else ''}{space} {sh_quote(name)}").strip()
            return None if value == "null" else value
        if kind == "permission":
            _k, user, package, name = key
            dump = self.ask(f"dumpsys package {sh_quote(package)}")
            if f"Package [{package}]" not in dump:
                raise Unknown("the app is not on the device")
            return name in granted_for(dump, user)
        if kind == "op":
            _k, user, package, op, uid = key
            self.load_ops(user, package, [op])
            if (user, package, op) not in self.ops:
                raise Unknown("this switch is not on the device")
            return self.ops[(user, package, op)][bool(uid)]
        if kind == "battery":
            return bool(re.search(rf"(?:^|,){re.escape(key[1])}(?:,|\s|$)", self.ask("dumpsys deviceidle whitelist"), re.M))
        if kind == "data":
            for color in ("white", "black"):
                if key[1] in re.findall(r"\b\d+\b", self.ask(f"cmd netpolicy list restrict-background-{color}list")):
                    return color
            return "none"
        if kind in ("listener", "dnd"):
            if self.notifications is None:
                self.notifications = screenreader.notification_access(self.sh)
            allowed = self.notifications[kind]
            if allowed is None:
                raise Unknown("the device did not say who may do this")
            return key[1] in allowed
        if kind == "volume":
            found = rescue._volume(self.sh, int(key[1]))
            if not found:
                raise Unknown("the device did not say how loud it is")
            return found[1]
        if kind == "source":
            found = origin.parse(self.ask("pm list packages -i"))
            if key[2] not in found:
                raise Unknown("the app is not on the device")
            return found[key[2]]
        if kind in ("state", "removed", "installed"):
            who = f"--user {sh_quote(key[1])}" if kind != "installed" and key[1] else ""
            if kind != "state":
                return key[-1] in self.packages(who)
            if key[2] not in self.packages(f"-u {who}".strip()):
                raise Unknown("the app is not on the device")
            return "off" if key[2] in self.packages(f"-d {who}".strip()) else "on"
        if kind in ("density", "size"):
            m = re.search(r"Override \w+: (\S+)", self.ask(f"wm {kind}"))
            return m.group(1) if m else None
        raise Unknown(kind)


def same(key: tuple, one, two) -> bool:
    if key[0] == "setting" and key[-1] == SERVICES:                         # the order and short names do not matter
        return {full_component(s) for s in split_services(one or "")} == {full_component(s) for s in split_services(two or "")}
    return one == two


def back_commands(key: tuple, was, now) -> list:
    """Device commands that turn the present value into the former one."""
    kind = key[0]
    who = f"--user {sh_quote(key[1])} " if kind in ("setting", "permission", "op", "state", "removed") and key[1] else ""
    if kind == "setting":
        _k, _u, space, name = key
        return [f"settings delete {who}{space} {sh_quote(name)}" if was is None else f"settings put {who}{space} {sh_quote(name)} {sh_quote(was)}"]
    if kind == "permission":
        return [f"pm {'grant' if was else 'revoke'} {who}{sh_quote(key[2])} {sh_quote(key[3])}"]
    if kind == "op":
        return [f"appops set {who}{'--uid ' if key[4] else ''}{sh_quote(key[2])} {key[3]} {was}"]
    if kind == "battery":
        return [f"dumpsys deviceidle whitelist {'+' if was else '-'}{sh_quote(key[1])}"]
    if kind == "data":
        return [f"cmd netpolicy {'remove' if was == 'none' else 'add'} restrict-background-{now if was == 'none' else was}list {key[1]}"]
    if kind == "listener":
        return [f"cmd notification {'allow' if was else 'disallow'}_listener {sh_quote(key[1])}"]
    if kind == "dnd":
        return [f"cmd notification {'allow' if was else 'disallow'}_dnd {sh_quote(key[1])}"]
    if kind == "volume":
        return [f"cmd media_session volume --stream {key[1]} --set {was}"]
    if kind == "source":
        return [origin.command(key[2], was)]
    if kind == "state":
        return [f"pm {'enable' if was == 'on' else 'disable-user'} {who}{sh_quote(key[2])}"]
    if kind == "removed":
        return [f"cmd package install-existing {who}{sh_quote(key[2])}"] if was else []
    if kind == "installed":
        return [f"pm uninstall {sh_quote(key[1])}"] if not was else []
    return [f"wm {kind} {was or 'reset'}"]


# ----- the file on this PC -----------------------------------------------------------------------------------------

class Book:
    """changes.json: for every device what was changed and how it was before."""

    def __init__(self, path=None):
        self.path, self.lock = path or paths.data_dir() / "changes.json", threading.RLock()
        self.devices = {}
        try:
            for name, d in json.loads(self.path.read_text("utf-8")).items():
                self.devices[name] = {"mark": d["mark"], "items": {tuple(i["key"]): {"was": i["was"], "name": i["name"]} for i in d["items"]}}
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            log.error("the record of changes is damaged; a copy is kept")
            self.devices = {}
            try:
                os.replace(self.path, self.path.with_suffix(".damaged.json"))
            except OSError:
                pass

    def save(self) -> None:
        with self.lock:
            text = json.dumps({name: {"mark": d["mark"], "items": [{"key": list(k), **v} for k, v in d["items"].items()]} for name, d in self.devices.items() if d["items"]}, indent=1)
            temp = self.path.with_suffix(".tmp")
            try:
                temp.write_text(text, "utf-8")
                os.replace(temp, self.path)
            except OSError:
                log.error("the record of changes could not be saved")

    def items(self, name: str, mark: str = "") -> dict:
        """What was recorded for a device. A device that was erased since then starts with an empty record."""
        with self.lock:
            d = self.devices.setdefault(name, {"mark": mark, "items": {}})
            if mark and d["mark"] and mark != d["mark"]:
                log.info("the device was set up anew; its old record is not valid any more")
                d["items"] = {}
            d["mark"] = mark or d["mark"]
            return d["items"]


def identify(sh, serial: str):
    """(name, mark): the same name over USB and Wi-Fi, and a mark that changes when the device is erased."""
    must_answer(sh)
    name = sh("getprop ro.serialno").out.strip()
    number = sh("settings get secure android_id").out.strip()
    good = re.fullmatch(r"[\w.:-]{4,}", name) and name.lower() != "unknown"
    return (name if good else serial), (hashlib.sha256(number.encode()).hexdigest()[:16] if re.fullmatch(r"[0-9a-f]{8,}", number) else "")


class Recorder:
    """Stands between a job and the device. Call before(command) before the command runs."""

    def __init__(self, sh, book: Book, serial: str):
        self.sh, self.book, self.serial, self.known, self.state = sh, book, serial, None, State(sh)

    @property
    def items(self) -> dict:
        if self.known is None:
            self.known = self.book.items(*identify(self.sh, self.serial))
        return self.known

    def before(self, command: str) -> None:
        self.remember(touches(command))

    def remember(self, keys: list) -> None:
        """A problem here is only logged: it must never keep speech from coming back."""
        try:
            new = [k for k in keys if k not in self.items]
            for key in new:
                if key[0] == "op":                                          # a whole set of switches follows, so ask for all in one go
                    self.state.load_ops(key[1], key[2], [key[3], *(o for p in POWERS for o in p.ops)])
                try:
                    was = self.state.read(key)
                except Unknown:
                    continue
                self.items[key] = {"was": was, "name": self.name(key)}
            if new:
                self.book.save()
        except Exception:
            log.error("the state before a change could not be recorded")

    def name(self, key: tuple) -> str:
        """The app behind a number, because the number alone means nothing later."""
        if key[0] != "data":
            return ""
        m = re.search(r"^package:([\w.]+)", self.sh(f"pm list packages --uid {key[1]}").out, re.M)
        return m.group(1) if m else ""

    def apps(self) -> set:
        """What is installed now. Empty when the device does not tell."""
        try:
            return State(self.sh).packages("")
        except Unknown:
            return set()

    def installed(self, package: str) -> None:
        """This program installed an app that was not there before."""
        try:
            self.items.setdefault(("installed", package), {"was": False, "name": ""})
            self.book.save()
        except Exception:
            log.error("an installed app could not be recorded")


# ----- telling what was changed ------------------------------------------------------------------------------------

@dataclass
class Row:
    """One line for the user. It can stand for several things that belong together."""
    text: str
    keys: list
    app: str = ""
    name: str = ""                      # without the values


def pending(sh, items: dict) -> dict:
    """{key: (was, now)} for everything that is not as it was before. Raises Silent."""
    state, out, ops = State(sh), {}, {}
    for key in items:
        if key[0] == "op":
            ops.setdefault((key[1], key[2]), []).append(key[3])
    for (user, package), names in ops.items():
        state.load_ops(user, package, names)
    for key, item in items.items():
        try:
            now = state.read(key)
        except Unknown:
            continue                                                        # the app is gone, and its rights with it
        if key[0] == "removed" and not item["was"]:
            continue
        if not same(key, item["was"], now):
            out[key] = (item["was"], now)
    must_answer(sh)
    return out


def app_name(package: str) -> str:
    return screenreader.COMPANIONS.get(package) or screenreader.KNOWN_READERS.get(package) or rescue.ENGINE_NAMES.get(package, package)


def _title(key: tuple) -> str:
    kind, name = key[0], key[3] if key[0] in ("permission", "op") else ""
    if kind == "permission":
        return next((p.title for p in POWERS if name in p.perms), permissions.spoken(name).capitalize())
    if kind == "op":
        return next((p.title for p in POWERS if name in p.ops), name.split(":")[-1].replace("_", " ").capitalize())
    if kind in ("battery", "data", "listener", "dnd"):
        return next(p.title for p in POWERS if p.kind == kind)
    return ""


def _word(key: tuple, value) -> str:
    kind = key[0]
    if kind == "setting" and key[3] == SERVICES:
        return " and ".join(app_name(s.split("/")[0]) for s in split_services(value or "")) or "none"
    if kind == "setting" and key[3] == "accessibility_shortcut_target_service":
        return " and ".join(app_name(s.split("/")[0]) for s in split_services(value or "")) or "not set"
    if kind == "setting" and key[3] == "tts_default_synth":
        return app_name(value) if value else "Android's own choice"
    if kind == "source":
        return origin.source_name(value)
    if value is None:
        return "normal"
    if value == "":
        return "empty"
    if isinstance(value, bool):
        return "on" if value else "off"
    if kind == "data":
        return {"white": "on", "black": "blocked", "none": "off"}[value]
    if kind == "op":
        return {"allow": "on", "default": "normal", "ignore": "on" if key[3].startswith("AUTO_REVOKE") else "off", "deny": "off"}.get(value, value)
    return str(value)


def rows(found: dict, items: dict) -> list:
    """The changes in words, those for speech first, then app by app. Several names for one thing make one line."""
    groups = {}
    for key, (was, now) in found.items():
        kind, app, values = key[0], "", f"was {_word(key, was)}, is {_word(key, now)}"
        if kind in ACCESS:
            app = items[key]["name"] or key[1] if kind == "data" else key[1].split("/")[0] if kind in ("battery", "listener", "dnd") else key[2]
            title = _title(key)
            name, text = f"{app_name(app)}: {title}", f"{app_name(app)}: {title}, {values}"
        elif kind == "source":
            app, title, name = key[2], kind, f"{app_name(key[2])}: Appears installed from"
            text = f"{name}, {values}"
        elif kind in ("state", "removed", "installed"):
            app, title = key[-1], kind
            name = text = app_name(app) + ": " + {"state": f"the app was turned {was}, is turned {now}", "removed": "the built-in app was removed", "installed": "the app was installed by this program"}[kind]
        else:
            title = (SETTING_NAMES.get(key[3], f"Setting {key[3]}") if kind == "setting" else f"{STREAM_NAMES.get(key[1], 'other').capitalize()} volume" if kind == "volume" else f"Screen {kind}")
            name, text = title, f"{title}: {values}"
        group = groups.setdefault((app, title), Row(text, [], app, name))
        if key[-1] == SERVICES:                                             # says more than its on or off switch
            group.text = text
        group.keys.append(key)
    speech = [SETTING_NAMES[s] for s in SPEECH]
    order = {id(g): (0 if t in speech else 1 if not a else 3 if t == "installed" else 2, app_name(a).lower() if a else "", g.text.lower()) for (a, t), g in groups.items()}
    return sorted(groups.values(), key=lambda g: order[id(g)])


# ----- speech after taking back ------------------------------------------------------------------------------------

@dataclass
class Speech:
    services: list = field(default_factory=list)
    engine: str = ""                    # empty: Android's own choice

    @property
    def readers(self) -> list:
        """The screen readers among them. When no name tells, every service that is not a known helper."""
        return [s for s in self.services if screenreader.is_reader(s)] or [s for s in self.services if not is_helper(s)]

    @property
    def packages(self) -> set:
        return {s.split("/")[0] for s in self.services} | ({self.engine} if self.engine else set())

    def describe(self) -> str:
        reader = " and ".join(reader_name(s) for s in self.readers) or "no screen reader"
        return f"{reader}, " + (f"speech engine {newreader.engine_name(self.engine)}" if self.engine else "Android's own speech engine")


def is_speech(key: tuple) -> bool:
    return key[0] == "setting" and key[2] == "secure" and key[3] in SPEECH


def speech_now(sh) -> Speech:
    return Speech(screenreader.enabled_services(sh), rescue.current_engine(sh))


def speech_before(sh, items: dict) -> Speech:
    """What would speak if everything were as before. Apps that are gone since then are left out."""
    now = speech_now(sh)
    services, engine = items.get(("setting", "", "secure", SERVICES)), items.get(("setting", "", "secure", "tts_default_synth"))
    if services:
        there = screenreader.accessibility_services(sh)
        old = [full_component(s) for s in split_services(services["was"] or "")]
        now.services = [s for s in old if s in there]
        readers = Speech(old).readers
        if readers and not set(readers) & set(now.services):                # the old screen reader was removed: another one must speak
            instead = rescue.reader_to_start(sh)
            now.services += [full_component(instead)] if instead else []
    if engine:
        ready = {e.package for e in rescue.engines(sh) if e.state == "ready"}
        now.engine = engine["was"] if engine["was"] in ready else ""
    return now


# ----- taking back -------------------------------------------------------------------------------------------------

@dataclass
class Outcome:
    ok: bool = False
    summary: str = ""
    speaks: bool = False                # a screen reader should be speaking now


def _runs(sh, speech: Speech) -> bool:
    """True when the screen reader has a living process."""
    if not speech.readers:
        return True
    for attempt in range(8):
        if any(newreader.is_running(sh, s) for s in speech.readers):
            return True
        if attempt == 3:
            rescue.restart_services(sh, speech.services)
        time.sleep(newreader.WAIT)
    return False


def take_back(sh, book: Book, items: dict, keys=None, keep_speech: bool = False, remove_apps: bool = False, report=None, stop=None, wireless: bool = False) -> Outcome:
    """Put things back as they were. sh must not record. keys: only these things; otherwise all of them.
    wireless: the device is connected over Wi-Fi, so that connection has to stay."""
    try:
        return _take_back(sh, book, items, keys, keep_speech, remove_apps, report or (lambda text: None), stop, wireless)
    except Silent:
        return Outcome(False, "The device does not answer. Nothing is forgotten. What you can do: connect it again, unlock it, press F5 and repeat this. If it is silent, press F9 then.")


def _take_back(sh, book, items, keys, keep_speech, remove_apps, tell, stop, wireless) -> Outcome:
    found = pending(sh, items)
    todo = [k for k in found if (keys is None or k in keys) and (remove_apps or k[0] != "installed") and not (keep_speech and is_speech(k))]
    if not todo:
        return Outcome(True, "Nothing had to be put back." if not found else "Nothing was put back; it all stays as you chose.", bool(speech_now(sh).readers))
    speech_keys = [k for k in todo if is_speech(k)]
    chosen = {k: items[k] for k in speech_keys}
    speech = speech_before(sh, chosen) if chosen else speech_now(sh)
    reasons, stay = {}, set()

    if speech_keys:                                                         # 1. the right screen reader speaks
        before = speech_now(sh)
        for key in speech_keys:
            if key[3] == SERVICES and not same(key, found[key][0], ":".join(speech.services)):
                stay.add(key)                                               # a service from before is gone
            if key[3] in (SERVICES, "accessibility_enabled"):
                continue
            was = found[key][0]
            if key[3] == "tts_default_synth" and was != (speech.engine or None):
                was = speech.engine or None                                 # that engine is gone; Android's own choice speaks
                stay.add(key)
            r = sh(back_commands(key, was, found[key][1])[0])
            if looks_failed(r.code, r.out):
                tell(f"{SETTING_NAMES[key[3]]}: not changed. {r.why}")
        switched = {k[3] for k in speech_keys} & {"tts_default_synth", SERVICES, "accessibility_enabled"}
        if switched and speech.services:
            rescue.restart_services(sh, speech.services)
        elif switched:
            for command in screenreader.service_commands([]):
                sh(command)
        if switched and not _runs(sh, speech):
            must_answer(sh)
            for key in ("tts_default_synth", SERVICES):                     # better the present speech than none
                value = before.engine or None if key == "tts_default_synth" else ":".join(before.services)
                rescue.put_setting(sh, key, value)
            rescue.restart_services(sh, before.services)
            return Outcome(False, f"{reader_name(speech.readers[0])} did not start, so the speech of now is on again and nothing else was taken back.", bool(before.readers))
        tell(f"Speech: {speech.describe()}.")

    first = items.get(("setting", "", "secure", SERVICES))
    ran_without = {full_component(s).split("/")[0] for s in (split_services(first["was"] or "") if first else speech.services)}     # was on before any change
    needy = {s.split("/")[0] for s in speech.services} - ran_without
    restart = False
    order = {"permission": 1, "op": 1, "battery": 1, "data": 1, "listener": 1, "dnd": 1, "setting": 2, "source": 2, "removed": 3, "state": 4, "volume": 5, "installed": 6}
    for key in sorted((k for k in todo if not is_speech(k)), key=lambda k: 9 if k[-1] in CONNECTION else order.get(k[0], 5)):       # 2. all the rest
        if stop and stop.is_set():
            break
        (was, now), row = found[key], rows({key: found[key]}, items)[0]
        name = row.name
        if key[0] == "source" and ("installed", key[2]) in todo and key[2] not in speech.packages:
            continue                                                        # it is removed anyway
        if key[0] == "op" and key[3] in KEEP_OPS and key[2] in needy:
            stay.add(key)
            tell(f"{name}: stays, because the screen reader that is on needs it.")
            continue
        if key[-1] in CONNECTION and wireless:
            stay.add(key)
            tell(f"{name}: stays, because the device is connected over Wi-Fi. Connect it with a cable and repeat this, or turn it off on the device.")
            continue
        if (key[0] == "state" and was == "off" or key[0] == "installed") and row.app in speech.packages:
            stay.add(key)
            tell(f"{app_name(row.app)}: stays, because it speaks now.")
            continue
        if key[0] == "volume" and key[1] in ("3", "10") and was == 0:
            stay.add(key)
            tell(f"{name}: stays, because speech could not be heard at 0.")
            continue
        for command in back_commands(key, was, now):
            r = sh(command)
            if looks_failed(r.code, r.out):
                reasons[key] = r.why
        restart = restart or row.app in speech.packages
        tell(f"{name}: " + ("not changed. " + reasons[key] if key in reasons else "as before."))

    if restart and speech.services:                                         # 3. it lost rights, so it was ended; start it fresh
        rescue.restart_services(sh, speech.services)
    speaks = _runs(sh, speech) and bool(speech.readers)
    left = pending(sh, items)                                               # 4. the device decides what was taken back
    lines = rows({k: found[k] for k in todo}, items)
    failed = [g for g in lines if any(k in left and k not in stay for k in g.keys)]
    kept = [g for g in lines if g not in failed and any(k in left for k in g.keys)]
    good = len(lines) - len(failed) - len(kept)
    for key in list(items):
        gone = key in stay and is_speech(key)                               # what spoke before is not on the device any more
        if (key not in left or gone) and (keys is None or key in keys):
            del items[key]
    book.save()
    words = [f"{good} change{'s' if good != 1 else ''} taken back."]
    if stop and stop.is_set():
        words.append("Stopped before the end.")
    elif failed:
        words.append(f"{len(failed)} could not be taken back. The command output has the reasons.")
    if kept:
        words.append(f"{len(kept)} stay{'s' if len(kept) == 1 else ''}, because speech or the connection needs {'it' if len(kept) == 1 else 'them'}.")
    if speech.readers:
        words.append(f"{' and '.join(reader_name(s) for s in speech.readers)} is on." if speaks else f"{reader_name(speech.readers[0])} did not start again. Press F9 to bring speech back.")
        rescue.make_it_speak(sh)
    return Outcome(not failed and speaks == bool(speech.readers), " ".join(words), speaks)


def reset_app(sh, book: Book, items: dict, package: str, report=None, stop=None) -> Outcome:
    """Take every right away from one app that a PC can take away, whoever gave it. For changes that were not recorded."""
    tell = report or (lambda text: None)
    app = screenreader.Reader(sh, package)
    if not app.refresh():
        return Outcome(False, errors.tell("package not found"))
    known, speech, commands = permissions.by_name(), speech_now(sh), []
    mine = package in speech.packages
    for name in sorted(app.granted):
        if name not in known or "grant" in known[name]["how"]:
            commands.append((permissions.spoken(name).capitalize(), f"pm revoke {sh_quote(package)} {name}", name in known))
    ours = {o for p in POWERS for o in p.ops} | {p["op"] for p in known.values() if "appop" in p["how"]}
    for op, mode in sorted(app.ops.items()):
        if op in ours and mode != "default" and not (mine and op in KEEP_OPS):
            uid = "--uid " if op in UID_OPS else ""
            commands.append((_title(("op", "", package, op, "")), f"appops set {uid}{sh_quote(package)} {op} default", True))
    for power in POWERS:
        if power.kind in ("battery", "data", "listener", "dnd") and not app.possible(power) and app.state(power):
            commands += [(power.title, c, True) for c in app.commands(power, False)]
    good = bad = 0
    for title, command, counts in commands:
        if stop and stop.is_set():
            break
        r = sh(command)
        ok = not looks_failed(r.code, r.out)
        good, bad = good + ok, bad + (not ok and counts)
        if ok or counts:
            tell(f"{title}: " + ("taken away." if ok else "not changed. " + r.why))
    for key in [k for k in items if k[0] in ACCESS and package in (k[1].split("/")[0], k[2] if len(k) > 2 else "", items[k]["name"])]:
        del items[key]
    book.save()
    speaks = True
    if mine and speech.services:
        rescue.restart_services(sh, speech.services)
        speaks = _runs(sh, speech)
        rescue.make_it_speak(sh)
    words = f"{good} right{'s' if good != 1 else ''} taken away from {app_name(package)}." + (f" {bad} could not be taken away; some are fixed by the phone's maker." if bad else "")
    if not speaks:
        words += " The screen reader did not start again. Press F9 to bring speech back."
    return Outcome(speaks and (good > 0 or not bad), words, speaks and bool(speech.readers))
