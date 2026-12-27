"""Speech rescue (rule r6): get text-to-speech and the screen reader back when a phone has gone silent.

Android keeps the chosen engine in the secure setting tts_default_synth. When that setting is empty or names an
engine that is not installed, Android uses the best built-in engine (TtsEngines.getDefaultEngine). This module sets a
working engine, makes sure it is switched on, raises a volume that is too low and restarts the screen reader.
Every value is read first, so all of it can be put back.
"""
import re
from dataclasses import dataclass, field

from . import errors, screenreader
from .adb import looks_failed, sh_quote

GOOGLE = "com.google.android.tts"
ENGINE_NAMES = {
    GOOGLE: "Google speech services",
    "com.samsung.SMT": "Samsung text-to-speech",
    "com.svox.pico": "Pico TTS",
    "com.reecedunn.espeak": "eSpeak NG",
    "com.github.olga_yakovleva.rhvoice.android": "RHVoice",
    "es.codefactory.vocalizertts": "Vocalizer TTS",
    "es.codefactory.eloquencetts": "Eloquence TTS",
    "com.acapelagroup.android.tts": "Acapela TTS",
}
SETTINGS = ("tts_default_synth", "tts_default_rate", "tts_default_pitch", "tts_default_locale",
            "enabled_accessibility_services", "accessibility_enabled")
SHORTCUT = ("accessibility_shortcut_target_service", "accessibility_shortcut_on_lock_screen", "accessibility_shortcut_dialog_shown")      # holding both volume keys
STREAMS = ((10, "accessibility"), (3, "media"))
NOT_KEPT = ("The device did not keep the new speech engine. What you can do: open the engine's own app once on the device, let it finish its setup or download a voice, "
            "then try again. Or choose another engine on the Speech rescue page.")


@dataclass
class Engine:
    package: str
    system: bool = False
    state: str = "ready"            # ready, disabled, removed

    @property
    def name(self) -> str:
        return ENGINE_NAMES.get(self.package, self.package)

    def describe(self) -> str:
        words = [self.name]
        if self.name != self.package:
            words.append(self.package)
        words.append("built in" if self.system else "installed by you")
        if self.state != "ready":
            words.append({"disabled": "turned off", "removed": "removed, can be put back"}[self.state])
        return ", ".join(words)


@dataclass
class Outcome:
    ok: bool = False
    engine: str = ""
    steps: list = field(default_factory=list)
    undo: dict = field(default_factory=dict)

    @property
    def summary(self) -> str:
        return self.steps[-1][1] if self.steps else ""


def _packages(sh, flag: str) -> set:
    return set(re.findall(r"^package:([\w.]+)", sh(f"pm list packages {flag}").out, re.M))


def current_engine(sh) -> str:
    value = sh("settings get secure tts_default_synth").out.strip()
    return "" if value in ("", "null") or looks_failed(0, value) else value


def engines(sh) -> list:
    """Every speech engine: the working ones first, then known built-in ones that are switched off or removed."""
    out = sh("cmd package query-services --brief -a android.intent.action.TTS_SERVICE").out
    ready = list(dict.fromkeys(c.split("/")[0] for c in screenreader.parse_components(out)))
    system, disabled = _packages(sh, "-s"), _packages(sh, "-d")
    installed = _packages(sh, "")
    if not ready:                       # old Android versions without query-services
        ready = [p for p in ENGINE_NAMES if p in installed and p not in disabled]
    found = [Engine(p, p in system, "ready") for p in ready if p not in disabled]
    names = {e.package for e in found}
    with_removed = _packages(sh, "-u")
    for package in ENGINE_NAMES:
        if package in names:
            continue
        if package in disabled:
            found.append(Engine(package, package in system, "disabled"))
        elif package in with_removed and package not in installed:
            found.append(Engine(package, True, "removed"))
    return found


