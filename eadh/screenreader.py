"""Give an Android screen reader the access that normally needs a rooted phone or Shizuku.

Everything here is a normal adb command. Each "power" knows how to turn itself on and off and how to read its state.
"""
import re
from dataclasses import dataclass

from .adb import looks_failed, sh_quote

A = "android.permission."
KNOWN_READERS = {
    "com.google.android.marvin.talkback": "TalkBack",
    "com.samsung.android.accessibility.talkback": "TalkBack (Samsung)",
    "com.samsung.android.app.talkback": "Voice Assistant (Samsung)",
    "com.android.talkback": "TalkBack (open source build)",
    "com.nirenr.talkman": "Jieshuo (Commentary)",
    "io.github.aaron_gh.sandfly": "SandFly",
    "io.github.jokyboy129.sreader": "SReader",
    "io.github.starkrush123.karsa": "Karsa",
    "com.epoch.voiceunder": "VoiceUnder",
    "ph.basalahat": "Ramtalk",
    "com.audiorealm.reader": "AudioRealm Reader",
    "com.ferda.md": "Ferda Screen Reader",
    "org.talkingeye.nvda": "Nvdroid",
    "fyi.quin.backtalk": "Backtalk",
    "io.github.aaron_gh.backtalk": "Backtalk (Aaron)",
    "com.prudence.reader": "Prudence",
    "com.dianming.phoneapp": "Dianming",
}
SHORTCUT_MENU = "io.github.aaron_gh.shortcutmenu"       # no screen reader: a menu of accessibility functions for the volume keys
BOUNCEBACK = "org.accessible.bounceback"                # no screen reader and no accessibility service: it switches from one screen reader to another
COMPANIONS = {SHORTCUT_MENU: "Shortcut Menu", BOUNCEBACK: "BounceBack"}
SHIZUKU = "moe.shizuku.privileged.api"
SHIZUKU_PERMISSION = "moe.shizuku.manager.permission.API_V23"


@dataclass(frozen=True)
class Power:
    key: str
    title: str
    why: str
    perms: tuple = ()        # permissions for pm grant
    ops: tuple = ()          # app-ops switches for appops set
    kind: str = "switch"     # switch, service, shortcut, listener, dnd, battery, keep, data
    needs: str = ""          # the app must ask for this permission, or the switch does nothing


def _p(name, title, why, op=""):
    return Power(name, title, why, (A + name,), (op,) if op else ())


def _o(name, title, why, needs=""):
    return Power("op:" + name, title, why, (), (name,), needs=A + needs if needs else "")


