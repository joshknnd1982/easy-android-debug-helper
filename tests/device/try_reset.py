"""Erase a virtual phone with the program's own code, on Linux. Usage: try_reset.py helper|page|test
It says at the end whether everything on the phone is really gone. Only for virtual phones: it erases what is connected."""
import pathlib
import shutil
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from eadh import changes, reset, screen  # noqa: E402
from eadh.adb import Adb, Result  # noqa: E402


class LinuxAdb(Adb):
    def exe(self, tool="adb"):
        return shutil.which(tool) or ""

    def ensure_server(self):
        subprocess.run([self.exe(), "start-server"], capture_output=True)

    def stream(self, argv, on_text, stop=None, timeout=None, private=""):
        try:
            r = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout or 60)
            return Result(r.returncode, r.stdout.decode("utf-8", "replace"), argv)
        except subprocess.TimeoutExpired:
            return Result(-1, "timed out", argv)


def main(way):
    began = time.monotonic()

    def say(text):
        print(f"{time.monotonic() - began:5.0f} s  {text}", flush=True)
    adb = LinuxAdb("")
    serial = next(d.serial for d in adb.devices() if d.ready)

    def raw(command):
        r = adb.shell(command, serial)
        say(f"$ {command[:150]}\n         {r.code}: {r.out.strip()[:300]}")
        return r

    def private(command, what):
        r = adb.shell(command, serial)
        if command == screen.READ:
            now = screen.parse(r.out)
            say(f"screen of {now.app}: " + " | ".join(i.line for i in now.items)[:700] + now.problem)
        return r
    raw("getprop ro.build.version.release; getprop ro.build.version.sdk; getprop ro.frp.pst")
    raw("echo x > /sdcard/marker.txt; settings put global eadh_marker 1")
    facts = reset.look(raw)
    say(facts)
    job = reset.Reset(adb, serial, raw, private, lambda words: "", say, threading.Event())
    if way == "page":
        job.with_helper = lambda card: "This trial leaves the helper app out."
    out = job.run(reset.TEST if way == "test" else reset.NEW, False, facts)
    say(out)
    if not out.started:
        return 1
    if not job.wait_for(True, 600):
        say("it did not come back in ten minutes")
        return 1
    for _ in range(150):
        if adb.shell("getprop sys.boot_completed", serial).out.strip() == "1":
            break
        time.sleep(2)
    left = raw("ls /sdcard/marker.txt; settings get global eadh_marker; pm list packages eadh; getprop ro.boot.bootreason").out
    gone = changes.identify(raw, serial)[1] != facts.mark and "eadh_marker" not in left and "package:" not in left and "No such file" in left
    say("RESULT: everything is gone" if gone else "RESULT: NOT erased")
    return 0 if gone else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
