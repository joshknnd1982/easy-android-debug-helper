"""Replace an app that Android does not let us update: a newer version is on the device, or one that another maker signed.

The old app must be removed first, and its data goes with it. All of that happens in one command on the device, so a pulled
cable cannot leave it halfway: the old app is copied, removed, the new one goes in, and if it does not, the old one comes
back. Afterwards the app gets the access that the old one had. If it was the screen reader or speech engine, it is on again.
"""
import re
import tempfile
import time
import zipfile

from . import apkinfo, errors, log, newreader, origin, rescue, screenreader, sideload
from .adb import looks_failed, sh_quote

FOLDER = "/data/local/tmp/eadh_swap"
CLASH = re.compile(r"INSTALL_FAILED_(?:VERSION_DOWNGRADE|UPDATE_INCOMPATIBLE|SHARED_USER_INCOMPATIBLE)|signatures do not match")
OLD_IS_BACK, NOTHING_LEFT = "eadh: the old app is back", "eadh: the old app is not back"

# eadh_swap APP "-i STORE OF THE OLD ONE" OPTIONS FOR THE NEW ONE
SCRIPT = ('eadh_swap() { p=$1; was=$2; shift 2; d=' + FOLDER + '; rm -rf $d/old; mkdir -p $d/old; n=0; '
          'for f in $(pm path "$p"); do cp "${f#package:}" $d/old/$n.apk || { rm -rf $d; echo "Error: not enough space for a copy of the old app"; return 1; }; n=$((n+1)); done; '
          'if [ $n = 0 ]; then rm -rf $d; echo "Error: the old app was not found"; return 1; fi; '
          'o=$(pm uninstall "$p" 2>&1); case "$o" in *Success*) ;; *) rm -rf $d; echo "$o"; return 1;; esac; '
          'o=$(eadh_install "$(ls $d/new/*.apk)" "$@" 2>&1); c=$?; echo "$o"; if [ $c = 0 ]; then rm -rf $d; return 0; fi; '
          'if eadh_again "$(ls $d/old/*.apk)" $was >/dev/null; then rm -rf $d; echo "' + OLD_IS_BACK + '"; else echo "' + NOTHING_LEFT + '"; fi; return 1; }; ')


def clashes(job) -> bool:
    """True when this app was refused only because of the one that is on the device."""
    return job.status == "failed" and bool(job.package) and bool(CLASH.search(job.message))


def command(package: str, was, options: list, saved: dict, services: list) -> str:
    """saved and services: settings in which this app has a part. Android empties them with the old app, so they are written again."""
    settings = "".join(f"settings put secure {key} {sh_quote(value)}; " for key, value in saved.items() if value and package in re.split(r"[:/]", value))
    after = settings + (rescue.restart_command(services) + "; " if services else "")
    return (f"trap '' HUP; {origin.SCRIPT}{origin.MARK}{SCRIPT}eadh_swap {sh_quote(package)} {sh_quote(origin.named(was).replace(' $m', ''))} {' '.join(options)}".rstrip()
            + f"; r=$?; {after}[ $r = 0 ]")