POWERS = [
    Power("service", "Turn the screen reader itself on",
          "Adds the app's accessibility service to the list of services that are on. This works without touching the screen.",
          kind="service"),
    Power("shortcut", "Start it with the volume keys",
          "Holding both volume keys turns this screen reader on or off, also on the lock screen. On a TV remote it is usually Back and Down together.",
          kind="shortcut"),
    _o("ACCESS_RESTRICTED_SETTINGS", "Allow restricted settings",
       "Android 13 and later can block an app that was not installed from a store from becoming an accessibility service. This removes the block."),
    _p("WRITE_SECURE_SETTINGS", "Change secure settings",
       "The most useful one. The screen reader can turn itself on again, switch the speech engine and change accessibility settings by itself."),
    _p("DUMP", "Read system state",
       "Lets the screen reader ask Android for details that normal apps cannot see, such as the window or activity on the screen."),
    _o("MANAGE_ONGOING_CALLS", "See and control phone calls",
       "The screen reader can know about calls in progress and answer, hang up or mute them.", "MANAGE_ONGOING_CALLS"),
    Power("shizuku", "Use Shizuku",
          "Shizuku lends an app some of the rights that adb has. The Shizuku app must be installed and running; the Start Shizuku button does that.",
          (SHIZUKU_PERMISSION,)),
    _p("READ_LOGS", "Read the system log",
       "Some screen readers use the log to notice events that Android does not announce."),
    _p("PACKAGE_USAGE_STATS", "See which app is in use",
       "Helps the screen reader know which app is in front, for settings that differ from app to app.", "GET_USAGE_STATS"),
    _p("SYSTEM_ALERT_WINDOW", "Show windows on top of other apps",
       "Needed for on-screen menus, virtual screens and speech history windows.", "SYSTEM_ALERT_WINDOW"),
    _o("CREATE_ACCESSIBILITY_OVERLAY", "Draw accessibility overlays",
       "Lets the service draw its focus rectangle and its own touch areas."),
    _o("PROJECT_MEDIA", "Read the screen as a picture without asking",
       "Text recognition and picture description work without the Start recording question each time."),
    Power("listener", "Read notifications",
          "Turns on notification access, so messages can be read, kept in a history and dismissed.", kind="listener"),
    _o("RECEIVE_SENSITIVE_NOTIFICATIONS", "Read notifications that hold one-time codes",
       "Android 15 and later hide login codes from notification readers. This shows them to the screen reader."),
    Power("dnd", "Control Do Not Disturb", "The screen reader can read and change Do Not Disturb.", kind="dnd"),
    _p("POST_NOTIFICATIONS", "Show its own notifications", "Needed on Android 13 and later, also for its permanent notification.", "POST_NOTIFICATION"),
    Power("battery", "Never sleep to save battery",
          "Stops Android from pausing the screen reader. This is a common cause of a screen reader that goes silent.", kind="battery"),
    Power("background", "Always allowed to run in the background", "Stops background limits for the app.",
          (), ("RUN_ANY_IN_BACKGROUND", "RUN_IN_BACKGROUND", "START_FOREGROUND")),
    Power("exempt", "Exempt from power, sleep and freezing limits",
          "Extra protection on Android 14 and later. Some phones refuse it; that does no harm.",
          (), ("SYSTEM_EXEMPT_FROM_POWER_RESTRICTIONS", "SYSTEM_EXEMPT_FROM_HIBERNATION", "SYSTEM_EXEMPT_FROM_SUSPENSION")),
    Power("data", "Use the internet while Data Saver is on",
          "Picture descriptions, translation and voice downloads also work in the background when Data Saver limits other apps.", kind="data"),
    Power("bgstart", "Open its own windows at any time",
          "Android 14 and later stop apps from opening a window when they are not on the screen. A screen reader is almost never on the screen. Some phones refuse this; that does no harm.",
          (), ("SYSTEM_EXEMPT_FROM_ACTIVITY_BG_START_RESTRICTION",)),
    Power("keep", "Keep permissions even if the app is not opened",
          "Android takes permissions away from apps that look unused. A screen reader is rarely opened, so this protects it.",
          (), ("AUTO_REVOKE_PERMISSIONS_IF_UNUSED",), kind="keep"),
    _p("SET_VOLUME_KEY_LONG_PRESS_LISTENER", "Use long presses of the volume keys",
       "The screen reader can receive a long press of a volume key, also when the screen is off."),
    _p("SET_MEDIA_KEY_LISTENER", "Use headset and media buttons",
       "The screen reader can receive headset and media buttons before music apps do."),
    _o("AUDIO_ACCESSIBILITY_VOLUME", "Change the accessibility volume", "Speech volume can be changed apart from music volume."),
    Power("audiofocus", "Lower other sounds and use media buttons", "Needed to make music quieter while speech plays.",
          (), ("TAKE_AUDIO_FOCUS", "TAKE_MEDIA_BUTTONS", "PLAY_AUDIO")),
    Power("audiocontrol", "Control sound from the background",
          "Newer Android versions limit sound control by apps that are not on the screen.",
          (), ("CONTROL_AUDIO", "CONTROL_AUDIO_PARTIAL")),
    Power("clipboard", "Read and write the clipboard", "For copying the last spoken phrase and reading what was copied.",
          (), ("READ_CLIPBOARD", "WRITE_CLIPBOARD")),
    _o("WRITE_SETTINGS", "Change system settings", "Brightness, sounds, screen timeout and similar settings.", "WRITE_SETTINGS"),
    _o("WRITE_SYSTEM_PREFERENCES", "Change settings of the Settings app", "Android 16 and later.", "WRITE_SYSTEM_PREFERENCES"),
    _o("ACCESS_HID", "Talk to braille displays and other USB or Bluetooth input devices",
       "Newest Android versions only. Direct access to HID braille displays.", "ACCESS_HID"),
    _p("BLUETOOTH_CONNECT", "Connect to Bluetooth devices", "Needed for braille displays and keyboards on Android 12 and later.", "BLUETOOTH_CONNECT"),
    _p("BLUETOOTH_SCAN", "Find Bluetooth devices", "Needed to find a new braille display on Android 12 and later.", "BLUETOOTH_SCAN"),
    _p("ACCESS_FINE_LOCATION", "Precise location", "Older Android versions need it to find Bluetooth braille displays. Also used for Where am I commands."),
    _p("ACCESS_COARSE_LOCATION", "Approximate location", "Used by some screen readers to find Bluetooth devices."),
    _p("READ_PHONE_STATE", "Know when a call comes in", "Lets speech stop or change during calls, and lets the caller be announced."),
    _p("ANSWER_PHONE_CALLS", "Answer and end calls", "For the gesture that answers or ends a call."),
    _p("CALL_PHONE", "Start phone calls", "For call commands inside the screen reader."),
    _p("READ_PHONE_NUMBERS", "Read this phone's own numbers", "Tells SIM cards apart."),
    _p("READ_CALL_LOG", "Read the call history", "Caller number for announcements on Android 9 and later."),
    _p("READ_CONTACTS", "Read contacts", "Speaks the caller's name in place of the number."),
    _p("READ_SMS", "Read text messages", "For screen readers that can read messages aloud."),
    _p("RECEIVE_SMS", "Notice new text messages", "For announcing a new message."),
    _p("READ_CALENDAR", "Read the calendar", "For screen readers that speak the next appointment."),
    _p("RECORD_AUDIO", "Use the microphone", "For voice commands and dictation."),
    _p("CAMERA", "Use the camera", "For light detection and describing pictures."),
    _p("NEARBY_WIFI_DEVICES", "Find nearby Wi-Fi devices", "For features that work over a local connection."),
    _p("ACCESS_LOCAL_NETWORK", "Use the local network", "Newest Android versions ask for this before an app can reach a computer in the home."),
    _p("READ_MEDIA_AUDIO", "Read sound files", "For your own sound themes on Android 13 and later."),
    _p("READ_MEDIA_IMAGES", "Read pictures", "For describing saved pictures on Android 13 and later."),
    _p("READ_EXTERNAL_STORAGE", "Read shared files", "Sound themes, labels and backups on Android 12 and earlier."),
    _p("WRITE_EXTERNAL_STORAGE", "Write shared files", "Backups on Android 10 and earlier."),
    _o("MANAGE_EXTERNAL_STORAGE", "Read and write all shared files",
       "For backups, scripts, sound themes and labels in your own folders on Android 11 and later.", "MANAGE_EXTERNAL_STORAGE"),
    _o("TURN_SCREEN_ON", "Turn the screen on", "The screen can wake for a call or alarm so it can be read.", "TURN_SCREEN_ON"),
    _o("USE_FULL_SCREEN_INTENT", "Show full-screen alerts", "Calls and alarms over the lock screen.", "USE_FULL_SCREEN_INTENT"),
    _o("SCHEDULE_EXACT_ALARM", "Use exact alarms", "Spoken clock and timers at the right minute.", "SCHEDULE_EXACT_ALARM"),
    _o("REQUEST_INSTALL_PACKAGES", "Install its own updates and add-ons",
       "For screen readers that update themselves or install add-ons.", "REQUEST_INSTALL_PACKAGES"),
    _o("MEDIA_ROUTING_CONTROL", "Choose where sound plays", "Speaker, headset or Bluetooth.", "MEDIA_ROUTING_CONTROL"),
    _p("INTERACT_ACROSS_USERS", "Work with the phone's other users", "Helps with work profiles and second users."),
    _p("CHANGE_CONFIGURATION", "Change language and screen configuration", "For language switching by the screen reader."),
    _p("SET_ANIMATION_SCALE", "Turn animations off", "Fewer animations make focus faster."),
    _p("CONFIGURE_DISPLAY_BRIGHTNESS", "Control screen brightness fully", "For a dark screen or screen curtain."),
    _p("BATTERY_STATS", "Read detailed battery information", "For speaking battery health and use."),
    Power("a11yops", "Allowed to be an accessibility service", "The basic switches behind every accessibility service. They are normally on.",
          (), ("BIND_ACCESSIBILITY_SERVICE", "ACCESS_ACCESSIBILITY")),
]

