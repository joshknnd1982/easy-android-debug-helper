"""Set up a newly installed screen reader or speech engine in one go, over USB or Wi-Fi.

By hand this means: allow restricted settings, find the app under Accessibility, turn it on, confirm the warning, answer
each permission question, and choose the engine in the speech settings. adb can do all of it. The new screen reader must
really run at the end: Android can accept the setting and still refuse to start the service. In that case the screen
reader from before is turned on again, so that the device is never left silent.
"""
import re
import time
from dataclasses import dataclass, field

from . import rescue, screenreader
from .adb import looks_failed, sh_quote
from .screenreader import POWERS, Reader, reader_name

STAY_AWAKE = ("battery", "background", "exempt", "keep")
ENGINE_POWERS = (*STAY_AWAKE, "data", "bgstart", "audiofocus", "audiocontrol", "op:AUDIO_ACCESSIBILITY_VOLUME")      # with full access; an engine has no use for the screen
HIDDEN_POLICY = "hidden_api_policy"      # 1: Android only notes in its log that an app uses a hidden function
KEEP = "keep"                    # leave the volume key shortcut as it is
WAIT = 1.0                      # seconds between two looks; the tests make it shorter


@dataclass
class Outcome:
    ok: bool = False
    summary: str = ""
    undo: dict = field(default_factory=dict)
    changed_speech: bool = False         # something changed that a person must listen to


def engine_name(package: str) -> str:
    return rescue.ENGINE_NAMES.get(package, package)


def look(sh) -> dict:
    """What the device has: {'readers': accessibility packages, 'known': those that are screen readers by their name,
    'engines': speech engines, 'on': running ones, 'reader': the running screen reader, 'engine': default}"""
    services = screenreader.accessibility_services(sh)
    packages = sorted({s.split("/")[0] for s in services},
                      key=lambda p: (not any(screenreader.is_reader(s) for s in services if s.startswith(p + "/")), reader_name(p).lower()))
    on = screenreader.enabled_services(sh)
    reader = next((s for s in on if screenreader.is_reader(s)), next((s for s in on if not screenreader.is_helper(s)), ""))
    return {"readers": packages, "reader": reader.split("/")[0], "known": {s.split("/")[0] for s in services if screenreader.is_reader(s)}, "engines": [e.package for e in rescue.engines(sh) if e.state == "ready"],
            "on": [s.split("/")[0] for s in on], "engine": rescue.current_engine(sh)}


def is_running(sh, component: str) -> bool:
    """True when the service has a living process, not only an entry in the settings."""
    return bool(re.search(r"\bapp=ProcessRecord", sh(f"dumpsys activity services {sh_quote(component)}").out))


def talkers(sh) -> list:
    """The running accessibility services as Android describes them: (description, True when it can be a screen reader)."""
    found = re.findall(r"Service\[label=(.*?), feedbackType\[(.*?)\], capabilities=(\d+)", sh("dumpsys accessibility").out)
    return [((label, feedback, able), "SPOKEN" in feedback or bool(int(able) & 2)) for label, feedback, able in found]      # 2 = explore by touch


def why_not(sh, component: str) -> str:
    """The reason why an accessibility service that was turned on does not run."""
    text = sh("dumpsys accessibility").out
    package, name = component.split("/")
    short = component if not name.startswith(package) else f"{package}/{name[len(package):]}"
    crashed = re.search(r"Crashed services:\{(.*?)\}\s*$", text, re.M | re.S)
    if crashed and (short in crashed.group(1) or component in crashed.group(1)):
        return "It crashed while starting. What you can do: get a newer version of the app, or one for your Android version."
    if sh("settings get secure advanced_protection_mode").out.strip() == "1":
        return ("Advanced Protection is on. Since Android 17 it blocks accessibility apps that their maker did not mark as an accessibility tool, and a PC cannot change that. "
                "What you can do: turn Advanced Protection off in the device's security settings, or ask the maker of the app to mark it.")
    if sh("dpm list-owners").out.strip() not in ("", "no owners") and "admin" in sh("dpm list-owners").out.lower():
        return "This device is managed by an organization, which may allow only certain accessibility apps. What you can do: ask the person who manages the device to allow this app."
    return "Android accepted the setting but did not start it. What you can do: restart the device, open the app once, and try again."


def open_app(sh, package: str) -> bool:
    for kind in ("LAUNCHER", "LEANBACK_LAUNCHER"):
        r = sh(f"monkey -p {sh_quote(package)} -c android.intent.category.{kind} 1")
        if "Events injected: 1" in r.out:
            return True
    return False


