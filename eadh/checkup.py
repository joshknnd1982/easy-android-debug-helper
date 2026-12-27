"""The check-up: is this device ready for a blind person, and will it stay so?

Every check asks the device with normal adb commands and gives one finding: a problem, a tip, or fine. Most findings
carry the commands that put it right. Those run through the job like all others, so they can be taken back.
Second part: accessibility and speech settings in a file, to bring them to another device.
"""
import json
import re
import time
from dataclasses import dataclass, field

from . import errors, newreader, origin, rescue, screenreader
from .adb import looks_failed, sh_quote
from .screenreader import full_component, is_reader, reader_name, split_services

PROBLEM, TIP, FINE = "problem", "tip", "fine"
WORDS = {PROBLEM: "Problem", TIP: "Tip", FINE: "Fine"}
SCALES = ("window_animation_scale", "transition_animation_scale", "animator_duration_scale")


@dataclass
class Finding:
    level: str
    title: str
    text: str
    fix: list = field(default_factory=list)         # device commands
    fix_words: str = ""                             # what the fix does
    speech: bool = False                            # ask afterwards whether the device still speaks

    @property
    def line(self) -> str:
        return f"{WORDS[self.level]}: {self.title}"

    @property
    def about(self) -> str:
        end = f"Fix: {self.fix_words}" if self.fix else "" if self.level == FINE else "This program cannot change it for you."
        return "\n".join(x for x in (self.title, self.text, end) if x)


class Device:
    """Answers of the device. Every question is asked once."""

    def __init__(self, sh):
        self.sh, self.answers = sh, {}

    def ask(self, command: str) -> str:
        if command not in self.answers:
            r = self.sh(command)
            self.answers[command] = "" if r.code else r.out
        return self.answers[command]

    def get(self, space: str, name: str):
        value = self.ask(f"settings get {space} {name}").strip()
        return None if value in ("", "null") or looks_failed(0, value) else value

    def number(self, space: str, name: str):
        try:
            return float(self.get(space, name) or "")
        except ValueError:
            return None


def _put(space: str, name: str, value) -> str:
    return f"settings put {space} {name} {sh_quote(value)}"


# ----- the checks --------------------------------------------------------------------------------------------------

def _engine(d):
    engines, now = rescue.engines(d.sh), rescue.current_engine(d.sh)
    ready = [e.package for e in engines if e.state == "ready"]
    if not engines:
        yield Finding(PROBLEM, "There is no speech engine on the device", "Nothing on it can speak. Install one on the Sideload apps page, for example eSpeak NG or RHVoice.")
    elif (now and now not in ready) or not ready:
        best = rescue.choose(engines, now)
        state = next(e.state for e in engines if e.package == best)
        fix = [f"cmd package install-existing {best}"] if state == "removed" else [f"pm enable {best}"] if state == "disabled" else []
        yield Finding(PROBLEM, "The speech engine that is set does not work", f"The device is set to {newreader.engine_name(now) if now else 'its built-in engine'}, which is not installed or is turned off.",
                      [*fix, _put("secure", "tts_default_synth", best)], f"Use {newreader.engine_name(best)}.", True)
    else:
        yield Finding(FINE, f"Speech engine: {newreader.engine_name(now) if now else 'the built-in one'}", "It is on the device and turned on." + (f" There are {len(ready)} engines, so another one can help if this one fails." if len(ready) > 1 else
                      " It is the only one. A second one helps when this one fails one day."))
    for key, low, high, word in (("tts_default_rate", 10, 600, "speed"), ("tts_default_pitch", 25, 400, "pitch")):
        value = d.get("secure", key)
        if value is not None and not (re.fullmatch(r"-?\d+", value) and low <= int(value) <= high):
            yield Finding(PROBLEM, f"The speech {word} has an impossible value", f"It is {value[:20]}. Normal is 100. A value like this can make an engine silent.", [_put("secure", key, 100)], f"Set the speech {word} to normal.", True)


