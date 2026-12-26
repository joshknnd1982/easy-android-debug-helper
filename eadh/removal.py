"""Remove apps: those the person installed, and built-in ones that nobody needs, but never a part that the device or its speech needs.

Which built-in app may go is decided twice. First by a list of known apps, written for this program. Then by asking the device what
is in use now: the speech, the keyboard, the home screen, the phone app. An app that is on no list stays, unless it comes from another
company and can be opened like a normal app. A removed built-in app stays in the system part of the device, so it can be put back.
"""
import json
import re
from dataclasses import dataclass
from functools import lru_cache

from . import changes, errors, log, paths, rescue, screenreader
from .adb import looks_failed, sh_quote

KINDS = [       # what the person can choose to see
    ("bloat", "Bloatware: built-in apps that most people do not need"),
    ("extra", "Extras: built-in apps that some people use"),
    ("other", "Built-in apps of other companies, not known to this program"),
    ("mine", "Apps that you installed"),
    ("gone", "Built-in apps that are removed or turned off"),
    ("kept", "Important system apps, protected"),
]
# Parts of Android and of the chips. Apps from the list of known apps are looked up first.
CORE = [
    (r"android|android\..*|com\.android\..*|.*\.overlay(\..*)?|.*auto_generated_rro.*|com\.google\.android\.(gms|gsf.*|webview|trichromelibrary.*|packageinstaller|permissioncontroller|"
     r"networkstack.*|ext\..*|modulemetadata|providers\..*|overlay\..*|documentsui|wifi\..*|connectivity\..*|cellbroadcast.*|bluetooth.*|nfc.*|configupdater|setupwizard|sdksandbox|appsearch.*|"
     r"safetycenter.*|photopicker|dialer|contacts|apps\.messaging|inputmethod\..*|apps\.nexuslauncher|tvlauncher|apps\.tv\.launcherx|googlequicksearchbox|soundpicker|deskclock)",
     "It is a part of Android itself. Without it the device may not start, call or connect."),
    (r"(com\.(qualcomm|qti|mediatek|broadcom|nvidia|unisoc|sprd|spreadtrum|trustonic|quicinc|goodix|fingerprints|dolby|dts|dsi\.ant|nxp|st|realtek|amlogic|rockchip|marvell|silead|focaltech|synaptics|cirrus|dirac|waves|maxxaudio)|"
     r"vendor|org\.(codeaurora|simalliance)|android\.hardware)(\..*)?",
     "It belongs to the chips of the device, like a driver. Without it calls, Wi-Fi, sound, the camera or the fingerprint reader can stop."),
    (r"com\.sec\.(imsservice|epdg.*|phone.*|android\.(app\.launcher|provider.*|inputmethod.*|app\.(camera|myfiles|clockpackage)|gallery3d|emergencylauncher|sdhms|soagent))|"
     r"com\.samsung\.android\.(incallui|dialer|app\.(contacts|telephonyui)|messaging|honeyboard|providers\..*|biometrics.*|knox\..*|networkstack.*|wifi\..*|lool|MtpApplication|bluetooth.*|cidmanager|scs|sm\.policy|accessibility.*)|"
     r"com\.miui\.(home|securitycenter|securitycore|securityadd|system|core|guardprovider|gallery|cit|daemon|rom)|com\.xiaomi\.(finddevice|xmsf|account|simactivate\.service|bluetooth|misettings)|miui\.systemui\.plugin|"
     r"com\.(coloros|oplus|oppo)\.(launcher|safecenter|securitypermission|systemui.*|phonemanager|bluetooth.*)|net\.oneplus\.launcher|com\.huawei\.(android\.launcher|systemmanager|hwid|android\.hwouc)|"
     r"com\.(bbk\.launcher2|iqoo\.secure|vivo\.(permissionmanager|daemonservice)|motorola\.(launcher3|android\.providers.*)|transsion\.(hilauncher|phonemaster))|com\.amazon\.(tv\.launcher|firelauncher|device.*|kindle\.otter.*)",
     "The device needs it. Phones have stopped starting or calling after it was removed."),
]
CORE = [(re.compile(pattern), reason) for pattern, reason in CORE]
MAKERS = re.compile(r"(com|net|cn|org)\.(google|sec|samsung|osp|skms|wssyncmldm|miui|xiaomi|mi|duokan|oppo|coloros|oplus|heytap|nearme|realme\w*|oneplus|huawei|hihonor|honor|vivo|bbk|iqoo|transsion|transsnet|tecno|infinix|itel|"
                    r"motorola|lenovo|sony\w*|lge|hmd\w*|nokia|evenwell|nothing|asus|amazon|tcl|tct|zte|nubia|fairphone|hisense|sharp|kyocera|fujitsu|blackberry|htc|meizu|flyme|oculus|meta|lineageos)(\..*)?")
