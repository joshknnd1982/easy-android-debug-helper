"""Where an app seems to come from: make any app appear installed from Google Play, and put that back.

Some apps, above all banking apps, close, or turn a screen reader off, when it did not come from a store. They ask Android
which app installed it. A PC may name that app, but only while it installs. The command that changes the name later
(pm set-installer) is refused, because a PC is not signed like Google Play. So an app that is on the device already is
installed once more over itself, from its own files there. Its data, settings and permissions stay.

One trace is left, and no PC can remove it: Android also notes who started the installation, which is the shell of adb.
"""
import re
import time
from dataclasses import dataclass

from . import errors, newreader, rescue, screenreader
from .adb import sh_quote

PLAY = "com.android.vending"
NAMES = {
    PLAY: "Google Play",
    "com.sec.android.app.samsungapps": "Galaxy Store",
    "com.amazon.venezia": "Amazon Appstore",
    "com.huawei.appmarket": "AppGallery",
    "com.xiaomi.mipicks": "GetApps",
    "org.fdroid.fdroid": "F-Droid",
    "com.aurora.store": "Aurora Store",
    "dev.imranr.obtainium": "Obtainium",
    "dev.imranr.obtainium.fdroid": "Obtainium",
    "com.google.android.packageinstaller": "a file on the device",
    "com.android.packageinstaller": "a file on the device",
    "com.miui.packageinstaller": "a file on the device",
    "com.android.shell": "a PC",
}
STORES = set(list(NAMES)[:8])
MARK = 'm=; [ "$(getprop ro.build.version.sdk)" -ge 35 ] 2>/dev/null && m="--package-source 2"; '       # Android 15 and later also keep a mark: 2 is a store
NO_PLAY = "This device has no Google Play, so no app can appear installed from it. " + errors.DO + "nothing is needed. Apps that ask for Google Play do not run on such a device."
REFUSES_FLAG = re.compile(r"Unknown option|IllegalArgumentException|SecurityException")

# The work is done by the device itself in one command, so a pulled cable cannot stop it halfway.
# eadh_install "FILES" OPTIONS installs the files as one app. eadh_again does the same for files that were on the device
# already, also when the app is too old for a new installation. eadh_source APP OPTIONS takes the files that the app has now.
SCRIPT = ('eadh_install() { l=$1; shift; s=$(pm install-create -r -t --user current "$@" 2>&1); '
          'case "$s" in *"install session ["*) ;; *) echo "$s"; return 1;; esac; s=${s##*"session ["}; s=${s%%"]"*}; n=0; '
          'for f in $l; do pm install-write $s $n.apk "${f#package:}" || { pm install-abandon $s; return 1; }; n=$((n+1)); done; '
          'if [ $n = 0 ]; then pm install-abandon $s; echo "Error: no app file was found"; return 1; fi; pm install-commit $s; }; '
          'eadh_again() { o=$(eadh_install "$@" 2>&1); c=$?; case "$o" in *DEPRECATED_SDK_VERSION*) o=$(eadh_install "$@" --bypass-low-target-sdk-block 2>&1); c=$?;; esac; echo "$o"; return $c; }; '
          'eadh_source() { l=$(pm path "$1"); shift; eadh_again "$l" "$@"; }; ')


def parse(text: str) -> dict:
    """package -> the app that installed it, or None. From: pm list packages -i"""
    return {m.group(1): None if m.group(2) == "null" else m.group(2) for m in re.finditer(r"^package:([\w.]+)\s+installer=(\S+)", text, re.M)}


def sources(sh, package: str = "") -> dict:
    return parse(sh(f"pm list packages -i {sh_quote(package) if package else ''}".strip()).out)


def source_name(installer) -> str:
    return NAMES.get(installer, installer) if installer else "no store"


def app_name(package: str) -> str:
    return rescue.ENGINE_NAMES.get(package) or screenreader.reader_name(package)