SYSTEM_ONLY = (
    "Some rights stay closed even to adb: INJECT_EVENTS, READ_FRAME_BUFFER, CAPTURE_AUDIO_OUTPUT, "
    "REAL_GET_TASKS, MANAGE_ACCESSIBILITY and CHANGE_ACCESSIBILITY_VOLUME. Android gives them only to apps signed by "
    "the phone's maker. A screen reader that supports Shizuku can reach some of the same features through Shizuku.")


# ----- reading the phone -------------------------------------------------------------------------------------------

def parse_components(text: str) -> list:
    return re.findall(r"^\s*([A-Za-z][\w.]*/[\w.$]+)\s*$", text, re.M)


def full_component(component: str) -> str:
    package, _, name = component.partition("/")
    return f"{package}/{package}{name}" if name.startswith(".") else component


def split_services(value: str) -> list:
    value = value.strip()
    return [] if value in ("", "null") else [s for s in value.split(":") if "/" in s]


def accessibility_services(sh) -> list:
    """Components of every accessibility service on the device."""
    out = sh("cmd package query-services --brief -a android.accessibilityservice.AccessibilityService").out
    return sorted({full_component(c) for c in parse_components(out)})


def enabled_services(sh) -> list:
    return [full_component(s) for s in split_services(sh("settings get secure enabled_accessibility_services").out)]