MAKER = "It comes from the maker of the device or from Google, and this program does not know that it can go without harm."
HIDDEN = "It works in the background and has no screen of its own. This program does not know what needs it."
SYSTEM = "It runs with the rights of the system itself, so other parts depend on it."
ELSEWHERE = ("What you can do: on the device, open Settings, Apps, choose this app, and find Disable there. Android offers it only when the device can do without the app.")


@dataclass
class App:
    package: str
    name: str = ""
    kind: str = ""              # one of KINDS
    what: str = ""              # what it does, in a sentence
    reason: str = ""            # why it is protected
    state: str = ""             # off, removed, or empty

    @property
    def builtin(self) -> bool:
        return self.kind != "mine"

    @property
    def note(self) -> str:
        if self.kind == "gone":
            return "removed" if self.state == "removed" else "turned off"
        if self.kind == "kept":
            return "protected"
        return (self.what or ("Installed by you" if self.kind == "mine" else "Not known")) + (" It is turned off now." if self.state == "off" else "")

    @property
    def about(self) -> str:
        first = f"{self.name}. {self.what}".strip() if self.name != self.package else self.what
        more = {
            "bloat": "Uninstall takes it off the device for you. Its data is deleted. You can put it back on this page.",
            "extra": "Some people need it, so think first. Uninstall takes it off the device for you, and its data is deleted. You can put it back on this page.",
            "other": "It came with the device and is made by another company. This program does not know it. Remove it only if you know that you do not use it. You can put it back on this page.",
            "mine": "Uninstall deletes the app and its data. To get it back, you must install it again.",
            "gone": "It is still in the system part of the device. " + ("Put back brings it back as if it were new." if self.state == "removed" else "Put back turns it on again, with its data."),
            "kept": f"This program does not remove it. {self.reason}" + ("" if "What you can do" in self.reason else " " + ELSEWHERE),
        }[self.kind]
        return "\n".join(x for x in (first, more, f"Package name: {self.package}") if x)


@lru_cache(1)
def known() -> dict:
    """package -> (bloat or extra, name, what it is)"""
    return {k: tuple(v) for k, v in json.loads((paths.package_dir() / "data" / "bloat.json").read_text("utf-8")).items()}


def spoken_names() -> dict:
    return {**rescue.ENGINE_NAMES, **screenreader.KNOWN_READERS}


def important(package: str) -> str:
    """Why an app must stay, as far as its name tells; or an empty string."""
    if package in known():
        return ""
    if package in ("com.google.android.tts", "com.samsung.SMT", "com.svox.pico") or (package in screenreader.KNOWN_READERS and package.startswith(("com.google.", "com.samsung.", "com.android."))):
        return "It is a built-in screen reader or speech engine. Speech rescue needs it when the device goes silent."
    return next((reason for pattern, reason in CORE if pattern.fullmatch(package)), "")


REMOVES = re.compile(r"\b(?:pm|cmd package)\s+(uninstall|disable\S*|hide|suspend|archive)\s+(.*)")


def refuse(tool: str, args: list) -> str:
    """For the pages with single commands: why this command must not run, or an empty string."""
    package = ""
    if tool == "adb" and args[:1] == ["uninstall"]:
        package = args[-1]
    elif tool == "shell":
        m = REMOVES.search(args[0])
        package = m.group(2).split()[-1].strip("'\"").split("/")[0] if m and m.group(2).split() else ""
    reason = important(package) if package else ""
    return f"{package} is protected. {reason} {ELSEWHERE} If you are sure all the same, the Any command page runs what you type." if reason else ""


# ----- reading the device ------------------------------------------------------------------------------------------

def _list(sh, flags: str) -> dict:
    """package -> its number"""
    return {m.group(1): int(m.group(2) or 0) for m in re.finditer(r"^package:([\w.]+)(?: uid:(\d+))?", sh(f"pm list packages {flags}").out, re.M)}


def _starts(out: str) -> set:
    return set(re.findall(r"^\s*([\w.]+)/[\w.$]+", out, re.M))


