"""Repair common speech engine and sound problems: caches, sound settings, a fresh start of the speech engine.

What a PC may do is limited, checked in Android's own source: it can clear the caches of all apps together (pm trim-caches).
It cannot clear the system's cache partition, and it cannot restart the sound system alone: only a restart of the device does that.
"""
import re

from . import errors, newreader, rescue, screenreader
from .adb import looks_failed, sh_quote

SPEECH, SOUND, CACHE, VOICE = "speech", "sound", "cache", "voice"
PARTS = (                   # (key, words in the window, chosen at first)
    (SPEECH, "Put speech rate, pitch, language and volume back to normal", True),
    (SOUND, "Put sound settings back to normal: left and right, total silence, surround sound", True),
    (CACHE, "Clear the caches of all apps. No personal data is deleted", True),
    (VOICE, "Reset the speech engine. This deletes its settings and downloaded voices", False),
)
ALL_CACHES = "pm trim-caches 999999G"           # more than any device has, so Android clears all it can


def _free(sh):
    """Free space for apps in megabytes, or None."""
    m = re.search(r"\s(\d+)\s+(\d+)\s+(\d+)\s+\d+%", sh("df -k /data").out)
    return int(m.group(3)) // 1024 if m else None


def clear_caches(sh) -> tuple:
    before = _free(sh)
    r = sh(f"timeout 50 {ALL_CACHES}")
    if r.code == 127 or "timeout: not found" in r.out:      # Android 6 and older
        r = sh(ALL_CACHES)
    if r.code == 124:
        return True, "Android is still clearing the caches of the apps. It goes on by itself, also when the device is disconnected."
    if looks_failed(r.code, r.out):
        return False, f"The caches were not cleared. {r.why}"
    after = _free(sh)
    more = after - before if None not in (before, after) else 0
    return True, "The caches of the apps are cleared." + (f" {more} megabytes are free again." if more > 0 else "")


def sound_settings(sh) -> list:
    """Settings that make sound silent or one-sided. Mono sound and the ringer stay, because people choose them."""
    lines = []

    def put(command, good, bad):
        r = sh(command)
        failed = looks_failed(r.code, r.out)
        lines.append((not failed, f"{bad} {r.why}" if failed else good))
    get = lambda space, key: sh(f"settings get {space} {key}").out.strip()
    balance = re.fullmatch(r"-?\d+(\.\d+)?", get("system", "master_balance"))
    if balance and abs(float(balance.group())) > 0.01:
        side = "left" if float(balance.group()) < 0 else "right"
        put("settings put system master_balance 0.0", f"The sound was moved to the {side} side. It is in the middle again.", f"The sound is still moved to the {side} side.")
    zen = get("global", "zen_mode")
    if zen in ("2", "3"):
        put("cmd notification set_dnd off", f"Do Not Disturb was set to {'total silence' if zen == '2' else 'alarms only'}. It is off now.", "Do Not Disturb is still on.")
    if get("global", "encoded_surround_output") == "2":
        put("settings put global encoded_surround_output 0", "Surround sound was always on, which some speakers cannot play. It is automatic again.", "Surround sound is still always on.")
    return lines or [(True, "The sound settings were already normal.")]


def repair(sh, parts, report=None, stop=None, raw=None) -> rescue.Outcome:
    """Do the chosen parts. sh remembers what it changes, raw does not. The speech settings from before are in .undo."""
    result, raw = rescue.Outcome(), raw or sh

    def step(ok, text):
        result.steps.append((ok, text))
        if report:
            report(text)
    first = sh("settings get secure tts_default_synth")
    if looks_failed(first.code, first.out):
        step(False, first.why)
        return result
    result.undo = rescue.read_settings(sh)
    stopped = lambda: bool(stop and stop.is_set())
    if CACHE in parts:
        step(*clear_caches(sh))
    if SOUND in parts and not stopped():
        for line in sound_settings(sh):
            step(*line)
    ready = [e.package for e in rescue.engines(sh) if e.state == "ready"]
    engine = rescue.current_engine(sh) or (ready[0] if len(ready) == 1 else "")
    if VOICE in parts and not stopped():
        if engine in ready:
            step(*newreader.fresh_engine(raw, engine))
        else:
            step(False, "It is not known which speech engine is in use, so none was reset. What you can do: choose an engine on the Speech rescue page first, then try again.")
    services = screenreader.split_services(result.undo.get("enabled_accessibility_services") or "")
    if stopped():
        return result
    if engine and engine not in ready:                      # nothing can speak with an engine that is gone
        step(True, "The speech engine that is set does not work on this device, so another one is chosen.")
        saved = rescue.rescue(sh, "", None, step_of(step))
        result.undo = {**saved.undo, **result.undo}
        if not saved.ok:
            step(False, saved.summary)
    elif SPEECH in parts:
        normal = rescue.normal_speech(sh, step_of(step))
        result.undo = {**normal.undo, **result.undo}
        if not normal.ok:
            step(False, normal.summary)
    else:
        if engine:
            sh(f"am force-stop {sh_quote(engine)}")
        if services:
            rescue.restart_services(sh, services)
        rescue.make_it_speak(sh)
        step(True, "The speech engine and the screen reader were started again." if services else "No screen reader is on. Press F9 to turn one on.")
    failed = [text for ok, text in result.steps if not ok]
    result.ok = not failed
    step(result.ok, "Finished. Everything that you chose is done." if result.ok
         else f"Finished, but not everything worked. {errors.main_reason(failed) or failed[0]}")
    return result


def step_of(step):
    """A report function for the parts that tell their steps themselves. Whether they worked is asked at their end."""
    return lambda text: step(True, text)