# Services that are no screen reader, although some are inside a screen reader's package. Google's TalkBack package holds four.
HELPERS = re.compile(r"BrailleBack|BrailleIme|Select_?To_?Speak|SwitchAccess|UniversalSwitch|AccessibilityMenu|AssistantMenu|SoundAmplifier|VoiceAccess|LiveTranscribe|Magnif|ActionBlocks", re.I)


def is_helper(component: str) -> bool:
    return bool(HELPERS.search(component.partition("/")[2]))


def is_reader(component: str) -> bool:
    """True for a service that is a screen reader, as far as its name tells."""
    return not is_helper(component) and (component.split("/")[0] in KNOWN_READERS or bool(re.search(r"talkback|screen_?reader", component, re.I)))


def reader_name(component: str) -> str:
    package = component.split("/")[0]
    return COMPANIONS.get(package) or KNOWN_READERS.get(package, package)


def requested_permissions(dump: str) -> set:
    m = re.search(r"^\s+requested permissions:\n((?:\s+[\w.]+(?::.*)?\n)+)", dump, re.M)
    names = set()
    if m:
        for line in m.group(1).splitlines():
            name = line.strip().split(":")[0]
            if line.strip().endswith("permissions:"):
                break
            if "." in name:
                names.add(name)
    return names


def granted_permissions(dump: str) -> set:
    return set(re.findall(r"^\s+([\w.]+): granted=true", dump, re.M))


def parse_appops(text: str) -> dict:
    return {m.group(1): m.group(2) for m in re.finditer(r"(?:^|: )([A-Z][A-Z0-9_]+): (allow|ignore|deny|default|foreground)", text, re.M)}