def back(sh, before: list, undo: dict) -> None:
    """The screen reader from before, and the volume keys that start it."""
    for command in screenreader.service_commands(before):
        sh(command)
    rescue.put_shortcut_back(sh, undo)


def access(app) -> tuple:
    """What an app may do now, to give it back after its data was deleted or the app was replaced."""
    return set(app.granted), dict(app.ops), {p.key for p in POWERS if p.kind in ("battery", "listener", "dnd", "data") and app.state(p)}


def give_back(sh, app, kept: tuple) -> None:
    granted, ops, others = kept
    app.refresh()
    for permission in sorted(granted - app.granted):
        sh(f"pm grant {sh_quote(app.package)} {permission}")
    for op, mode in ops.items():
        if mode != "default" and app.ops.get(op) != mode:
            sh(f"appops set {sh_quote(app.package)} {op} {mode}")
    for power in POWERS:
        if power.key in others and not app.state(power):
            app.change(power, True)


def _clean(sh, app, services=()) -> str:
    """Delete an app's data and give it the same access again. Returns "" or the reason why it did not work.
    services are turned on again in the same device command, so a pulled cable cannot leave the device silent."""
    kept, clear = access(app), f"pm clear {sh_quote(app.package)}"
    r = sh(f"trap '' HUP; {clear}; {rescue.restart_command(services)}" if services else clear)
    if looks_failed(r.code, r.out) or "Success" not in r.out:
        return r.why
    give_back(sh, app, kept)
    return ""


def fresh_engine(sh, package: str) -> tuple:
    """Delete a speech engine's own settings and voices. It stays chosen and keeps its access. sh as for fresh_reader."""
    name, app = engine_name(package), Reader(sh, package)
    app.refresh()
    reason = _clean(sh, app)
    if reason:
        return False, f"{name} was not reset. {reason}"
    if rescue.current_engine(sh) != package:
        rescue.put_setting(sh, "tts_default_synth", package)
    return True, f"{name} is as it was when it was new. If it stays silent, it may have to download its voice again, so the device needs the internet."


def fresh_reader(sh, package: str, report=None) -> tuple:
    """Delete a screen reader's own settings, because its own speed, pitch, volume and voice cannot be read or changed from a PC.
    Android also takes its permissions away then, so they are given again. Returns (worked, sentence).
    sh must be the way without a record of changes: afterwards the access is as it was, so there is nothing to take back."""
    tell = report or (lambda text: None)
    name, app = reader_name(package), Reader(sh, package)
    services = screenreader.enabled_services(sh)
    if not app.refresh() or not services:
        return False, f"{name} is not on. What you can do: press F9 to turn a screen reader on, then try again."
    reason = _clean(sh, app, services)
    rescue.restart_services(sh, services)
    if reason:
        return False, f"The settings of {name} were not reset. {reason}"
    tell(f"The settings of {name} are as they were when it was new.")
    component = next(s for s in services if s.startswith(package + "/")) if any(s.startswith(package + "/") for s in services) else services[0]
    for attempt in range(6):
        if is_running(sh, component):
            rescue.make_it_speak(sh)
            return True, f"{name} is on again with its first settings. It has the access it had before."
        if attempt == 2:
            rescue.restart_services(sh, services)
        time.sleep(WAIT)
    return False, f"The settings were reset, but {name} did not start again. {why_not(sh, component)} You can also press F9."


def _volume_keys(sh, package: str) -> str:
    """Let the volume keys start another accessibility app, for example Shortcut Menu. Returns a sentence."""
    app, power = Reader(sh, package), next(p for p in POWERS if p.kind == "shortcut")
    if not app.refresh() or not app.services:
        return f"The volume keys were not changed, because {reader_name(package)} is not on the device or has no accessibility service. What you can do: install it on the Sideload apps page first."
    if package == screenreader.SHORTCUT_MENU:
        app.change(next(p for p in POWERS if p.key == "WRITE_SECURE_SETTINGS"), True)       # it turns the other services on and off itself
    ok, words = app.change(power, True)
    return f"Holding both volume keys starts {reader_name(package)}." if ok else words