def _reader(d):
    on = screenreader.enabled_services(d.sh)
    readers = [s for s in on if is_reader(s)]
    available = screenreader.accessibility_services(d.sh)
    if not readers:
        others = [label for (label, _feedback, _able), talks in newreader.talkers(d.sh) if talks]
        start = rescue.reader_to_start(d.sh)
        if others:              # never start a second one beside it
            yield Finding(TIP, "No screen reader that this program knows is on", f"These running services can be a screen reader: {', '.join(others)}. If one of them is yours, all is well.")
        elif start and start not in on:
            yield Finding(PROBLEM, "No screen reader is on", f"{reader_name(start)} is on the device and can be turned on.", screenreader.service_commands([*on, start]), f"Turn on {reader_name(start)}.", True)
        else:
            yield Finding(PROBLEM, "No screen reader was found on the device", "Install one on the Sideload apps page, then press F8 to set it up.")
        return
    for service in readers:
        name = reader_name(service)
        if service not in available:
            yield Finding(PROBLEM, f"{name} is turned on but not on the device", "Android still has its name in the list, but the app is gone or turned off. Press F9 to get a working screen reader.")
        elif newreader.is_running(d.sh, service):
            yield Finding(FINE, f"Screen reader: {name} is on and running", "Android has started it.")
        else:
            yield Finding(PROBLEM, f"{name} is turned on but does not run", newreader.why_not(d.sh, service), [rescue.restart_command(on, [s for s in on if s != service])],
                          f"Turn {name} off and on again.", True)
    if len({s.split("/")[0] for s in readers}) > 1:
        yield Finding(PROBLEM, "Two screen readers are on at the same time", " and ".join(dict.fromkeys(reader_name(s) for s in readers)) + " both speak and both take your gestures. Turn one off on the Screen reader access page.")
    if d.get("secure", "accessibility_enabled") == "0":
        yield Finding(PROBLEM, "Android's main switch for accessibility is off", "Apps then think that no screen reader is used.", [_put("secure", "accessibility_enabled", 1)], "Turn the switch on.", True)
    yield from _shortcut(d, next((s for s in readers if s in available), ""))
    yield from _limits(d, readers)


def _shortcut(d, reader):
    if not reader:
        return
    target = split_services(d.get("secure", "accessibility_shortcut_target_service") or "")
    lock = d.get("secure", "accessibility_shortcut_on_lock_screen")
    if any(is_reader(full_component(t)) for t in target):
        if lock == "0":
            yield Finding(TIP, "The volume key shortcut does not work on the lock screen", "If the screen reader stops while the device is locked, you cannot start it again without help.",
                          [_put("secure", "accessibility_shortcut_on_lock_screen", 1)], "Allow the shortcut on the lock screen.")
        else:
            yield Finding(FINE, "Holding both volume keys starts the screen reader", "So you can turn it on again yourself if it stops.")
    else:
        what = f"It starts {', '.join(reader_name(t) for t in target)} now." if target else "It is not set. Many devices then start TalkBack, others do nothing."
        yield Finding(TIP, "Holding both volume keys is not set to start your screen reader", what + " With the shortcut you can turn speech on again yourself if it stops.",
                      [_put("secure", "accessibility_shortcut_target_service", ":".join([*target, reader])), _put("secure", "accessibility_shortcut_on_lock_screen", 1), _put("secure", "accessibility_shortcut_dialog_shown", 1)], f"Holding both volume keys turns {reader_name(reader)} on and off, also on the lock screen.")