def notification_access(sh) -> dict:
    """{"listener": components that may read notifications, "dnd": packages that may change Do Not Disturb}, asked from the
    notification service itself. The settings with these names are written late, and since Android 12 the one for Do Not
    Disturb is not written at all. They only help on devices that do not tell. None: the device did not answer."""
    out, found, kind = sh('am get-current-user; dumpsys notification | grep -E "Allowed |isPrimary:"').out, {}, ""
    user = (re.search(r"^(\d+)\s*$", out, re.M) or ["", "0"])[1]
    for line in out.splitlines():
        if line.strip().startswith("Allowed "):
            kind = {"Allowed notification listeners:": "listener", "Allowed condition providers:": "dnd"}.get(line.strip(), "")
            if kind:
                found[kind] = set()
            continue
        m = re.match(r"\s*(\S*) \(user: (\d+) isPrimary: (true|false)", line)
        if m and kind and m.group(2) == user and (m.group(3) == "true" or kind == "listener"):
            found[kind] |= {full_component(c) if kind == "listener" else c for c in m.group(1).split(":") if c}
    for kind, name in (("listener", "enabled_notification_listeners"), ("dnd", "enabled_notification_policy_access_packages")):
        if kind not in found:
            r = sh(f"settings get secure {name}")
            found[kind] = None if r.code else {full_component(c) if kind == "listener" else c for c in r.out.strip().split(":") if c and c != "null"}
    return found