def choose(found: list, broken: str = "") -> str:
    """The engine to switch to: Google's, then another built-in one, then a switched-off built-in one, then any other."""
    def pick(test):
        return next((e.package for e in found if test(e)), "")
    ready_google = pick(lambda e: e.package == GOOGLE and e.state == "ready")
    return (ready_google
            or pick(lambda e: e.system and e.state == "ready" and e.package != broken)
            or pick(lambda e: e.package == GOOGLE)
            or pick(lambda e: e.system and e.package != broken)
            or pick(lambda e: e.system)
            or pick(lambda e: e.state == "ready" and e.package != broken)
            or pick(lambda e: e.state == "ready"))


def next_engine(found: list, now: str) -> str:
    """The engine after the present one, for trying them one by one."""
    names = [e.package for e in found]
    if not names:
        return ""
    return names[(names.index(now) + 1) % len(names)] if now in names else names[0]


def _volume(sh, stream: int):
    """(command, level, highest) or None."""
    for tool in ("cmd media_session volume", "media volume"):
        r = sh(f"{tool} --stream {stream} --get")
        m = re.search(r"volume is (\d+) in range \[(\d+)\.\.(\d+)\]", r.out)
        if m:
            return tool, int(m.group(1)), int(m.group(3))
    return None


def read_settings(sh, keys=SETTINGS) -> dict:
    values = {}
    for key in keys:
        value = sh(f"settings get secure {key}").out.strip()
        values[key] = None if value == "null" else value
    return values


def put_setting(sh, key: str, value):
    if value is None:
        return sh(f"settings delete secure {key}")
    return sh(f"settings put secure {key} {sh_quote(value)}")


def restart_command(services: list, off: list = None) -> str:
    """Switch accessibility services off and on in one device command, so a pulled cable cannot leave them off."""
    empty = ":".join(off or [])
    on = ":".join(services)
    return ("trap '' HUP; "
            f"settings put secure enabled_accessibility_services {sh_quote(empty)}; sleep 1; "
            f"settings put secure enabled_accessibility_services {sh_quote(on)}; "
            "settings put secure accessibility_enabled 1")


def restart_services(sh, services: list, off: list = None):
    return sh(restart_command(services, off))


def reader_to_start(sh, remembered: list = None) -> str:
    """A screen reader to turn on when none is on: the one remembered from Prepare, else TalkBack, else another known one."""
    available = screenreader.accessibility_services(sh)
    for service in remembered or []:
        if service in available:
            return service
    for package in screenreader.KNOWN_READERS:
        for service in available:
            if service.startswith(package + "/") and "BrailleBack" not in service:
                if "TalkBackService" in service or "talkback" not in package:
                    return service
    return next((s for s in available if "TalkBackService" in s), "")