def finished(out: str) -> bool:
    """Android writes Success on a line of its own at the very end. 'Success: streamed 5 bytes' is only one step."""
    return bool(re.search(r"^Success\s*\Z", out, re.M))


def named(installer) -> str:
    """The options that name the store."""
    return (f"-i {sh_quote(installer)}" + (" $m" if installer in STORES else "")) if installer else ""


def command(package: str, installer, services=()) -> str:
    """One device command. services: accessibility services that are started again afterwards, because the app of one is replaced."""
    text = f"trap '' HUP; {SCRIPT}{MARK}eadh_source {sh_quote(package)} {named(installer)}".rstrip()
    return text + (f" && {{ {rescue.restart_command(services)}; }}" if services else "")


def answers(sh) -> bool:
    """False when the connection ended. No answer must never be taken for: the app is gone."""
    return "still here" in sh("echo still here").out


def is_builtin(sh, package: str) -> bool:
    return package in re.findall(r"^package:([\w.]+)", sh("pm list packages -s").out, re.M)


def set_source(sh, package: str, installer, name: str = "") -> tuple:
    """Make an installed app appear installed by another app; None means by no store. Returns (worked, sentence)."""
    name, now = name or app_name(package), sources(sh)
    if package not in now:
        return False, errors.tell("package not found")
    if now[package] == installer:
        return True, f"{name} already appears installed from {source_name(installer)}." if installer else f"{name} already names no store."
    if is_builtin(sh, package):
        return True, f"{name} came with the device, so other apps trust it already. It was not changed."
    if installer == PLAY and PLAY not in now:
        return False, NO_PLAY
    services = screenreader.enabled_services(sh)
    speaks = package in {s.split("/")[0] for s in services} or package == rescue.current_engine(sh)
    r = sh(command(package, installer, services if speaks else ()))
    if not answers(sh):
        return False, (f"{name}: the connection ended during the work. The device finishes this by itself, and speech comes back. {errors.DO}connect it again, press F5, "
                       "and see on the page Appear installed from Google Play whether it worked.")
    if speaks and not _started(sh, package, services):
        return False, f"{name} did not start again. {errors.DO}press F9 to bring speech back."
    after = sources(sh, package)
    if package in after and after[package] == installer:
        return True, f"{name} now appears installed from {source_name(installer)}." if installer else f"{name} does not name a store any more."
    if not finished(r.out):
        return False, f"{name}: not changed. {r.why}"
    return False, (f"{name}: not changed. The device installed it again, but did not keep the name of the store. {errors.DO}nothing more is possible from a PC on this device. "
                   "Install the app from the store itself, if it is there.")


def mark_speech(sh, package: str, report=None) -> bool:
    """For a screen reader or speech engine that came from a file: other apps shall not object to it. It never stops a setup."""
    now = sources(sh)
    if PLAY not in now or package not in now or now[package] in STORES or is_builtin(sh, package):
        return True
    ok, words = set_source(sh, package, PLAY)
    if report:
        report(words)
    return ok


def _started(sh, package: str, services: list) -> bool:
    """True when the screen reader of this app runs again. An app that only gives a voice is started by whoever speaks."""
    mine = [s for s in services if s.startswith(package + "/")]
    for attempt in range(8):
        if not mine or any(newreader.is_running(sh, s) for s in mine):
            return True
        if attempt == 3:
            rescue.restart_services(sh, services)
        time.sleep(newreader.WAIT)
    return False


# ----- while installing files --------------------------------------------------------------------------------------

