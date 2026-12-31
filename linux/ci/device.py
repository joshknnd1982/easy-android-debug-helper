"""The installed program with a real Android: Google's emulator, which emulator.sh has started. device.py PROGRAM ADB FOLDER

It finds the device, reads from it, reads and uses its screen, installs an app, gives it a permission, takes everything back, opens a shell
window and removes the app. Nothing is erased. The device is asked over adb whether it is true."""
import glob
import os
import shutil
import subprocess
import sys
import time

import desk
import used
from used import find, here, key, message, page, press_button, rows_of, said, text_of, titles, window_after

program, adb, apps = sys.argv[1:4]
SERIAL, APP = "emulator-5554", "org.example.eadhtest"
folder, r = desk.fresh_folder("device"), desk.Report()
desk.accessible()
os.makedirs(folder + "/home/.android")                      # the emulator knows this key already, as a phone that was asked before
for file in glob.glob(os.path.expanduser("~/.android/adbkey*")):
    shutil.copy(file, folder + "/home/.android/")
shutil.copytree(folder + "/home/.android", folder + "/second/home/.android")
shutil.copy(apps + "/small test app.apk", folder + "/small test app.apk")


def sh(command):
    return subprocess.run([adb, "-s", SERIAL, "shell", command], capture_output=True, text=True, timeout=60).stdout.strip()


def go(number_key, title):
    key(number_key, pause=1)
    r.check(f"page {title}", page() == title, page())


def line(command, words="Done", seconds=40):
    """A command on the page Any command."""
    key("ctrl+1", "ctrl+Prior", pause=0.7)
    key("ctrl+a")
    desk.write(command)
    return said(lambda: key("ctrl+r"), words, seconds)


p = used.start(folder, r, program)
r.check("it finds the emulator", desk.wait(lambda: SERIAL in text_of("Status") and "ready" in text_of("Status"), 60), text_of("Status"))
r.check("and says so", desk.wait(lambda: any("Android 14" in s for s in p.said()), 20), p.said())
print("        Status:", text_of("Status"))
ok, new = said(lambda: key("alt+a"), "Press F6 for details", 30)
r.check("About this device", ok, new)
print("        " + text_of("Command output").replace("\n", "\n        "))

ok, new = line("getprop ro.build.version.release")
r.check("a device command: the version of Android", ok and "Done. 14" in " ".join(new), new)
ok, new = line("adb shell pm list packages")
r.check("a long answer", ok and "Press F6 to read them" in " ".join(new), new)
ok, new = line("wm nosuchthing", "Failed|Done")
r.check("a wrong command is explained", ok, new)

go("ctrl+7", "Device screen")
ok, new = said(lambda: key("space"), r"\d+ items|Failed|not", 60)
r.check("the device's screen is read", ok and "items" in " ".join(new), new)
time.sleep(1)
r.check("the focus is in the list of what is on the screen", here()[0] == "On the screen", here())
before = rows_of("On the screen")[1]
print("        on the screen:", before)
ok, new = said(lambda: key("alt+m"), r"\d+ items|has changed", 60)
r.check("Home", ok, new)
sh("am start -a android.settings.SETTINGS")
time.sleep(4)
said(lambda: key("F5"), r"\d+ items", 60)
time.sleep(1)
settings = [x[0] for x in rows_of("On the screen")[1]]
print("        the settings:", settings)
r.check("F5 reads the new screen", settings and settings != [x[0] for x in before], settings[:3])
target = next((s for s in settings if s.lower().startswith(("network", "connected", "apps", "battery"))), "")
if r.check("there is something to tap", target):
    find("On the screen", used.LISTS).grab_focus()
    desk.write(target[:7].lower())
    time.sleep(1.2)
    r.check("letters find it in the list", target.lower().startswith(text_of("The selected item").lower()[:5]) or target.split(",")[0].lower() in text_of("The selected item").lower(), text_of("The selected item"))
    print("        before Enter:", here(), desk.active_title())
    ok, new = said(lambda: key("Return"), r"\d+ items|has changed|can be read now", 60)
    print("        after Enter:", new, here(), desk.active_title(), p.printed()[-600:])
    r.check(f"Enter taps {target!r}", "Tap" in " ".join(new), new)
    for _ in range(4):                                      # the emulator can be between two screens; the program then says that nothing can be read, and to read again
        if "can be read now" not in " ".join(new):
            break
        r.note("the screen was not ready", new[-1:])
        time.sleep(3)
        ok, new = said(lambda: press_button("Read the screen"), r"\d+ items|can be read now", 60)
    time.sleep(1)
    after = [x[0] for x in rows_of("On the screen")[1]]
    r.check("the device has another screen now", ok and len(after) > 1 and after != settings, after[:6])