class Reader:
    """One app on the device and what it may do. sh(command) runs a device shell command and returns a Result."""

    def __init__(self, sh, package: str):
        self.sh, self.package = sh, package
        self.requested, self.granted, self.ops = set(), set(), {}
        self.services, self.listeners = [], []
        self.enabled, self.allowed_listeners, self.battery, self.dnd, self.shortcut = [], set(), False, False, ""
        self.uid, self.data = "", False
        self.found = False

    def refresh(self) -> bool:
        q, sh = sh_quote(self.package), self.sh
        dump = sh(f"dumpsys package {q}").out
        self.found = f"Package [{self.package}]" in dump
        self.requested, self.granted = requested_permissions(dump), granted_permissions(dump)
        self.ops = parse_appops(sh(f"appops get {q}").out)
        self.services = sorted((s for s in accessibility_services(sh) if s.startswith(self.package + "/")),
                               key=lambda s: (is_helper(s), not re.search("talkback|reader", s.partition("/")[2], re.I)))        # the screen reader itself first
        listeners = parse_components(sh("cmd package query-services --brief -a android.service.notification.NotificationListenerService").out)
        self.listeners = [full_component(c) for c in listeners if c.startswith(self.package + "/")]
        self.enabled = enabled_services(sh)
        allowed = notification_access(sh)
        self.allowed_listeners = allowed["listener"] or set()
        self.battery = bool(re.search(rf"(?:^|,){re.escape(self.package)}(?:,|\s|$)", sh("dumpsys deviceidle whitelist").out, re.M))
        self.dnd = self.package in (allowed["dnd"] or ())
        self.shortcut = sh("settings get secure accessibility_shortcut_target_service").out.strip()
        number = re.search(r"^\s+(?:userId|appId|uid)=(\d+)", dump, re.M)
        self.uid = number.group(1) if number else ""
        self.data = self.uid in re.findall(r"\b\d+\b", sh("cmd netpolicy list restrict-background-whitelist").out)
        return self.found

    def possible(self, power: Power) -> str:
        """An empty string when the power can be used, or the reason why not."""
        if power.kind in ("service", "shortcut"):
            return "" if self.services else "this app has no accessibility service"
        if power.kind == "listener":
            return "" if self.listeners else "this app has no notification reader"
        if power.kind == "data":
            return "" if self.uid else "the device did not give the app's number"
        if power.kind == "dnd":
            return "" if A + "ACCESS_NOTIFICATION_POLICY" in self.requested else "the app does not ask for this"
        if power.perms and not any(p in self.requested for p in power.perms):
            return "the app does not ask for this permission"
        if power.needs and power.needs not in self.requested:
            return "the app does not ask for this permission"
        return ""

    def state(self, power: Power):
        """True, False, or None when the phone does not say."""
        if power.kind == "service":
            return any(s in self.enabled for s in self.services if not is_helper(s) or is_helper(self.services[0]))
        if power.kind == "shortcut":
            return any(full_component(c) in self.services for c in split_services(self.shortcut))
        if power.kind == "listener":
            return any(c in self.allowed_listeners for c in self.listeners)
        if power.kind == "battery":
            return self.battery
        if power.kind == "data":
            return self.data
        if power.kind == "dnd":
            return self.dnd
        if power.perms:
            return all(p in self.granted for p in power.perms if p in self.requested)
        modes = [self.ops.get(op) for op in power.ops]
        want = "ignore" if power.kind == "keep" else "allow"
        if all(m == want for m in modes):
            return True
        return False if any(m in ("allow", "ignore", "deny") for m in modes) else None

    def describe(self, power: Power) -> str:
        reason = self.possible(power)
        if reason:
            return f"{power.title}: not possible, {reason}"
        state = self.state(power)
        return f"{power.title}: " + ("on" if state else "off" if state is False else "normal, not set")

    # ----- changing ------------------------------------------------------------------------------------------------

    def commands(self, power: Power, on: bool) -> list:
        q = sh_quote(self.package)
        if power.kind == "service":
            return []                                    # needs the current list; see change()
        if power.kind == "shortcut":
            if not on:
                return ["settings delete secure accessibility_shortcut_target_service"]
            return [f"settings put secure accessibility_shortcut_target_service {sh_quote(self.services[0])}",
                    "settings put secure accessibility_shortcut_on_lock_screen 1",
                    "settings put secure accessibility_shortcut_dialog_shown 1"]         # else the first use only asks a question, which a silent device cannot read out
        if power.kind == "listener":
            verb = "allow_listener" if on else "disallow_listener"
            return [f"cmd notification {verb} {sh_quote(c)}" for c in self.listeners]
        if power.kind == "dnd":
            return [f"cmd notification {'allow_dnd' if on else 'disallow_dnd'} {q}"]
        if power.kind == "battery":
            return [f"dumpsys deviceidle whitelist {'+' if on else '-'}{q}"]
        if power.kind == "data":
            return [f"cmd netpolicy {'add' if on else 'remove'} restrict-background-whitelist {self.uid}"]
        out = [f"pm {'grant' if on else 'revoke'} {q} {p}" for p in power.perms if p in self.requested]
        mode = ("ignore" if power.kind == "keep" else "allow") if on else "default"
        for op in power.ops:
            uid = "--uid " if op == "MANAGE_EXTERNAL_STORAGE" else ""
            out.append(f"appops set {uid}{q} {op} {mode}")
        return out

    def change(self, power: Power, on: bool):
        """Returns (worked, sentence)."""
        word = "on" if on else "off"
        reason = self.possible(power)
        if reason:
            return False, f"{power.title}: not possible, {reason}."
        if power.kind == "service":
            return self._service(on)
        problems, done = [], 0
        for command in self.commands(power, on):
            r = self.sh(command)
            if looks_failed(r.code, r.out):
                problems.append(r.why)
            else:
                done += 1
        if done and problems:
            return True, f"{power.title}: partly {word}. This device does not have every switch behind it."
        if problems:
            return False, f"{power.title}: not changed. {problems[0]}"
        return True, f"{power.title}: {word}."

    def _service(self, on: bool):
        current = enabled_services(self.sh)
        mine = [s for s in self.services if not is_helper(s)] or self.services          # Select to Speak and the like stay as they are
        others = [s for s in current if on and s not in mine and is_reader(s)]        # two readers must not talk at once
        already = [s for s in current if s in mine]
        wanted = [s for s in current if s not in mine and s not in others] + ((already or mine[:1]) if on else [])
        for command in service_commands(wanted):
            self.sh(command)
        now = enabled_services(self.sh)
        if any(s in now for s in mine) == on:
            text = f"{reader_name(self.package)} is " + ("on." if on else "off.")
            if others:
                text += " " + " and ".join(reader_name(s) for s in others) + " is off, so that two screen readers do not speak at once."
            return True, text
        return False, "Android did not accept the change of accessibility services. What you can do: restart the device and try again. On the phone itself, Settings, Accessibility has the same switch."

    def turn_on_everything(self, report=None, stop=None, switch=True, only=None, skip=()) -> list:
        """Every power this app can accept, then every other permission it asks for that a PC may grant.
        switch=False leaves the choice of the running screen reader and of the volume key shortcut alone.
        skip: keys of powers that the person wants to stay as they are.
        only: for an app that is no screen reader. It gets what it asks for itself, and of all the rest only these powers."""
        results, covered = [], set()
        shizuku = "package:" in self.sh(f"pm path {SHIZUKU}").out
        order = sorted(POWERS, key=lambda p: p.kind == "service")       # the service itself goes last
        for power in order:
            if stop and stop.is_set():
                return results
            covered.update((*power.perms, power.needs))
            if self.possible(power) or power.key in skip or (not switch and power.kind in ("service", "shortcut")):
                continue
            if power.key == "shizuku" and not shizuku:                      # nothing is missing without it
                continue
            if only is not None and power.key not in only and not (power.perms or power.needs or power.kind == "dnd"):
                continue
            results.append(self.change(power, True))
            if report:
                report(results[-1][1])
        from . import permissions
        known = permissions.by_name()
        for name in sorted(self.requested - covered - self.granted):
            if stop and stop.is_set():
                break
            commands = permissions.commands(known[name], self.package, True) if name in known else [f"pm grant {sh_quote(self.package)} {name}"]
            if not commands:
                continue                    # given by Android itself, or reserved for the system
            answers = [self.sh(c) for c in commands]
            r = next((a for a in answers if looks_failed(a.code, a.out)), answers[0])
            ok = any(not looks_failed(a.code, a.out) for a in answers)
            if not ok and name not in known:
                continue                    # a phone maker's or another app's own permission that is not a PC matter
            results.append((ok, f"{permissions.spoken(name).capitalize()}: " + ("granted." if ok else "not granted. " + r.why)))
            if report:
                report(results[-1][1])
        return results