def in_use(sh, user: str, builtin: dict) -> dict:
    """package -> why it must stay now. Asked fresh before every removal."""
    out, who = {}, f"--user {user}"
    speech = changes.speech_now(sh)
    engines = _starts(sh("cmd package query-services --brief -a android.intent.action.TTS_SERVICE").out)
    talking = {s.split("/")[0] for s in speech.readers} | ({speech.engine} if speech.engine else engines if len(engines) == 1 else set())
    for p in talking:
        out[p] = "It speaks now. What you can do: turn on another screen reader or speech engine first, for example with F8. Then it can be removed."
    for p in {s.split("/")[0] for s in speech.services}:
        if p in builtin:
            out.setdefault(p, "It is an accessibility app that is on now. What you can do: turn it off on the Screen reader access page first.")
    for p in engines | {s.split("/")[0] for s in screenreader.accessibility_services(sh) if screenreader.is_reader(s)}:
        if p in builtin:
            out.setdefault(p, "It is a built-in screen reader or speech engine. Speech rescue needs it when the device goes silent.")
    keyboard = sh("settings get secure default_input_method").out.strip().split("/")[0]
    out.setdefault(keyboard, "It is the keyboard in use. What you can do: choose another keyboard in the device's settings first.")
    for p in _starts(sh(f"cmd package resolve-activity --brief {who} -a android.intent.action.MAIN -c android.intent.category.HOME").out):
        out.setdefault(p, "It is the home screen in use. What you can do: choose another home screen in the device's settings first.")
    for role, words in (("DIALER", "phone app"), ("SMS", "app for text messages")):
        for p in re.findall(r"^([\w.]+)\s*$", sh(f"cmd role get-role-holders {who} android.app.role.{role}").out, re.M):
            if p in builtin:
                out.setdefault(p, f"It is the {words} in use. Emergency calls and messages may need it.")
    web = re.search(r"Current WebView package[^:]*:\s*\(?([\w.]+)", sh("dumpsys webviewupdate").out)
    if web:
        out.setdefault(web.group(1), "Apps use it to show web pages, so many apps would stop working.")
    for p in re.findall(r"admin=(?:ComponentInfo\{)?([\w.]+)/", sh("dpm list-owners").out):
        out.setdefault(p, "It manages this device, for example for a company. What you can do: ask the person who manages it.")
    out.pop("", None)
    out.pop("null", None)
    return out


def names(sh, user: str, packages: list) -> dict:
    """The names that people know, as the device writes them in its own language. Android 11 and later can tell most of them."""
    out = {}
    for start in range(0, len(packages), 40):
        part = [p for p in packages[start:start + 40] if re.fullmatch(r"[\w.]+", p)]
        text = sh(f'for p in {" ".join(part)}; do for n in app_name application_name; do v=$(cmd overlay lookup --user {user} $p $p:string/$n 2>/dev/null) && [ -n "$v" ] && echo "@ $p $v" && break; done; done').out
        found = re.findall(r"^@ ([\w.]+) (.+)$", text, re.M)
        for p, name in found:
            name = name.split(" -> ")[-1].strip()
            if 0 < len(name) <= 60 and not re.search(r"^[@?]|Error|Exception|app_name", name):
                out[p] = name
        if start == 0 and not found:
            break                                       # an older Android; asking for the rest would only take time
    return out


def look(sh):
    """Every app with what may be done with it. Returns (user, apps), or None when the device does not answer."""
    m = re.search(r"^\d+", sh("am get-current-user").out.strip())
    user = m.group(0) if m else "0"
    who = f"--user {user}"
    builtin, mine = _list(sh, f"-s -U {who}"), _list(sh, f"-3 -U {who}")
    if not builtin:
        return None
    before, off = _list(sh, f"-s -u {who}"), _list(sh, f"-d {who}")
    screens = set()
    for kind in ("LAUNCHER", "LEANBACK_LAUNCHER"):
        screens |= _starts(sh(f"cmd package query-activities --brief {who} -a android.intent.action.MAIN -c android.intent.category.{kind}").out)
    used, table, called = in_use(sh, user, builtin), known(), spoken_names()
    apps = []
    for p, number in builtin.items():
        level, name, what = table.get(p, ("", called.get(p, p), ""))
        app = App(p, name, level, what, state="off" if p in off else "")
        if p in off:
            app.kind = "gone"
        elif p in used:
            app.kind, app.reason = "kept", used[p]
        elif not level:
            app.reason = important(p) or (MAKER if MAKERS.fullmatch(p) else SYSTEM if 0 < number < 10000 else HIDDEN if p not in screens else "")
            app.kind = "kept" if app.reason else "other"
        apps.append(app)
    for p in before:
        if p not in builtin and p not in mine:
            _level, name, what = table.get(p, ("", called.get(p, p), ""))
            apps.append(App(p, name, "gone", what, state="removed"))
    for p in mine:
        _level, name, what = table.get(p, ("", called.get(p, p), ""))
        apps.append(App(p, name, "kept" if p in used else "mine", what, used.get(p, ""), "off" if p in off else ""))
    unnamed = [a for a in apps if a.name == a.package and (a.kind in ("mine", "other", "gone") or a.package in used)]
    found = names(sh, user, [a.package for a in unnamed]) if unnamed else {}
    for a in unnamed:
        a.name = found.get(a.package, a.name)
    apps.sort(key=lambda a: (a.name == a.package, a.name.lower()))
    return user, apps