ok, new = said(lambda: key("alt+b"), r"\d+ items|has changed", 60)
r.check("Back", ok, new)

go("ctrl+5", "Sideload apps")
r.check("the window for files", window_after(lambda: press_button("Add files..."), "Choose one or more app files"), desk.active_title())
desk.write(folder + "/small test app.apk")
time.sleep(1)
ok, new = said(lambda: key("Return"), "apps in the list", 20)
r.check("the app file is in the list", ok and "1 apps in the list" in " ".join(new), (new, rows_of("Apps to install")))
ok, new = said(lambda: press_button("Install all"), "installed", 90)
r.check("Install all", ok and "1 of 1 installed" in " ".join(new), new)
r.check("the device has the app", APP in sh("pm list packages " + APP), sh("pm list packages " + APP))
r.check("it appears installed from Google Play", "com.android.vending" in sh("pm list packages -i " + APP), sh("pm list packages -i " + APP))
time.sleep(4)
if len(titles()) > 1:
    r.note("a window came up", (titles(), message()))
    key("Escape", pause=1)

go("ctrl+4", "Permissions")
key("ctrl+a")
desk.write(APP)
ok, new = said(lambda: key("Return"), r"permission", 20)
r.check("Enter in the field reads the app", ok, new)
desk.wait(lambda: rows_of("Permissions")[2] == 1, 15)
r.check("the permission of the app", rows_of("Permissions")[1:] == ([["Read contacts", "Not granted"]], 1), rows_of("Permissions"))
find("Permissions", used.LISTS).grab_focus()
key("Return")
time.sleep(4)
r.check("Enter in the list gives it", desk.wait(lambda: rows_of("Permissions")[1] == [["Read contacts", "Granted"]], 15), (rows_of("Permissions"), p.said()[-3:]))
r.check("the device says so too", "READ_CONTACTS: granted=true" in sh("dumpsys package " + APP), [x.strip() for x in sh("dumpsys package " + APP).splitlines() if "READ_CONTACTS" in x])

go("ctrl+6", "Take back changes")
desk.wait(lambda: rows_of("Changes")[2] > 1 or any("Read contacts" in str(x) for x in rows_of("Changes on this device")[1]), 15)
print("        ", [(used.atspi.name(n), used.atspi.rows(n)[1]) for n in used.atspi.walk(used.main_window()) if used.atspi.role(n) in used.LISTS])
r.check("Ctrl+Shift+Z asks", desk.wait(lambda: desk.active_title() == "Take back all changes", 1) or window_after(lambda: key("ctrl+shift+z"), "Take back all changes", 40), (desk.active_title(), message()))
print("        focus:", here())
buttons = [n for w in used.atspi.windows(used.app) if used.atspi.name(w) != desk.TITLE for n in used.atspi.walk(w) if used.atspi.role(n) in used.ROLES["button"]]
for _ in range(8):
    if here()[0] == "Take back now":
        break
    key("Tab", pause=0.2)
r.check("its button is reached with Tab", here()[0] == "Take back now", (here(), [used.atspi.name(b) for b in buttons]))
ok, new = said(lambda: key("Return"), "taken back", 90)
r.check("everything is taken back", ok, new)
r.check("the device says so too", "READ_CONTACTS: granted=true" not in sh("dumpsys package " + APP))
r.check("the app is still there", APP in sh("pm list packages " + APP))
time.sleep(4)
while len(titles()) > 1:
    r.note("a question", message())
    key("alt+y" if "speak" in message() else "Escape", pause=1.5)