class Chooser:
    """Which store the apps of one installation name. Screen readers and speech engines always appear installed from Google
    Play, because a banking app may refuse to run beside one that did not come from a store. So do the apps that belong to
    them, such as BounceBack. everything: all other apps too."""

    def __init__(self, sh, everything: bool = True, note=None):
        self.sh, self.everything, self.now, self.note = sh, everything, sources(sh), note or (lambda package: None)
        self.play = PLAY in self.now
        sdk = sh("getprop ro.build.version.sdk").out.strip()
        self.mark = ["--package-source", "2"] if sdk.isdigit() and int(sdk) >= 35 else []

    def wants(self, package: str, files: list) -> bool:
        from . import apkinfo
        return self.everything or is_speech(package) or any(apkinfo.speaks(f) for f in files)

    def options(self, package: str, wanted: bool) -> list:
        """What to try, the best first. The last one names no store: the app itself is more important."""
        if package in self.now:
            self.note(package)                                      # so that it can be taken back
        if wanted and self.play:
            return [["-i", PLAY, *self.mark], []]
        old = self.now.get(package)                                 # without this an update would forget it
        return [["-i", old], []] if old else [[]]

    def kept(self, package: str) -> bool:
        return sources(self.sh, package).get(package) == PLAY


def is_speech(package: str) -> bool:
    """True for a known app that always appears installed from Google Play: a screen reader, a speech engine, or a companion of screen readers."""
    return package in screenreader.KNOWN_READERS or package in rescue.ENGINE_NAMES or package in screenreader.COMPANIONS


# ----- the page ----------------------------------------------------------------------------------------------------

@dataclass
class App:
    package: str
    name: str
    installer: str = None
    speech: bool = False                # a screen reader, a speech engine or a companion of screen readers

    @property
    def from_play(self) -> bool:
        return self.installer == PLAY

    @property
    def about(self) -> str:
        kind = " It works together with screen readers." if self.package in screenreader.COMPANIONS else " It is a screen reader or a speech engine." if self.speech else ""
        if self.from_play:
            return f"{self.name}, {self.package}. Other apps see it as installed from Google Play.{kind}"
        return (f"{self.name}, {self.package}. " + (f"Other apps see it as installed by {source_name(self.installer)}." if self.installer else "It names no store, as apps from a file do.")
                + kind + " Enter makes it appear installed from Google Play. Its data, settings and permissions stay.")


def look(sh):
    """(the person's own apps, True when Google Play is on the device), or None when the device does not answer."""
    from . import removal
    r = sh("pm list packages -3 -i")
    mine = parse(r.out)
    if r.code or not mine:
        return None
    user = (re.search(r"^(\d+)\s*$", sh("am get-current-user").out, re.M) or ["", "0"])[1]
    names = removal.names(sh, user, sorted(mine))
    speech = {s.split("/")[0] for s in screenreader.accessibility_services(sh) if screenreader.is_reader(s)} | {e.package for e in rescue.engines(sh)}
    speech |= {s.split("/")[0] for s in screenreader.enabled_services(sh) if not screenreader.is_helper(s)}
    apps = [App(p, app_name(p) if app_name(p) != p else names.get(p, p), i, p in speech or is_speech(p)) for p, i in mine.items() if p != PLAY]
    return sorted(apps, key=lambda a: (not a.speech, a.name.lower())), PLAY in sources(sh)


def put_back(sh, apps: list, items: dict, report=None, stop=None) -> tuple:
    """The source from before, as the record of changes has it; without a record no store."""
    return set_all(sh, apps, lambda package: (items.get(("source", "", package)) or {}).get("was"), report, stop)


def set_all(sh, apps: list, installer, report=None, stop=None) -> tuple:
    """Returns (worked, sentence). What speaks now comes last, so that speech stays as long as possible.
    installer: one for all, or a function that tells it for each package."""
    speaking = {s.split("/")[0] for s in screenreader.enabled_services(sh)} | {rescue.current_engine(sh)}
    good, problems, words = 0, [], "Stopped."
    for app in sorted(apps, key=lambda a: a.package in speaking):
        if stop and stop.is_set():
            break
        ok, words = set_source(sh, app.package, installer(app.package) if callable(installer) else installer, app.name)
        good += ok
        if not ok:
            problems.append(words)
        if report:
            report(words)
    if len(apps) == 1:
        return not problems, words
    text = f"{good} of {len(apps)} apps " + ("are as before." if callable(installer) else f"appear installed from {source_name(installer)}.")
    return not problems, text + (" " + problems[0] if problems else "")