# ----- removing and putting back -----------------------------------------------------------------------------------

def _needed(sh, package: str) -> str:
    """The last question before a built-in app goes: does Android itself keep it running all the time?"""
    dump = sh(f"dumpsys package {sh_quote(package)}").out
    if any(re.search(r"\bPERSISTENT\b", flags) for flags in re.findall(r"^\s+(?:pkgFlags|flags)=\[(.*?)\]", dump, re.M)):
        return "Android keeps it running all the time, so the system needs it."
    return ""


def remove(sh, user: str, apps: list, report=None, stop=None):
    """Returns (all worked, sentence, names of packages that are gone)."""
    tell = report or (lambda text: None)
    speech = changes.speech_now(sh)
    builtin = {a.package for a in apps if a.builtin}
    used = in_use(sh, user, builtin)
    done, off, refused = [], [], []
    for app in apps:
        if stop and stop.is_set():
            break
        q, p = sh_quote(app.package), app.package
        reason = used.get(p) or (app.builtin and (app.kind in ("kept", "gone") and (app.reason or "It is not on the device now. What you can do: choose another app.") or important(p) or _needed(sh, p)))
        if reason:
            refused.append(f"{app.name}: not changed. {reason}" + ("" if errors.DO in reason else " " + ELSEWHERE))
            tell(refused[-1])
            continue
        r = sh(f"pm uninstall --user {user} {q}" if app.builtin else f"pm uninstall {q}")
        if "Success" in r.out and not looks_failed(r.code, r.out):
            done.append(p)
            tell(f"{app.name}: removed.")
            continue
        if app.builtin:                                     # some makers do not let it go; turned off it does not run either
            second = sh(f"pm disable-user --user {user} {q}")
            if "disabled" in second.out and not looks_failed(second.code, second.out):
                off.append(p)
                tell(f"{app.name}: turned off, because this device does not let it be removed. It does not run any more.")
                continue
        refused.append(f"{app.name}: not changed. {r.why}")
        tell(refused[-1])
    after = changes.speech_now(sh)
    wanted = [s for s in speech.services if s.split("/")[0] not in done + off]
    if speech.readers and (set(after.services) != set(wanted) or after.engine != speech.engine):        # removing an app must never cost the speech
        log.info("the speech changed while apps were removed; it is put back")
        rescue.put_setting(sh, "tts_default_synth", speech.engine or None)
        rescue.restart_services(sh, wanted)
    words = [f"{len(done)} app{'s' if len(done) != 1 else ''} removed."] if done or not off else []
    if off:
        words.append(f"{len(off)} turned off, because this device does not let {'it' if len(off) == 1 else 'them'} be removed.")
    if stop and stop.is_set():
        words.append("Stopped before the end.")
    if refused:
        words.append(f"{len(refused)} not changed. " + errors.main_reason(refused))
    return not refused and bool(done or off), " ".join(words), done + off


def put_back(sh, user: str, apps: list, report=None, stop=None):
    """Built-in apps that were removed or turned off are there again. Returns (all worked, sentence)."""
    tell = report or (lambda text: None)
    good, refused = 0, []
    for app in apps:
        if stop and stop.is_set():
            break
        q = sh_quote(app.package)
        r = sh(f"cmd package install-existing --user {user} {q}" if app.state == "removed" else f"pm enable --user {user} {q}")
        if looks_failed(r.code, r.out) or not re.search(r"installed for user|new state: (?:enabled|default)", r.out):
            refused.append(f"{app.name}: not changed. {r.why}")
            tell(refused[-1])
        else:
            good += 1
            tell(f"{app.name}: on the device again.")
    words = f"{good} app{'s are' if good != 1 else ' is'} on the device again."
    return not refused and good > 0, words + (f" {len(refused)} not changed. " + errors.main_reason(refused) if refused else "")