def swap(adb, sh, serial: str, job, flags: list, chooser, report=None, stop=None) -> bool:
    """Remove the installed app and install the one of this job. Sets job.status and job.message. sh does not record: the
    access of the app is the same afterwards, and the old app itself cannot be brought back later."""
    tell, package = report or (lambda text: None), job.package
    name = origin.app_name(package)

    def failed(words: str) -> bool:
        job.status, job.message = "failed", "failed: " + words
        return False
    app = screenreader.Reader(sh, package)
    if not app.refresh():
        return failed(errors.tell("package not found"))
    if origin.is_builtin(sh, package):
        return failed(f"{name} came with the device, so it cannot be removed for good. {errors.DO}keep the version that is there, or get one that is newer and from the same maker.")
    kept, services = newreader.access(app), app.enabled
    speaking = any(s.startswith(package + "/") for s in services) or rescue.current_engine(sh) == package
    saved = {k: v for k, v in rescue.read_settings(sh, ("tts_default_synth", "accessibility_shortcut_target_service")).items() if v}
    try:
        with tempfile.TemporaryDirectory(prefix="eadh-") as temp:
            files, extra, _package = sideload.prepare(adb, serial, job, temp)
            tell(f"Copying {name} to the device")
            sh(f"rm -rf {FOLDER}; mkdir -p {FOLDER}/new")
            for i, file in enumerate(files):
                r = adb.stream(adb.argv(["push", file, f"{FOLDER}/new/{i}.apk"], serial), None, stop, 1800)
                if looks_failed(r.code, r.out) or (stop and stop.is_set()):
                    sh(f"rm -rf {FOLDER}")
                    if stop and stop.is_set():
                        job.status, job.message = "stopped", "stopped. Nothing was removed"
                        return False
                    return failed(f"Nothing was removed. {r.why}")
            wanted = chooser.wants(package, files)
            options = chooser.options(package, wanted)[0]
            tell(f"Replacing {name}" + (". The device can be silent for a minute" if speaking else ""))
            r = sh(command(package, chooser.now.get(package), [sh_quote(o) for o in (*flags, *options)], saved, services if speaking else []))
            if not origin.answers(sh):
                return failed(f"The connection ended while {name} was replaced. The device finishes this by itself, and speech comes back. {errors.DO}connect it again and press F5. "
                              "If it is a screen reader or speech engine, press F7 to give it its access again.")
            there = package in origin.sources(sh, package)
            good = there and OLD_IS_BACK not in r.out and NOTHING_LEFT not in r.out and bool(re.search(r"^Success\s*$", r.out, re.M))
            if there:
                newreader.give_back(sh, app, kept)
            if speaking:
                tell(_speak_again(sh, app, services))
            if not there:
                return failed(f"The new app did not go in, and the old one is gone too. A copy of it is on the device in {FOLDER}/old. {sideload.reason(r.out)}")
            if not good:
                return failed(("The old app is on the device again, but without its data. " if OLD_IS_BACK in r.out else "The old app was not removed. ") + sideload.reason(r.out))
            problem = sideload.copy_extra(adb, serial, job, package, extra, stop)
            sideload.finish(job, chooser, wanted, ". The old one was removed, and the new one has its access")
            job.message += ". " + problem if problem else ""
            return True
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, NotImplementedError, apkinfo.NotAnApk) as e:
        log.error(f"replacing {job.title} failed")
        return failed(str(e) if isinstance(e, (ValueError, apkinfo.NotAnApk)) else errors.of_exception(e))


def _speak_again(sh, app, services: list) -> str:
    """The replaced app was speaking. It must speak again, or another screen reader must."""
    mine = [s for s in services if s.startswith(app.package + "/")]
    if not mine:
        rescue.make_it_speak(sh)
        return f"{newreader.engine_name(app.package)} is the speech engine again."
    now = [s for s in mine if s in app.services] or app.services[:1]             # the new version may name its service differently
    wanted = [s for s in services if s not in mine] + now
    if now and set(screenreader.enabled_services(sh)) != set(wanted):
        rescue.restart_services(sh, wanted)
    for attempt in range(8):
        if now and newreader.is_running(sh, now[0]):
            rescue.make_it_speak(sh)
            return f"{app_name(app)} is on again."
        if attempt == 3 and now:
            rescue.restart_services(sh, wanted)
        time.sleep(newreader.WAIT)
    other = rescue.reader_to_start(sh)
    if not other or other in mine or other in now:
        return f"{app_name(app)} did not start again. {errors.DO}press F9 to bring speech back."
    rescue.restart_services(sh, [*(s for s in services if s not in mine and s != other), other])
    rescue.make_it_speak(sh)
    return f"{app_name(app)} did not start again, so {screenreader.reader_name(other)} was turned on."


def app_name(app) -> str:
    return screenreader.reader_name(app.package)