def set_up(sh, reader: str = "", engine: str = "", start_app: bool = True, report=None, stop=None, full: bool = False, hidden: bool = False, shortcut: str = "") -> Outcome:
    """reader and engine are package names; an empty name leaves that part as it is.
    full: also give a speech engine everything it asks for, and let a screen reader that is on already start again with its
    new access. hidden: let all apps use Android's hidden functions. Nothing here needs root or Shizuku.
    shortcut: what holding both volume keys starts. Empty: the new screen reader. KEEP: as it is. Otherwise the package of another app."""
    from . import origin
    result = Outcome()
    tell = report or (lambda text: None)
    result.undo = rescue.read_settings(sh, rescue.SETTINGS + rescue.SHORTCUT)
    result.undo["volumes"] = {}
    ran_before = {who for who, _talks in talkers(sh)}
    before = screenreader.split_services(result.undo.get("enabled_accessibility_services") or "")
    words = []
    if hidden:
        r = sh(f"settings put global {HIDDEN_POLICY} 1")
        tell("Android's hidden functions are " + ("allowed for all apps." if not looks_failed(r.code, r.out) else "not allowed. " + r.why))
    origin.mark_speech(sh, screenreader.BOUNCEBACK, tell)            # does nothing when it is not on the device

    if engine:
        name = engine_name(engine)
        app = Reader(sh, engine)
        if not app.refresh():
            result.summary = f"{name} is not installed on the device. What you can do: install it on the Sideload apps page first."
            return result
        origin.mark_speech(sh, engine, tell)
        if full and engine != reader:
            tell(name)
            given = app.turn_on_everything(tell, stop, False, ENGINE_POWERS)
            words.append(f"{name} has {sum(ok for ok, _t in given)} kinds of access.")
        for power in POWERS if not full else ():        # a speech engine gets what it asks for and may not be put to sleep, nothing more
            if power.key in STAY_AWAKE or (power.perms and not app.possible(power)):
                app.change(power, True)
        if not full or rescue.current_engine(sh) != engine:
            r = rescue.put_setting(sh, "tts_default_synth", engine)
            refused = looks_failed(r.code, r.out)
            if refused or rescue.current_engine(sh) != engine:
                why = r.why if refused else rescue.NOT_KEPT
                result.summary = f"Android refused to make {name} the speech engine. {why}"
                return result
            rescue.put_setting(sh, "tts_default_locale", None)
            result.changed_speech = True
            words.append(f"{name} is the speech engine.")
            tell(words[-1])

    if stop and stop.is_set():
        result.summary = " ".join([*words, "Stopped."])
        return result

    if reader:
        app = Reader(sh, reader)
        if not app.refresh() or not app.services:
            result.summary = " ".join(words + [f"{reader_name(reader)} is not on the device, or it has no accessibility service. What you can do: install it on the Sideload apps page first."])
            return result
        running = any(s in app.services and not screenreader.is_helper(s) for s in app.enabled)
        result.changed_speech = result.changed_speech or not running
        tell(reader_name(reader))
        if not origin.mark_speech(sh, reader, tell):
            app.refresh()
        results = app.turn_on_everything(tell, stop, True, skip=("shortcut",) if shortcut else ())
        component = next((s for s in screenreader.enabled_services(sh) if s in app.services and not screenreader.is_helper(s)), app.services[0])
        if stop and stop.is_set():
            back(sh, before, result.undo)
            result.summary = "Stopped. The accessibility services are as they were before."
            return result
        if full and running:                    # many apps look at their access only when they start
            rescue.restart_services(sh, screenreader.enabled_services(sh))
        for attempt in range(6):
            if is_running(sh, component):
                break
            if attempt == 2:                    # some devices need a second push after a fresh installation
                rescue.restart_services(sh, screenreader.enabled_services(sh), before)
            time.sleep(WAIT)
        else:
            reason = why_not(sh, component)
            back(sh, before, result.undo)
            old = " and ".join(reader_name(s) for s in before if screenreader.is_reader(s))
            result.summary = " ".join([f"{reader_name(reader)} did not start. {reason}", f"{old} is on again." if old else "", *words]).replace("  ", " ").strip()
            return result
        new = [talks for who, talks in talkers(sh) if who not in ran_before]
        if new and not any(new):
            back(sh, before, result.undo)
            result.summary = " ".join([f"{reader_name(reader)} runs, but it is not a screen reader: it does not speak and does not use explore by touch. The accessibility services are as they were before.", *words])
            return result
        refused = sum(not ok for ok, _t in results)
        words.append(f"{reader_name(reader)} is running and has {len(results) - refused} kinds of access." + (f" {refused} were refused; the command output has the reasons." if refused else ""))
        tell(words[-1])
        if start_app and open_app(sh, reader):
            words.append("Its app is open on the device, for its own first questions.")
    elif engine and before:
        rescue.restart_services(sh, before)     # the running screen reader takes the new voice
        words.append("The screen reader was restarted, so that it uses the new voice.")
    if shortcut and shortcut != KEEP:
        words.append(_volume_keys(sh, shortcut))
        tell(words[-1])
    sh("input keyevent KEYCODE_WAKEUP")
    sh("cmd notification post -t 'Speech test' eadh_speech 'If you can hear this, your new speech is working.'")
    result.ok, result.summary = True, " ".join(words)
    return result