def service_commands(services: list) -> list:
    value = ":".join(services)
    return [f"settings put secure enabled_accessibility_services {sh_quote(value)}",
            f"settings put secure accessibility_enabled {1 if services else 0}"]


# ----- Shizuku -----------------------------------------------------------------------------------------------------


def start_shizuku(sh):
    """Start Shizuku's service from the PC. Returns (worked, sentence)."""
    path = sh(f"pm path {SHIZUKU}").out
    m = re.search(r"package:(\S+)/base\.apk", path)
    if not m:
        return False, "Shizuku is not installed on this device. What you can do: nothing is missing without it, because F7 gives full access without Shizuku. If you want it, install the Shizuku app first, then try again."
    # The manual's script first; newer versions carry the starter inside the app folder.
    script = f"/sdcard/Android/data/{SHIZUKU}/start.sh"
    r = sh(f"if [ -f {script} ]; then sh {script}; else L=$(ls {sh_quote(m.group(1))}/lib/*/libshizuku.so 2>/dev/null | head -n 1); "
           f"if [ -n \"$L\" ]; then \"$L\"; else echo 'error: no starter found'; fi; fi")
    if re.search(r"shizuku_starter exit with 0|exit with 0|service.*start", r.out, re.I) and "error" not in r.out.lower():
        return True, "Shizuku is running. It stops when the phone restarts, so do this again after a restart."
    if sh("pidof shizuku_server").out.strip():
        return True, "Shizuku is running. It stops when the phone restarts, so do this again after a restart."
    return False, "Shizuku did not start. What you can do: on the phone, find Shizuku in the list of all apps and double tap it, wait until it has opened, then try again."


def allow_shizuku(sh, package: str):
    r = sh(f"pm grant {sh_quote(package)} {SHIZUKU_PERMISSION}")
    if looks_failed(r.code, r.out):
        return False, "This app does not ask for Shizuku access, or Shizuku is not installed. What you can do: press F7, which gives full access without Shizuku."
    return True, "Shizuku access is granted. If the app still says no access, open Shizuku and allow it under Authorized applications."