def _limits(d, readers):
    """Only for apps that the person installed: Android itself takes care of the built-in ones."""
    mine = set(re.findall(r"^package:([\w.]+)", d.ask("pm list packages -3"), re.M))
    spared = d.ask("dumpsys deviceidle whitelist")
    engine, sources = rescue.current_engine(d.sh), origin.parse(d.ask("pm list packages -i"))
    for package in dict.fromkeys([*(s.split("/")[0] for s in readers), engine]):
        if package not in mine:
            continue
        name = newreader.engine_name(package) if package == engine else reader_name(package)
        if sources.get(package) in origin.STORES:
            yield Finding(FINE, f"{name} appears installed from {origin.source_name(sources[package])}", "Banking apps and others that ask for this do not object to it.")
        elif package in sources and origin.PLAY in sources:
            yield Finding(TIP, f"{name} does not name a store", "Some banking apps and others refuse to run beside a screen reader or speech engine that did not come from a store.",
                          [origin.command(package, origin.PLAY, screenreader.enabled_services(d.sh))], f"Make {name} appear installed from Google Play. Its settings stay. Speech stops for a moment, for a big app up to a minute.", True)
        if re.search(rf"(?:^|,){re.escape(package)}(?:,|\s|$)", spared, re.M):
            yield Finding(FINE, f"The battery saver leaves {name} alone", "Android does not pause it to save power.")
        else:
            yield Finding(TIP, f"The battery saver may stop {name}", "Android can pause this app to save power. That is a common reason for speech that stops for no clear reason.", [f"dumpsys deviceidle whitelist +{package}"],
                          f"Take {name} out of the battery saver.")