def rescue(sh, engine: str = "", remembered: dict = None, report=None, start_reader: bool = True) -> Outcome:
    """Do the whole rescue. sh(command) returns a Result. engine forces one engine; otherwise the best one is chosen."""
    result = Outcome()
    remembered = remembered or {}

    def step(ok: bool, text: str):
        result.steps.append((ok, text))
        if report:
            report(text)

    first = sh("settings get secure tts_default_synth")
    if looks_failed(first.code, first.out):
        step(False, first.why)
        return result
    result.undo = read_settings(sh)
    broken = current_engine(sh)
    found = engines(sh)
    step(True, "The speech engine was set to " + (ENGINE_NAMES.get(broken, broken) or "nothing, which means the built-in one") + ".")

    good = remembered.get("engine", "")
    if not engine and good and good != broken and any(e.package == good and e.state == "ready" for e in found) and good == GOOGLE:
        engine = good
    engine = engine or choose(found, broken)
    if not engine:
        sh("settings delete secure tts_default_synth")
        step(False, "No speech engine was found on this device. What you can do: install one from the Sideload apps page, "
                    "for example an eSpeak NG or RHVoice APK file, then run the rescue again.")
        return result
    info = next((e for e in found if e.package == engine), Engine(engine))
    q = sh_quote(engine)

    if info.state == "removed":
        r = sh(f"cmd package install-existing {q}")
        step(not looks_failed(r.code, r.out), f"{info.name} had been removed. It was put back.")
    if info.state == "disabled":
        r = sh(f"pm enable {q}")
        step("enabled" in r.out.lower(), f"{info.name} had been turned off. It was turned on.")

    r = put_setting(sh, "tts_default_synth", engine)
    if looks_failed(r.code, r.out):
        step(False, "Android refused to change the speech engine. " + r.why)
        return result
    if current_engine(sh) != engine:
        step(False, NOT_KEPT)
        return result
    result.engine = engine
    step(True, f"The speech engine is now {info.name}.")

    # A rate or pitch outside Android's own range can make an engine silent. Values the user chose are kept.
    for key, low, high, word in (("tts_default_rate", 10, 600, "rate"), ("tts_default_pitch", 25, 400, "pitch")):
        value = result.undo.get(key)
        if value is not None and not (value.lstrip("-").isdigit() and low <= int(value) <= high):
            put_setting(sh, key, "100")
            step(True, f"The speech {word} had an impossible value and was set to normal.")
    if result.undo.get("tts_default_locale"):
        put_setting(sh, "tts_default_locale", None)          # the engine then follows the phone's language
        step(True, "The speech language now follows the phone's language.")

    # Start both engines fresh: a stuck engine is a common cause of silence.
    for package in dict.fromkeys([broken, engine]):
        if package:
            sh(f"am force-stop {sh_quote(package)}")

    volumes = {}
    for stream, word in STREAMS:
        found_volume = _volume(sh, stream)
        if found_volume:
            tool, level, highest = found_volume
            want = max(1, (highest * 6 + 5) // 10)
            if level < want:
                sh(f"{tool} --stream {stream} --set {want}")
                volumes[str(stream)] = level
                step(True, f"The {word} volume was {level} of {highest}. It is now {want}.")
    result.undo["volumes"] = volumes

    services = screenreader.split_services(result.undo.get("enabled_accessibility_services") or "")
    if services and not all(screenreader.is_helper(screenreader.full_component(s)) for s in services):
        restart_services(sh, services)
        step(True, "The screen reader was restarted.")
    elif start_reader:
        service = reader_to_start(sh, remembered.get("services"))
        if service:
            services = [*services, service]
            restart_services(sh, services)
            name = screenreader.KNOWN_READERS.get(service.split("/")[0], service.split("/")[0])
            step(True, f"No screen reader was on. {name} was turned on.")
        else:
            step(False, "No screen reader was on and none was found on the device. What you can do: install one from the Sideload apps page, then press F8.")

    now = [screenreader.full_component(s) for s in services]
    if services and not set(now) & set(screenreader.enabled_services(sh)):
        for command in screenreader.service_commands(services):         # one more try, then tell the truth
            sh(command)
        if not set(now) & set(screenreader.enabled_services(sh)):
            step(False, "The speech engine was changed, but the screen reader did not turn on again. What you can do: restart the device, or press F8 to set the screen reader up again.")
            return result
    make_it_speak(sh)
    result.ok = True
    step(True, f"Finished. The phone uses {info.name} now. If you still hear nothing, choose Try the next engine. If you hear speech but cannot understand it, press F3.")
    return result


def normal_speech(sh, report=None) -> Outcome:
    """For speech that is there but cannot be understood: rate, pitch and language as on a new device, and a middle volume.
    The speech engine and the screen reader stay. What was before is in .undo, as after a rescue."""
    result = Outcome()

    def step(ok: bool, text: str):
        result.steps.append((ok, text))
        if report:
            report(text)

    first = sh("settings get secure tts_default_rate")
    if looks_failed(first.code, first.out):
        step(False, first.why)
        return result
    result.undo = read_settings(sh)
    refused = ""
    for key, word in (("tts_default_rate", "speech rate"), ("tts_default_pitch", "speech pitch")):
        was = result.undo.get(key)
        if was in (None, "", "100"):
            step(True, f"The {word} was already normal.")
            continue
        r = put_setting(sh, key, None)                      # without a value Android uses its own, which is 100 percent
        now = sh(f"settings get secure {key}").out.strip()
        if looks_failed(r.code, r.out) or now not in ("null", "100", ""):
            refused = r.why if looks_failed(r.code, r.out) else errors.tell("SecurityException")
            step(False, f"The {word} is still {was} percent. {refused}")
        else:
            step(True, f"The {word} was {was} percent. It is normal again, 100 percent.")
    if result.undo.get("tts_default_locale"):
        put_setting(sh, "tts_default_locale", None)
        step(True, "The speech language follows the phone's language again.")
    volumes = {}
    for stream, word in STREAMS:
        found = _volume(sh, stream)
        if not found:
            continue
        tool, level, highest = found
        want = max(1, (highest * 6 + 5) // 10)
        if highest * 0.4 <= level <= highest * 0.8:
            step(True, f"The {word} volume is {level} of {highest}. That is well.")
        else:
            sh(f"{tool} --stream {stream} --set {want}")
            volumes[str(stream)] = level
            step(True, f"The {word} volume was {level} of {highest}. It is now {want}.")
    result.undo["volumes"] = volumes
    engine = current_engine(sh)
    if engine:
        sh(f"am force-stop {sh_quote(engine)}")             # it starts again by itself, with the new values
    services = screenreader.split_services(result.undo.get("enabled_accessibility_services") or "")
    if services:
        restart_services(sh, services)
    make_it_speak(sh)
    if refused:
        step(False, "Not everything could be put back to normal. " + refused)
        return result
    result.ok = True
    step(True, "Finished. Speech rate, pitch and volume are normal." + ("" if services else " No screen reader is on. Press F9 to turn one on."))
    return result


def make_it_speak(sh) -> None:
    """Wake the screen, go home and post a notification: each of these makes a running screen reader talk."""
    sh("input keyevent KEYCODE_WAKEUP")
    sh("input keyevent KEYCODE_HOME")
    sh("cmd notification post -t 'Speech test' eadh_speech 'If you can hear this, speech is working.'")


def put_shortcut_back(sh, saved: dict) -> list:
    """The volume key shortcut as it was. Returns the settings that Android refused."""
    refused = []
    for key in SHORTCUT:
        if key in saved:
            r = put_setting(sh, key, saved[key])
            if looks_failed(r.code, r.out):
                refused.append((key, r.why))
    return refused


def undo(sh, saved: dict) -> list:
    """Put back everything that was read before a rescue or a setup."""
    lines = [(False, f"The volume key shortcut could not be put back. {why}") for _key, why in put_shortcut_back(sh, saved)[:1]]
    for key in ("tts_default_synth", "tts_default_rate", "tts_default_pitch", "tts_default_locale"):
        if key in saved:
            r = put_setting(sh, key, saved[key])
            if looks_failed(r.code, r.out):
                lines.append((False, f"{key} could not be put back. {r.why}"))
    for stream, level in (saved.get("volumes") or {}).items():
        found = _volume(sh, int(stream))
        if found:
            sh(f"{found[0]} --stream {int(stream)} --set {int(level)}")
    services = screenreader.split_services(saved.get("enabled_accessibility_services") or "")
    if services:
        restart_services(sh, services)
    else:
        for command in screenreader.service_commands([]):
            sh(command)
    engine = saved.get("tts_default_synth")
    if not lines:
        lines.append((True, "The settings from before are back. The speech engine is "
                            + (ENGINE_NAMES.get(engine, engine) if engine else "the built-in one") + "."))
    return lines


def prepare(sh):
    """Get ready for a silent phone while speech still works. Returns (worked, sentence, values to remember)."""
    r = sh("settings put global adb_allowed_connection_time 0")
    if looks_failed(r.code, r.out):
        return False, "Android refused the change. " + r.why, {}
    engine = current_engine(sh)
    services = screenreader.enabled_services(sh)
    return True, ("This phone will keep trusting this computer. Normally it forgets after 7 days without a connection. "
                  "The present speech engine and screen reader are remembered for a rescue."), \
        {"engine": engine, "services": services}


def unprepare(sh):
    r = sh("settings delete global adb_allowed_connection_time")
    ok = not looks_failed(r.code, r.out)
    return ok, "The phone's normal 7 day limit is back." if ok else "Android refused the change. " + r.why