line("getprop ro.product.model")
time.sleep(1)
before = desk.run("xdotool", "search", "--onlyvisible", "--name", ".", check=False).split()
ok, new = said(lambda: press_button("Open a device shell window"), "A new window with the device's shell opens")
r.check("a shell window", ok, new)
r.check("a terminal comes up", desk.wait(lambda: desk.active_title() not in ("", desk.TITLE), 15), desk.active_title())
time.sleep(3)
print("        the terminal:", desk.active_title())
desk.write("echo typed-$((40+2)) > /data/local/tmp/eadh.txt")
key("Return", pause=2)
r.check("what is typed there runs on the device", sh("cat /data/local/tmp/eadh.txt") == "typed-42", sh("cat /data/local/tmp/eadh.txt"))
desk.write("rm /data/local/tmp/eadh.txt; exit")
key("Return", pause=2)
r.check("exit closes it", desk.wait(lambda: desk.active_title() == desk.TITLE, 10), desk.active_title())

ok, new = line("scrcpy --no-audio --render-driver=software", "Failed|Done|Stopped", 2)
r.check("scrcpy shows the device in a window", desk.wait(lambda: SERIAL in (names := desk.run("xdotool", "search", "--name", "", "getwindowname", "%@", check=False)) or "sdk" in names.lower() or "Android SDK" in names, 25),
        text_of("Command output")[-900:])
desk.run("xdotool", "search", "--name", desk.TITLE, "windowactivate", check=False)
time.sleep(1.5)
ok, new = said(lambda: key("Escape"), "Stopped|Nothing is running", 15)
r.check("Escape stops it", ok, new)

go("ctrl+0", "Uninstall apps")
desk.wait(lambda: rows_of("Apps")[2] > 0 and rows_of("Apps")[1][0][0] != "The apps are being read", 40)
print("        first list:", rows_of("Apps"))
find("Only apps with these words", used.TEXTS).grab_focus()
key("shift+Tab")
for _ in range(8):
    if any(APP in str(x) for x in rows_of("Apps")[1]):
        break
    key("Down", pause=0.8)
r.check("the app is in one of the lists", any(APP in str(x) for x in rows_of("Apps")[1]), rows_of("Apps"))
find("Apps", used.LISTS).grab_focus()
time.sleep(0.5)
desk.write(APP[:9])
time.sleep(1.2)
key("space", pause=1)
marked = [x for x in rows_of("Apps")[1] if APP in str(x)]
r.check("Space marks it", marked and "marked" in marked[0], marked)
press_button("Uninstall...")
time.sleep(2)
print("        the question:", titles(), message()[:600])
r.check("it asks first", APP in sh("pm list packages " + APP) and len(titles()) > 1, titles())
r.check("No is the default answer", here()[0] == "No", here())
ok, new = said(lambda: key("y"), "removed|uninstalled|Uninstalled|gone", 90)
r.check("the app is removed", desk.wait(lambda: APP not in sh("pm list packages " + APP), 20), (new, sh("pm list packages " + APP)))

r.note("everything it said", "\n        ".join(p.said()))
key("ctrl+q")
r.check("it closes", desk.wait(lambda: p.process.poll() is not None, 15))
bad = [x for x in p.log().splitlines() if "UNCAUGHT" in x or " ERROR " in x]
r.check("no error in its log", not bad, bad)

print("--- the second entry of the menu: Android speech rescue")
p = used.start(folder + "/second", r, program, "--rescue-speech")
r.check("the rescue starts without a key", desk.wait(lambda: any("Speech rescue" in s for s in p.said()), 60), p.said())
time.sleep(20)
ok, new = said(lambda: key("F2"), "emulator")
r.check("and comes to its end", ok and "Running" not in " ".join(new), new)
print("        it said:", p.said())
print("        " + text_of("Command output").replace("\n", "\n        "))
print("        the device's speech engine now:", sh("settings get secure tts_default_synth"))
key("ctrl+q")
r.check("it closes", desk.wait(lambda: p.process.poll() is not None, 15))
bad = [x for x in p.log().splitlines() if "UNCAUGHT" in x or " ERROR " in x]
r.check("no error in its log", not bad, bad)
r.end()