def _sound(d):
    for stream, word in rescue.STREAMS:
        found = rescue._volume(d.sh, stream)
        if not found:
            continue
        tool, level, highest = found
        want = max(1, (highest * 6 + 5) // 10)
        fix = [f"{tool} --stream {stream} --set {want}"], f"Set it to {want} of {highest}."
        text = "Most screen readers speak with this volume." if stream == 10 else "Many screen readers and all games and videos use this volume."
        if level == 0:
            yield Finding(PROBLEM, f"The {word} volume is off", text, *fix)
        elif level * 5 < highest:
            yield Finding(TIP, f"The {word} volume is low, {level} of {highest}", text, *fix)
        else:
            yield Finding(FINE, f"The {word} volume is {level} of {highest}", text)
    balance = d.number("system", "master_balance")
    if balance and abs(balance) > 0.05:
        side = "left" if balance < 0 else "right"
        yield Finding(PROBLEM if abs(balance) > 0.8 else TIP, f"The sound is moved to the {side} side", "Speech in the other ear is quiet or missing.", [_put("system", "master_balance", "0.0")], "Put the sound back in the middle.")
    zen = d.get("global", "zen_mode")
    if zen in ("2", "3"):
        yield Finding(PROBLEM if zen == "2" else TIP, "Do Not Disturb is on: " + ("total silence" if zen == "2" else "alarms only"),
                      "Calls and messages make no sound" + (", and media and speech can be silent too." if zen == "2" else "."), ["cmd notification set_dnd off"], "Turn Do Not Disturb off. Take back all changes does not turn it on again.")
    if d.get("global", "mode_ringer") == "0" and "telephony" in d.ask("pm list features"):
        yield Finding(TIP, "The ringer is silent", "Calls and messages do not ring or vibrate.", ["cmd audio set-ringer-mode NORMAL"], "Turn the ringer on. This needs a newer Android version. Take back all changes does not make it silent again.")


def _comfort(d):
    timeout = d.number("system", "screen_off_timeout")
    if timeout is not None and 0 < timeout < 60000:
        yield Finding(TIP, f"The screen locks after {int(timeout / 1000)} seconds", "That is short when you listen to a long text or look for something.", [_put("system", "screen_off_timeout", 120000)], "Wait 2 minutes.")
    wait = d.number("secure", "accessibility_interactive_ui_timeout_ms")
    if not wait:
        yield Finding(TIP, "Messages with buttons can disappear before you reach them", "Android has a setting that keeps them longer: Time to take action. Apps that follow it wait for you.",
                      [_put("secure", "accessibility_interactive_ui_timeout_ms", 30000), _put("secure", "accessibility_non_interactive_ui_timeout_ms", 10000)], "Keep messages with buttons for 30 seconds, and other short messages for 10.")
    else:
        yield Finding(FINE, f"Messages with buttons stay for {int(wait / 1000)} seconds", "The setting Time to take action is on.")
    if any(d.get("global", s) not in ("0", "0.0") for s in SCALES):
        yield Finding(TIP, "Animations are on", "Windows slide and fade. Without that, a screen reader gets to the new window sooner.", [_put("global", s, 0) for s in SCALES], "Turn animations off.")
    if "android.hardware.telephony" in d.ask("pm list features") and d.get("secure", "incall_power_button_behavior") != "2":
        yield Finding(TIP, "The power button does not end calls", "You have to find the button End call on the screen. If you use the power button for it, you can end a call without looking for it, but also by mistake.",
                      [_put("secure", "incall_power_button_behavior", 2)], "Let the power button end calls.")


def _safety(d):
    if d.get("global", "adb_allowed_connection_time") == "0":
        yield Finding(FINE, "The device keeps trusting this PC", "A speech rescue with F9 works at any time.")
    else:
        yield Finding(TIP, "The device forgets this PC after 7 days without a connection", "A speech rescue needs that trust, because a silent device cannot read you the question Allow USB debugging. With no limit, "
                      "anyone who can use this PC together with your device can use adb.", [_put("global", "adb_allowed_connection_time", 0)], "Trust this PC without a time limit. The Speech rescue page has Undo Prepare for it.")
    if d.get("secure", "advanced_protection_mode") == "1":
        yield Finding(TIP, "Advanced Protection is on", "Android then installs no apps from files. Since Android 17 it also stops accessibility apps that their maker did not mark as an accessibility tool. "
                      "If your screen reader stops, this can be the reason. You can turn it off only on the device, in its security settings.")
    battery = d.ask("dumpsys battery")
    level, charging = re.search(r"^\s*level: (\d+)", battery, re.M), re.search(r"^\s*(?:AC|USB|Wireless|Dock) powered: true", battery, re.M)
    if level and int(level.group(1)) < 20 and not charging:
        yield Finding(PROBLEM if int(level.group(1)) < 8 else TIP, f"The battery is at {level.group(1)} percent and does not charge", "Connect the charger.")


CHECKS = (("speech engine", _engine), ("screen reader", _reader), ("sound", _sound), ("comfort", _comfort), ("safety", _safety))


def run(sh, stop=None):
    """All findings, the problems first. None: the device does not answer."""
    if "still here" not in sh("echo still here").out:
        return None
    d, found = Device(sh), []
    for _name, check in CHECKS:
        if stop and stop.is_set():
            break
        found += check(d)
    order = [PROBLEM, TIP, FINE]
    return sorted(found, key=lambda f: order.index(f.level))


def repair(sh, findings: list, report=None, stop=None):
    """Returns (all worked, sentence)."""
    good, bad = 0, []
    for f in findings:
        if stop and stop.is_set():
            break
        failed = next((r for r in [sh(c) for c in f.fix] if looks_failed(r.code, r.out)), None)
        if failed:
            bad.append(f.title)
        else:
            good += 1
        if report:
            report(f"{f.title}: " + (f"not changed. {failed.why}" if failed else f"done. {f.fix_words}"))
    if len(findings) == 1:
        return not bad, "This device refused the change." if bad else f"Done. {findings[0].fix_words}"
    return not bad, f"{good} fixed." + (f" {len(bad)} refused by the device: {', '.join(bad)}." if bad else "")


def as_text(findings: list, device: str) -> str:
    return f"Check-up of {device}, {time.strftime('%Y-%m-%d %H:%M')}\n\n" + "\n\n".join(f"{f.line}\n{f.about.partition(chr(10))[2]}" for f in findings) + "\n"


# ----- settings in a file ------------------------------------------------------------------------------------------

KIND = "easy-android-debug-helper settings"
SERVICES, ENGINE = "enabled_accessibility_services", "tts_default_synth"
KEYS = {
    "secure": (ENGINE, "tts_default_rate", "tts_default_pitch", SERVICES, "accessibility_shortcut_target_service", "accessibility_shortcut_on_lock_screen", "accessibility_button_targets",
               "accessibility_interactive_ui_timeout_ms", "accessibility_non_interactive_ui_timeout_ms", "font_weight_adjustment", "high_text_contrast_enabled", "accessibility_display_inversion_enabled",
               "accessibility_display_daltonizer_enabled", "accessibility_display_daltonizer", "accessibility_display_magnification_enabled", "accessibility_large_pointer_icon", "accessibility_captioning_enabled",
               "accessibility_captioning_font_scale", "long_press_timeout", "incall_power_button_behavior", "accessibility_sticky_keys", "accessibility_slow_keys", "accessibility_bounce_keys", "reduce_bright_colors_activated"),
    "system": ("font_scale", "master_mono", "master_balance", "screen_off_timeout", "sound_effects_enabled", "haptic_feedback_enabled", "vibrate_when_ringing", "dtmf_tone"),
    "global": SCALES,
}
COMPONENTS = (SERVICES, "accessibility_shortcut_target_service", "accessibility_button_targets")


def collect(sh, device: str) -> str:
    """The file's text, or an empty string when the device does not answer."""
    if "still here" not in sh("echo still here").out:
        return ""
    d = Device(sh)
    values = {space: {k: v for k in names if (v := d.get(space, k)) is not None} for space, names in KEYS.items()}
    return json.dumps({"kind": KIND, "device": device, "date": time.strftime("%Y-%m-%d"), "settings": values}, indent=1)


def read_file(text: str) -> dict:
    """{(space, name): value} for the settings this program knows. Anything else in the file is ignored. Raises ValueError."""
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("kind") != KIND or not isinstance(data.get("settings"), dict):
        raise ValueError("not a settings file of this program")
    out = {}
    for space, names in KEYS.items():
        table = data["settings"].get(space)
        for name in names:
            value = table.get(name) if isinstance(table, dict) else None
            if isinstance(value, str) and re.fullmatch(r"[\w.$/:-]{1,2000}", value, re.A):
                out[(space, name)] = value
    return out


def restore(sh, values: dict, report=None, stop=None):
    """Put settings from a file on this device. Speech comes last, and only with apps that are here. Returns (worked, sentence, speech was changed)."""
    tell = report or (lambda _t: None)
    if "still here" not in sh("echo still here").out:
        return False, errors.NO_ANSWER, False
    values, refused, missing, done = dict(values), 0, [], 0
    here = set(screenreader.accessibility_services(sh))
    on = screenreader.enabled_services(sh)
    for name in COMPONENTS:
        wanted = split_services(values.pop(("secure", name), ""))
        fits = [s for s in map(full_component, wanted) if s in here]
        missing += [reader_name(s) for s in map(full_component, wanted) if s not in here]
        if name == SERVICES and fits:
            if not any(is_reader(s) for s in fits):                         # the present screen reader stays on
                fits = [s for s in on if is_reader(s)] + fits
            values[("secure", name)] = ":".join(dict.fromkeys(fits))
        elif fits:
            values[("secure", name)] = ":".join(fits)
    engine = values.get(("secure", ENGINE))
    if engine and engine not in [e.package for e in rescue.engines(sh) if e.state == "ready"]:
        missing.append(newreader.engine_name(engine))
        del values[("secure", ENGINE)]
    speech = [("secure", ENGINE), ("secure", SERVICES)]
    changed = False
    for key in [k for k in values if k not in speech] + [k for k in speech if k in values]:
        if stop and stop.is_set():
            return False, "Stopped.", changed
        now = sh(f"settings get {key[0]} {key[1]}").out.strip()
        same = {full_component(s) for s in split_services(now)} == set(split_services(values[key])) if key[1] == SERVICES else now == values[key]
        if same:
            continue
        r = sh(_put(*key, values[key]))
        if key[1] == SERVICES:
            sh(_put("secure", "accessibility_enabled", 1))
        if looks_failed(r.code, r.out):
            refused += 1
            tell(f"{key[1]}: refused. {r.why}")
        else:
            done += 1
            changed = changed or key in speech
            tell(f"{key[1]}: set to {values[key]}")
    words = f"{done} setting{'s' if done != 1 else ''} changed." if done else "Every setting was already so."
    if refused:
        words += f" {refused} were refused by the device."
    if missing:
        words += f" Not on this device: {', '.join(dict.fromkeys(missing))}. Install them, then do this again."
    return not refused, words, changed
