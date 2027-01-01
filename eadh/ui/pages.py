"""The pages that are more than a list of commands."""
import ctypes
import os
import re
import subprocess
import tempfile
import webbrowser

import wx

from .. import changes, device, downloads, errors, linux, log, origin, permissions, rescue, setup_help, sideload, speech, swap, tools_install
from ..adb import Adb, find_platform_tools, looks_failed, sh_quote
from ..screenreader import (COMPANIONS, KNOWN_READERS, POWERS, SHIZUKU, SYSTEM_ONLY, Reader, accessibility_services, allow_shizuku, enabled_services,
                            is_reader, reader_name, start_shizuku)
from ..system import LINUX, either
from . import widgets as w
from .base import BasePage
from .list_view import list_view


# ----- Device and setup --------------------------------------------------------------------------------------------

class DevicePage(BasePage):
    title = "Device and setup"
    intro = "Install Android's tools, turn on debugging on the device, and connect with a cable or over Wi-Fi."

    def build(self):
        m = self.main
        self.kind = self.first = w.choice(self, self.box, "What kind of device do you have", setup_help.names(), self.saved("device_type", len(setup_help.DEVICES)))
        self.how = w.choice(self, self.box, "How do you want to connect it", setup_help.CONNECTIONS, self.saved("connection", 2))
        self.reader = w.choice(self, self.box, "Which screen reader does the device use", setup_help.reader_names(), self.saved("device_reader", len(setup_help.READERS)))
        self.steps = w.reading_box(self, self.box, "Steps to turn on debugging", 170, 1)
        for c in (self.kind, self.how, self.reader):
            c.Bind(wx.EVT_CHOICE, lambda e: self.show_steps())
        w.buttons(self, self.box, ("&Look for devices again", m.refresh_all), ("&About this device", self.about), ("Turn debugging off, when you are finished...", m.finish))
        self.pair_address = w.text(self, self.box, "Pairing address, for example 192.168.1.20:37123")
        self.pair_code = w.text(self, self.box, "Pairing code, six digits")
        w.buttons(self, self.box, ("Pa&ir", self.pair))
        self.address = w.text(self, self.box, "Connection address, for example 192.168.1.20:5555")
        w.buttons(self, self.box, ("Co&nnect", self.connect), ("Find devices on the net&work...", self.find), ("Switch this USB device to Wi-Fi", self.to_wifi), ("Disconnect network devices", self.disconnect))
        self.tools = w.reading_box(self, self.box, "Android tools on this PC", 38)
        w.buttons(self, self.box, ("Install or &update Android tools...", self.install), ("Choose tools folder...", self.choose_folder), ("Google's license terms", lambda: webbrowser.open(tools_install.LICENSE_URL)))
        self.show_steps(False)
        self.show_tools()

    def saved(self, key, count):
        value = self.main.settings[key]
        return value if 0 <= value < count else 0

    def show_steps(self, save=True):
        kind, how, reader = self.kind.GetSelection(), self.how.GetSelection(), self.reader.GetSelection()
        self.steps.SetValue(setup_help.instructions(kind, how, reader, speech.running_reader()))
        self.steps.SetInsertionPoint(0)
        if save:
            self.main.settings.update(device_type=kind, connection=how, device_reader=reader)
            self.main.settings.save()

    def show_tools(self):
        folder = self.main.adb.folder
        came = " They came with this program." if folder and folder == tools_install.built_in() else ""
        self.tools.SetValue(f"Installed in {folder}{'.' if came else ''}{came}" if self.main.adb.available else "Not installed. Press Install or update Android tools.")

    def shown(self):
        self.show_tools()

    def on_enter(self, control):
        action = {self.pair_address: self.pair, self.pair_code: self.pair, self.address: self.connect}.get(control)
        if action:
            action()
        return bool(action)

    def on_run(self):
        self.about()

    def about(self):
        if self.main.ready():
            def work(job):
                info = device.read_info(job.sh)
                if not info:
                    return False, errors.NO_ANSWER
                job.report(device.about(info))
                for line in device.advice(info):
                    job.report(line)
                battery = re.search(r"level: (\d+)", job.sh("dumpsys battery").out)
                if battery:
                    job.report(f"Battery: {battery.group(1)} percent")
                return True, device.short(info) + ". Press F6 for details."
            self.main.start_job("About this device", work, speak_start=False)

    # wireless

    def tool_ready(self):
        if not self.main.adb.available:
            self.main.tell(self.main.status_text())
        return self.main.adb.available

    @staticmethod
    def good_address(value, port_needed):
        value = value.strip().replace(" ", "")
        if not re.fullmatch(r"(\[[0-9A-Fa-f:.%\w]+\]|[\w.-]+)(:\d{1,5})?", value) or (port_needed and not re.search(r":\d+$", value)):
            return ""
        return value

    def pair(self):
        address, code = self.good_address(self.pair_address.GetValue(), True), re.sub(r"\D", "", self.pair_code.GetValue())
        if not address:
            self.main.tell("Type the pairing address with its port, for example 192.168.1.20:37123. The device shows it under Pair device with pairing code.")
            self.pair_address.SetFocus()
        elif len(code) != 6:
            self.main.tell("The pairing code has six digits.")
            self.pair_code.SetFocus()
        elif self.tool_ready():
            def work(job):
                r = self.main.adb.run(["pair", address, code], timeout=40)
                job.report(r.out)
                if r.ok and "Successfully paired" in r.out:
                    return True, "Paired. Now type the connection address from the Wireless debugging screen and press Connect. Its port is not the pairing port."
                return False, "Not paired. " + r.why

            def done(ok):
                if ok:
                    self.pair_code.SetValue("")
                    if not self.address.GetValue():
                        self.address.SetValue(address.rsplit(":", 1)[0] + ":")
                    self.address.SetFocus()
                    self.address.SetInsertionPointEnd()
            self.main.start_job("Pairing", work, done)

    def connect(self):
        address = self.good_address(self.address.GetValue(), False)
        if not address:
            self.main.tell("Type the connection address, for example 192.168.1.20:5555.")
            self.address.SetFocus()
        elif self.tool_ready():
            def work(job):
                r = self.main.adb.run(["connect", address], timeout=40)
                job.report(r.out)
                if re.search(r"^(already )?connected to", r.out.strip()):
                    return True, f"Connected to {address}. If the device asks, choose Always allow from this computer."
                return False, "Not connected. " + r.why
            self.main.start_job("Connecting", work, lambda ok: self.main.wake.set())

    def find(self):
        if not self.tool_ready():
            return

        def show(r):
            found = re.findall(r"^(\S+)\s+(_adb[\w-]*)\._tcp\.?\s+(\S+:\d+)", r.out if r else "", re.M)
            if not found:
                self.main.tell("No device was found on the network. On the device, open Wireless debugging, turn it on and keep that page open. For the first time also open Pair device with pairing code. Some routers block this search; then type the address yourself.")
                return
            words = {"_adb-tls-pairing": "ready to pair", "_adb-tls-connect": "ready to connect", "_adb": "ready to connect"}
            value = w.pick(self, "Devices on the network", [((kind, address), f"{name}, {words.get(kind, kind)}, {address}") for name, kind, address in found], self.main.say, list_label="Devices")
            if value:
                pairing = value[0] == "_adb-tls-pairing"
                field = self.pair_address if pairing else self.address
                field.SetValue(value[1])
                (self.pair_code if pairing else field).SetFocus()
        self.main.say("Searching the network")
        self.main.background(lambda: self.main.adb.run(["mdns", "services"], timeout=20), show)

    def to_wifi(self):
        if not self.main.ready():
            return

        def work(job):
            route = job.sh("ip -f inet addr show").out
            found = [a for n, a in re.findall(r"inet (?:(?!127\.))(\d[\d.]+)/\d+.*?(wlan\d|eth\d)?", route) for a in [n]]
            wlan = re.search(r"inet (\d[\d.]+)/\d+[^\n]*\bwlan\d", route) or re.search(r"inet (\d[\d.]+)/\d+[^\n]*\beth\d", route)
            address = wlan.group(1) if wlan else (found[0] if found else "")
            if not address:
                return False, "The device has no Wi-Fi address. What you can do: connect it to the same Wi-Fi network as this PC, then try again."
            r = self.main.adb.run(["tcpip", "5555"], job.serial, timeout=30)
            job.report(r.out)
            if not r.ok:
                return False, "Failed. " + r.why
            job.stop.wait(3)
            r = self.main.adb.run(["connect", f"{address}:5555"], timeout=30)
            job.report(r.out)
            if "connected to" in r.out:
                return True, f"Connected over Wi-Fi to {address}:5555. You can unplug the cable. This lasts until the device restarts."
            return False, "Wi-Fi debugging is on, but the connection failed. " + r.why
        self.main.start_job("Switching to Wi-Fi", work, lambda ok: self.main.wake.set())

    def disconnect(self):
        if self.tool_ready():
            self.main.run_steps("Disconnect network devices", [("adb", ["disconnect"])])

    # tools

    def install(self, asked=False):
        if tools_install.built_in():
            self.use_built_in()
            return
        if not asked and not self.main.ask("Google's Android platform tools (adb and fastboot, about 8 megabytes) will be downloaded from Google and installed for you only. "
                                           "Google's license terms apply. The button Google's license terms opens them.\n\nDo you accept the terms and want to install the tools now?"):
            return
        main = self.main

        def work(job):
            last = [-1]

            def progress(percent, words):
                if percent // 25 != last[0]:
                    last[0] = percent // 25
                    job.report(f"{words}, {percent} percent")
                    wx.CallAfter(main.say, f"{percent} percent")
            main.adb.stop_server()
            try:
                folder = tools_install.install(progress, job.stop)
            except tools_install.InstallError as e:
                return False, str(e)
            job.result = folder
            return True, "Android's tools are installed. " + ("" if main.devices else "Now connect your device. The steps are on this page.")

        def done(ok):
            if ok:
                main.adb.folder = self.main.settings["tools_folder"] = job.result
                main.settings.save()
                main.wake.set()
            self.show_tools()
        job = main.job if main.start_job("Installing Android tools", work, done) else None
        job = job or main.job

    def use_built_in(self):
        """Linux: the program's package brings the tools along, so there is nothing to download."""
        main, own = self.main, tools_install.built_in()
        back = main.adb.folder != own
        if back:
            main.adb.stop_server()
            main.adb.folder, main.settings["tools_folder"] = own, ""
            main.settings.save()
            main.wake.set()
        self.show_tools()
        main.tell(("The Android tools that came with this program are used again." if back else "Android's tools came with this program, so there is nothing to install.") + " A newer version of this program brings newer tools.")

    def choose_folder(self):
        with wx.DirDialog(self, either("Choose the folder that holds adb.exe", "Choose the folder that holds adb"), self.main.adb.folder) as d:
            if d.ShowModal() != wx.ID_OK:
                return
            folder = d.GetPath()
        for candidate in (folder, os.path.join(folder, "platform-tools")):
            if Adb(candidate).available:
                self.main.adb.stop_server()
                self.main.adb.folder = candidate
                self.main.settings["tools_folder"] = "" if candidate == tools_install.built_in() else candidate
                self.main.settings.save()
                self.show_tools()
                self.main.wake.set()
                self.main.say("The tools folder is set")
                return
        self.main.tell(either("There is no adb.exe in that folder.", "There is no adb in that folder.") + " What you can do: choose the folder platform-tools itself, or press the button Install or update Android tools.")


# ----- Speech rescue -----------------------------------------------------------------------------------------------

class RescuePage(BasePage):
    title = "Speech rescue"
    intro = "Bring speech back on a phone that has gone silent. F9 does it from any page."
    ABOUT = ("Use this when your phone or TV has lost speech, for example after choosing a speech engine that does not work.\n"
             "Connect the device and press F9, or the first button. The program chooses a working built-in speech engine, turns it on if it was turned off, "
             "raises a volume that is too low, starts the screen reader again and makes the device say something.\n"
             "When the device speaks but you cannot understand it, because it is much too fast, too slow, too high, too low, too quiet or too loud, press F3, or the second button. "
             "Speech rate and pitch go back to Android's own 100 percent, the speech language follows the phone, and the volume goes to the middle. Then the program asks whether you can understand the device. "
             "If not, it can also reset the settings inside your screen reader. Undo the last rescue brings the former rate, pitch and volume back.\n"
             "When speech stops, stutters, crackles or comes from one side only, press Ctrl+Shift+F, or the third button. You choose what to do: normal speech settings, normal sound settings, "
             "clear the caches of all apps, or reset the speech engine. Clearing caches deletes no personal data. Resetting the speech engine deletes its settings and downloaded voices, so the program asks again before it does that. "
             "At the end it asks whether speech and sound work, and offers a restart, because only a restart clears the memory of Android itself. "
             "One thing a PC cannot do without root is wipe the system's cache partition. Only the recovery menu of the device can, and that menu does not speak. Many newer devices do not have this partition.\n"
             "The device must already trust this PC, because a silent phone cannot read you the question Allow USB debugging. "
             "So press Prepare for a rescue today, while speech works. Android otherwise forgets this PC after 7 days without a connection.\n"
             "If the device never trusted this PC: ask the assistant on the phone, by voice, to turn on TalkBack. Or connect a USB or Bluetooth keyboard to the phone, "
             "connect the phone to this PC and unlock it. The question Allow USB debugging opens. Press Tab to move through Always allow from this computer, Cancel and Allow, "
             "Space to check the box and Enter to choose Allow. Your PC says when the phone is ready.")

    def build(self):
        self.go = self.first = w.buttons(self, self.box, ("Bring speech &back now", self.main.rescue_speech), ("&Normal speech rate, pitch and volume", self.main.normal_speech), ("&Fix speech and sound problems...", self.main.repair))[0]
        w.reading_box(self, self.box, "How this works", 130, 1, self.ABOUT)
        self.list = w.listbox(self, self.box, "Speech engines on the device", ["Not read yet"], 110)
        w.buttons(self, self.box, ("Use the selected &engine", self.use), ("Try the ne&xt engine", self.next), ("Undo the last rescue", self.undo))
        w.buttons(self, self.box, ("&Prepare for a rescue", self.prepare), ("Undo Prepare", self.unprepare), ("Open the device's speech settings", self.settings))
        self.found, self.now = [], ""

    def shown(self):
        self.device_changed()

    def device_changed(self):
        d = self.main.device
        if not (d and d.ready):
            self.fill(None)
            return
        serial = d.serial
        sh = lambda c: self.main.adb.shell(c, serial)
        self.main.background(lambda: (rescue.engines(sh), rescue.current_engine(sh)), self.fill)

    refresh = device_changed

    def fill(self, value):
        self.found, self.now = value or ([], "")
        rows = [("in use, " if e.package == self.now else "") + e.describe() for e in self.found]
        w.set_items(self.list, rows or ["No speech engines were found" if value else "No device is ready"], next((i for i, e in enumerate(self.found) if e.package == self.now), 0))

    def on_enter(self, control):
        if control is self.list:
            self.use()
        return control is self.list

    def on_run(self):
        self.main.rescue_speech()

    def use(self):
        i = self.list.GetSelection()
        if self.main.ready():
            if 0 <= i < len(self.found):
                self.main.rescue_speech(self.found[i].package)
            else:
                self.main.tell("No speech engine is selected.")

    def next(self):
        if self.main.ready():
            engine = rescue.next_engine([e for e in self.found if e.state == "ready"], self.now)
            if engine:
                self.main.rescue_speech(engine)
            else:
                self.main.rescue_speech()

    def undo(self):
        serial, saved = self.main.serial, self.main.settings["undo_speech"]
        if not self.main.ready():
            return
        if serial not in saved:
            self.main.tell("There is no rescue to undo for this device.")
            return
        if not self.main.ask("The speech engine, rate, pitch, volumes and screen reader from before the first rescue will be put back. If they did not work, the device will be silent again. Continue?"):
            return

        def work(job):
            lines = rescue.undo(job.sh, saved[serial])
            for _ok, text in lines:
                job.report(text)
            return all(ok for ok, _t in lines), lines[-1][1]

        def done(ok):
            if ok:
                saved.pop(serial, None)
                self.main.settings.save()
            self.device_changed()
        self.main.start_job("Undoing the rescue", work, done)

    def prepare(self):
        if not self.main.ready() or not self.main.ask("The device will keep trusting this PC without a time limit, so that a rescue works at any time. "
                                                      "Anyone who can use this PC together with your device could then use adb. Undo Prepare puts the limit back. Continue?"):
            return
        serial = self.main.serial

        def work(job):
            ok, text, job.result = rescue.prepare(job.sh)
            return ok, text

        def done(ok):
            if ok:
                self.main.settings["good_speech"][serial] = job.result
                self.main.settings.save()
        self.main.start_job("Prepare for a rescue", work, done)
        job = self.main.job

    def unprepare(self):
        if self.main.ready():
            self.main.settings["good_speech"].pop(self.main.serial, None)
            self.main.settings.save()
            self.main.start_job("Undo Prepare", lambda job: rescue.unprepare(job.sh))

    def settings(self):
        if self.main.ready():
            self.main.run_steps("Open the device's speech settings", [("shell", ["am start -a com.android.settings.TTS_SETTINGS"])])


# ----- Screen reader access ----------------------------------------------------------------------------------------

class ReaderPage(BasePage):
    title = "Screen reader access"
    intro = "Give any Android screen reader the access it needs, much of it normally only possible with root or Shizuku."
    ABOUT = ("Full access without root or Shizuku is the quick way: it gives your screen reader and your speech engine everything in one go. F7 does it from any page. "
             "Take back all changes, or Ctrl+Shift+Z, undoes it.\n"
             "For one app: choose it and press Turn on everything. The program gives it every permission and switch that it asks for and that Android accepts from a PC. "
             "This works with every screen reader, on phones, tablets, TVs, TV boxes and watches: the program finds them by asking the device for accessibility services.\n"
             "Rights that are given here stay after a restart. Shizuku is different: it must be started again after each restart.\n" + SYSTEM_ONLY)

    def build(self):
        self.reader, self.packages = None, []
        self.first = w.buttons(self, self.box, ("F&ull access without root or Shizuku...", self.main.full_access), ("Take &back all changes...", self.main.take_back))[0]
        self.app = w.choice(self, self.box, "Screen reader or accessibility app", ["No device is ready"])
        self.app.Bind(wx.EVT_CHOICE, lambda e: self.load())
        w.buttons(self, self.box, ("Turn on &everything", self.everything), ("Turn on everything for all screen readers", self.all_readers), ("Choose another &app...", self.other), ("&Set up a new screen reader or speech engine...", self.main.set_up))
        self.list = w.listbox(self, self.box, "What this app may do", ["Not read yet"], 190, 2)
        self.about = w.reading_box(self, self.box, "What it is for", 60, 0)
        w.buttons(self, self.box, ("Turn o&n", lambda: self.change(True)), ("Turn o&ff", lambda: self.change(False)))
        w.buttons(self, self.box, ("Start Shi&zuku", self.shizuku), ("Allow this app to use Shizuku", self.use_shizuku))
        w.reading_box(self, self.box, "About this page", 60, 0, self.ABOUT)
        self.list.Bind(wx.EVT_LISTBOX, lambda e: self.describe())

    def shown(self):
        if not self.packages:
            self.device_changed()

    def device_changed(self):
        d = self.main.device
        self.reader = None
        if not (d and d.ready):
            self.packages = []
            w.set_items(self.app, ["No device is ready"])
            w.set_items(self.list, ["Not read yet"])
            return
        serial = d.serial
        sh = lambda c: self.main.adb.shell(c, serial)
        self.main.background(lambda: (accessibility_services(sh), enabled_services(sh)), self.got_apps)

    refresh = device_changed

    def got_apps(self, value):
        services, on = value or ([], [])
        chosen, running = self.package, {s.split("/")[0] for s in on}
        packages = sorted({s.split("/")[0] for s in services}, key=lambda p: (not any(is_reader(s) for s in services if s.startswith(p + "/")), p not in running, reader_name(p).lower()))
        if chosen and chosen not in packages:
            packages.append(chosen)
        self.packages = packages
        rows = [reader_name(p) + (f", {p}" if p in KNOWN_READERS else "") + (", on now" if p in running else "") for p in packages]
        w.set_items(self.app, rows or ["This device has no accessibility apps"])
        if packages:
            self.app.SetSelection(packages.index(chosen) if chosen in packages else 0)
            self.load()

    @property
    def package(self):
        i = self.app.GetSelection()
        return self.packages[i] if 0 <= i < len(self.packages) else ""

    def load(self):
        package, serial = self.package, self.main.serial
        if not package:
            return
        reader = Reader(lambda c: self.main.adb.shell(c, serial), package)
        self.main.background(lambda: reader if reader.refresh() else None, lambda r: self.got_reader(package, r))

    def got_reader(self, package, reader):
        if package != self.package:
            return
        self.reader = reader
        w.set_items(self.list, [reader.describe(p) for p in POWERS] if reader else ["The device gave no information about this app"], max(0, self.list.GetSelection()))
        self.describe()

    def describe(self):
        i = self.list.GetSelection()
        if self.reader and i >= 0:
            p = POWERS[i]
            technical = ", ".join([*p.perms, *(f"switch {o}" for o in p.ops)])
            self.about.SetValue(p.why + (f"\nAndroid's name: {technical}" if technical else ""))

    def on_enter(self, control):
        if control is self.list:
            i = self.list.GetSelection()
            if self.reader and i >= 0:
                self.change(not self.reader.state(POWERS[i]))
        return control is self.list

    def on_run(self):
        self.everything()

    def have(self):
        if not self.main.ready():
            return False
        if not self.reader:
            self.main.tell("Choose a screen reader first. If the list is empty, install the screen reader on the Sideload apps page.")
            return False
        return True

    def change(self, on):
        i = self.list.GetSelection()
        if not self.have() or i < 0:
            return
        power, package = POWERS[i], self.package
        if not on and power.kind == "service" and not self.main.ask(f"{reader_name(package)} will stop speaking. Continue?"):
            return

        def work(job):
            reader = Reader(job.sh, package)
            reader.refresh()
            return reader.change(power, on)
        self.main.start_job(power.title, work, lambda ok: self.load(), speak_start=False)

    def switch_question(self, package):
        """None: cancel; True: this reader becomes the running one; False: leave the running one."""
        r = self.reader
        if not r or not r.services or r.state(POWERS[0]):
            return True
        others = [reader_name(s) for s in r.enabled if is_reader(s) and not s.startswith(package + "/")]
        text = f"Should {reader_name(package)} also be turned on now?" + (f" {' and '.join(others)} will be turned off, so that two screen readers do not speak at once." if others else "")
        answer = wx.MessageBox(text + "\n\nYes: turn it on. No: only give it access. Cancel: do nothing.", "Turn on everything", wx.YES_NO | wx.CANCEL | (wx.NO_DEFAULT if others else 0) | wx.ICON_QUESTION, self)
        return {wx.YES: True, wx.NO: False}.get(answer)

    def everything(self):
        if not self.have():
            return
        package = self.package
        switch = self.switch_question(package)
        if switch is not None:
            self.main.start_job(f"Turn on everything for {reader_name(package)}", lambda job: self.give(job, [package], switch), lambda ok: self.load())

    def all_readers(self):
        if not self.have():
            return
        def work(job):
            packages = sorted({s.split("/")[0] for s in accessibility_services(job.sh) if is_reader(s)})
            if not packages:
                return False, "No screen reader was found on the device. What you can do: install one on the Sideload apps page first."
            return self.give(job, packages, False)
        self.main.start_job("Turn on everything for all screen readers", work, lambda ok: self.load())

    @staticmethod
    def give(job, packages, switch):
        good, bad, refused = 0, 0, []
        for package in packages:
            if job.stop.is_set():
                break
            job.report(f"{reader_name(package)}, {package}")
            reader = Reader(job.sh, package)
            if not reader.refresh():
                job.report("The device gave no information about this app. " + errors.tell("package not found"))
                bad += 1
                continue
            results = reader.turn_on_everything(job.report, job.stop, switch)
            good, bad = good + sum(ok for ok, _t in results), bad + sum(not ok for ok, _t in results)
            refused += [t for ok, t in results if not ok]
        words = f"{good} turned on."
        if bad:
            words += f" {bad} refused by this device. " + (f"Most often: {errors.main_reason(refused)}" if refused else "The command output has the reasons.")
        return good > 0, words

    def other(self):
        def use(package):
            if package not in self.packages:
                self.packages.append(package)
                w.set_items(self.app, [s for s in self.app.GetStrings() if s != "This device has no accessibility apps"] + [reader_name(package)])
            self.app.SetSelection(self.packages.index(package))
            self.load()
        self.main.pick_app(use)

    def shizuku(self):
        if self.main.ready():
            self.main.start_job("Starting Shizuku", lambda job: start_shizuku(job.sh))

    def use_shizuku(self):
        if self.have():
            package = self.package
            self.main.start_job(f"Allowing Shizuku for {reader_name(package)}", lambda job: allow_shizuku(job.sh, package), lambda ok: self.load())


# ----- Permissions -------------------------------------------------------------------------------------------------

class PermissionPage(BasePage):
    title = "Permissions"
    intro = "Every Android permission, by category, with a plain-English explanation of each one and what this PC can do about it."

    def build(self):
        self.groups = permissions.categories()
        self.own, self.shown_now, self.reader = [], [], None
        self.app = self.first = w.text(self, self.box, "App package name", self.main.last_package)
        w.buttons(self, self.box, ("Choose &app...", lambda: self.main.pick_app(self.set_app)), ("&Read this app's permissions", self.read_app))
        self.group = w.choice(self, self.box, "Category", [t for _i, t in self.groups])
        self.filter = w.text(self, self.box, "Only permissions with these words, in the name or in the explanation")
        self.list = list_view(self, self.box, "Permissions", [("Permission", 380), ("State", 420)], 190, 3)
        self.about = w.reading_box(self, self.box, "What this permission does", 110, 2)
        w.buttons(self, self.box, ("&Explain this permission", self.on_explain), ("&Grant", lambda: self.change(True)), ("Re&voke", lambda: self.change(False)), ("&Which apps have this...", self.who),
                  ("Grant all in this list", self.grant_all), ("Copy the permission name", self.copy), ("Add this device's own permissions", self.read_own))
        self.group.Bind(wx.EVT_CHOICE, lambda e: self.fill())
        self.filter.Bind(wx.EVT_TEXT, lambda e: self.typing.StartOnce(250))
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda e: self.describe())
        self.app.Bind(wx.EVT_TEXT, lambda e: self.forget())
        self.timer = w.Timer(self, lambda: self.main.say(f"{len(self.shown_now)} permissions" if self.shown_now else "No permission fits"))
        self.typing = w.Timer(self, lambda: self.fill(True))
        self.fill()

    def shown(self):
        if not self.app.GetValue() and self.main.last_package:
            self.app.SetValue(self.main.last_package)

    def device_changed(self):
        self.own = []
        self.forget()

    def forget(self):
        if self.reader:
            self.reader = None
            self.fill()

    def set_app(self, package):
        self.app.SetValue(package)
        self.read_app()

    def row(self, p):
        """The words in the list: the name, and what is the case for the chosen app or what this PC can do."""
        if self.reader:
            r = self.reader
            if p["name"] in r.granted or (p.get("op") and r.ops.get(p["op"]) == "allow"):
                state = "granted"
            else:
                state = "not granted" if p["name"] in r.requested else "the app does not ask for it"
        else:
            state = " and ".join(permissions.HOW[h] for h in p["how"]).replace(" and This PC can", " and").replace(" and Reserved", " and reserved").replace(" and Given", " and given")
        return permissions.title(p["name"]), state[:1].upper() + state[1:]

    def fill(self, announce=False):
        group = self.groups[max(0, self.group.GetSelection())][0]
        chosen = self.current["name"] if self.current else ""
        items = list(self.own) if group == "own" else permissions.in_category(group)
        if group == "asked" and self.reader:
            known = {**{p["name"]: p for p in self.own}, **permissions.by_name()}
            items = [known.get(n) or {"name": n, "label": "", "text": "", "level": "unknown", "how": ["grant"], "cat": ""} for n in sorted(self.reader.requested)]
        self.shown_now = permissions.find(items, self.filter.GetValue())
        self.list.set_rows([self.row(p) for p in self.shown_now], next((i for i, p in enumerate(self.shown_now) if p["name"] == chosen), 0))
        self.describe()
        if announce:
            self.timer.StartOnce(400)

    @property
    def current(self):
        i = self.list.GetSelection()
        return self.shown_now[i] if 0 <= i < len(self.shown_now) else None

    def describe(self):
        """Put the explanation in the box after the list. It is not spoken: it waits there until somebody wants it."""
        text = permissions.details(self.current) if self.current else "No permission fits."
        if text != self.about.GetValue():
            self.about.SetValue(text)

    def on_explain(self):
        p = self.current
        self.main.say(f"{permissions.title(p['name'])}. {permissions.plain(p)} {' '.join(permissions.HOW[h] + '.' for h in p['how'])}" if p else "No permission is selected", True)

    def who(self):
        """Which apps on the device have the selected permission now. Choosing one of them makes it the app of this page."""
        p, serial = self.current, self.main.serial
        if not p:
            self.main.say("No permission is selected")
        elif self.main.ready():
            def show(found):
                name = permissions.title(p["name"])
                if not found:
                    self.main.tell(f"No app on this device has the permission {name} now." if found is not None else errors.NO_ANSWER)
                    return
                package = w.pick(self, f"Apps with the permission {name}", [(n, self.app_name(n)) for n in found], self.main.say, list_label=f"{len(found)} apps. OK chooses one for this page")
                if package:
                    self.set_app(package)
            self.main.say("Asking the device. This can take half a minute.")
            self.main.background(lambda: permissions.holders(lambda c: self.main.adb.shell(c, serial, 120), p), show)

    @staticmethod
    def app_name(package):
        name = {**rescue.ENGINE_NAMES, **COMPANIONS, **KNOWN_READERS}.get(package)
        return f"{name}, {package}" if name else package

    def package(self):
        value = self.app.GetValue().strip()
        if not re.fullmatch(r"[A-Za-z]\w*(\.\w+)+", value):
            self.main.tell("Choose an app first.")
            self.app.SetFocus()
            return ""
        self.main.last_package = value
        return value if self.main.ready() else ""

    def add_group(self, key, title):
        if key not in [k for k, _t in self.groups]:
            self.groups.append((key, title))
            self.group.Append(title)
        self.group.SetSelection([k for k, _t in self.groups].index(key))

    def read_app(self, focus=True):
        package = self.package()
        if not package:
            return
        serial = self.main.serial
        reader = Reader(lambda c: self.main.adb.shell(c, serial), package)

        def show(r):
            if not r:
                self.main.tell(errors.tell("package not found"))
                return
            self.reader = r
            self.add_group("asked", "Permissions the chosen app asks for")
            self.fill()
            self.main.say(f"{len(r.requested)} permissions asked for, {len(r.granted & r.requested)} granted")
            if focus:
                self.list.SetFocus()
        self.main.background(lambda: reader if reader.refresh() else None, show)

    def read_own(self):
        if self.main.ready():
            serial = self.main.serial

            def show(found):
                if not found:
                    self.main.tell("This device has no permissions of its own, or it did not list them.")
                    return
                self.own = found
                self.add_group("own", "This device's own permissions")
                self.fill()
                self.main.say(f"{len(found)} permissions")
                self.list.SetFocus()
            self.main.say("Reading")
            self.main.background(lambda: permissions.from_device(self.main.adb.shell("pm list permissions -f", serial, 120).out), show)

    def on_enter(self, control):
        if control is self.app:
            self.read_app()
            return True
        if control is self.list:
            self.change(True)
            return True
        return False

    def on_run(self):
        self.change(True)

    def apply(self, title, chosen, package, on):
        def work(job):
            good, bad, reason, refused = 0, 0, "", []
            for p in chosen:
                if job.stop.is_set():
                    break
                results = [job.sh(c) for c in permissions.commands(p, package, on)]
                failed = [r for r in results if looks_failed(r.code, r.out)]
                if len(failed) < len(results):
                    good += 1
                    job.report(f"{permissions.title(p['name'])}: " + ("granted" if on else "revoked"))
                else:
                    bad += 1
                    reason = failed[0].why
                    refused.append(f"{permissions.title(p['name'])}: refused. {reason}")
                    job.report(refused[-1])
            if len(chosen) == 1:
                return good == 1, (f"{permissions.title(chosen[0]['name'])} is " + ("granted." if on else "revoked.")) if good else "Refused. " + reason
            return good > 0, f"{good} granted, {bad} refused." + (f" Most often: {errors.main_reason(refused)}" if bad else "")
        self.main.start_job(title, work, lambda ok: self.reader and self.read_app(False), speak_start=len(chosen) > 1)

    def change(self, on):
        p, package = self.current, self.package()
        if not p or not package:
            return
        if not permissions.commands(p, package, on):
            self.main.tell("\n".join(permissions.HOW_LONG[h] for h in p["how"]))
            return
        if not on and is_reader(package + "/") and not self.main.ask(f"This takes {permissions.spoken(p['name'])} away from your screen reader. Continue?"):
            return
        self.apply(("Grant " if on else "Revoke ") + permissions.title(p["name"]), [p], package, on)

    def grant_all(self):
        package = self.package()
        if not package:
            return
        chosen = [p for p in self.shown_now if permissions.commands(p, package, True) and (not self.reader or p["name"] in self.reader.requested)]
        if not chosen:
            self.main.tell("This PC cannot grant any permission in this list to this app.")
        elif self.main.ask(f"{package} will get {len(chosen)} permissions, as far as it asks for them. Some give access to private data. Continue?"):
            self.apply(f"Grant {len(chosen)} permissions", chosen, package, True)

    def copy(self):
        if self.current:
            self.main.copy_text(self.current["name"], "The name is copied")


# ----- Sideload ----------------------------------------------------------------------------------------------------

class SideloadPage(BasePage):
    title = "Sideload apps"
    intro = "Install one app file, several, or a folder full of app files, all at once."

    def build(self):
        self.jobs, self.paths = [], []
        self.add_button, *_ = w.buttons(self, self.box, ("Add &files...", self.add_files), ("Add a fol&der...", self.add_folder), ("Do&wnload a screen reader or speech engine...", self.download))
        self.first = self.add_button
        self.deep = w.check(self, self.box, "Folders: also look in the folders inside", True)
        self.list = w.listbox(self, self.box, "Apps to install", ["The list is empty"], 170, 2)
        w.buttons(self, self.box, ("&Install all", self.on_run), ("&Remove the selected app from the list", self.remove), ("Empty the list", self.empty))
        self.options = [(flags, w.check(self, self.box, label, on)) for _key, label, flags, on in sideload.OPTIONS]
        self.play = w.check(self, self.box, "Make all apps appear installed from Google Play. Screen readers, speech engines and BounceBack always do", self.main.settings["from_play"])
        self.play.Bind(wx.EVT_CHECKBOX, lambda e: self.keep_choice())
        self.after = w.check(self, self.box, "Afterwards, offer to set up new screen readers and speech engines", True)
        self.list.Bind(wx.EVT_KEY_DOWN, self.on_key)

    def on_key(self, event):
        if event.GetKeyCode() in (wx.WXK_DELETE, wx.WXK_NUMPAD_DELETE, wx.WXK_BACK) and not event.HasAnyModifiers():
            self.remove()
        else:
            event.Skip()

    def add_files(self):
        with wx.FileDialog(self, "Choose one or more app files", "", "", sideload.WILDCARD, wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE) as d:
            if d.ShowModal() == wx.ID_OK:
                self.add(d.GetPaths())

    def add_folder(self):
        with wx.DirDialog(self, "Choose a folder with app files") as d:
            if d.ShowModal() != wx.ID_OK:
                return
            folder = d.GetPath()
        deep = self.deep.GetValue()
        self.main.say("Looking for app files")
        self.main.background(lambda: sideload.scan_folder(folder, deep), lambda found: self.add(found) if found else self.main.tell("There are no app files in that folder."))

    def keep_choice(self):
        self.main.settings["from_play"] = self.play.GetValue()
        self.main.settings.save()

    def download(self):
        """Get a file from its maker and put it in the list."""
        main = self.main
        if main.job:
            main.say(f"{main.job.title} is still running")
            return
        item = w.pick(self, "Download from the maker's releases on GitHub", [(i, i.title) for i in downloads.ITEMS], main.say, list_label="What to download")
        if not item:
            return
        watch = main.info.get("kind") == "watch"

        def work(job):
            last = [-1]

            def progress(percent, words):
                if percent // 25 != last[0]:
                    last[0] = percent // 25
                    job.report(f"{words}, {percent} percent")
                    wx.CallAfter(main.say, f"{percent} percent")
            try:
                job.result, version, checked = downloads.get(item, watch, progress, job.stop)
            except downloads.DownloadError as e:
                return False, str(e)
            return True, (f"{version or item.title} is downloaded and in the list. " + ("It is the file that GitHub describes. " if checked else "GitHub gives no checksum for this file, so only its size was checked. ")
                          + "Press Install all to put it on the device.")
        if main.start_job(f"Downloading {item.title.split(',')[0]}", work, lambda ok: ok and self.add([job.result], False)):
            job = main.job

    def add(self, paths, speak=True):
        if self.main.job:
            self.main.say(f"{self.main.job.title} is still running")
            return
        before = len(self.jobs)
        wanted = list(dict.fromkeys(self.paths + list(paths)))

        def show(jobs):
            self.paths, self.jobs = wanted, jobs or []
            self.fill(min(before, max(0, len(self.jobs) - 1)))
            bad = sum(bool(j.problem) for j in self.jobs)
            if speak or bad:
                self.main.say(f"{len(self.jobs)} apps in the list." + (f" {bad} cannot be used." if bad else ""))
            self.list.SetFocus()
        self.main.background(lambda: sideload.plan(wanted), show)

    def fill(self, select=None):
        w.set_items(self.list, [j.describe() for j in self.jobs] or ["The list is empty"], self.list.GetSelection() if select is None else select)

    def remove(self):
        i = self.list.GetSelection()
        if self.main.job:
            self.main.say("Wait until the installation has ended, or press Escape to stop it")
        elif 0 <= i < len(self.jobs):
            job = self.jobs.pop(i)
            self.paths = [p for p in self.paths if p not in job.files]
            self.fill(i)
            self.main.say(f"{job.title} removed from the list. {len(self.jobs)} left.")
        else:
            self.main.say("The list is empty")

    def empty(self):
        if not self.main.job:
            self.jobs, self.paths = [], []
            self.fill(0)
            self.main.say("The list is empty")

    def on_enter(self, control):
        return False

    def on_run(self):
        if not self.jobs:
            self.main.tell("Add app files or a folder first.")
            return
        if not self.main.ready():
            return
        if not any(not j.problem for j in self.jobs):
            self.main.tell("None of these files can be installed. Each line says why.")
            return
        flags = [f for fl, box in self.options if box.GetValue() for f in fl]
        jobs, main, everything = list(self.jobs), self.main, self.play.GetValue()
        for j in jobs:
            if not j.problem:
                j.status, j.message = "waiting", ""

        def work(job):
            before = job.recorder.apps()        # an app that was there already is not ours to remove
            job.chooser = origin.Chooser(job.raw, everything, lambda package: job.recorder.remember([("source", "", package)]))
            for n, one in enumerate(jobs, 1):
                if job.stop.is_set():
                    break
                wx.CallAfter(main.say, f"{n} of {len(jobs)}, {one.title}")
                ok = sideload.install(main.adb, job.serial, one, flags, job.stop, job.chooser)
                job.report(f"{n} of {len(jobs)}: {one.title}: {one.message}")
                if ok and one.package and before and one.package not in before:
                    job.recorder.installed(one.package)
                wx.CallAfter(self.fill)
                if not ok and not job.stop.is_set():
                    wx.CallAfter(main.say, f"{one.title} {errors.what(one.message)}")
            failed = [j.title for j in jobs if j.status == "failed"]
            words = sideload.summary(jobs, job.chooser)
            if failed:
                words += " Press F6 for each reason."
            return not failed, words

        def done(_ok):
            main.apps_cache.clear()
            for page in main.pages:
                if page.built and isinstance(page, (ReaderPage, RescuePage)):
                    page.device_changed()
            self.fill()
            stuck = [j for j in jobs if swap.clashes(j)]
            if stuck and not job.stop.is_set() and self.ask_replace(stuck):
                self.replace(jobs, stuck, flags, everything)
            else:
                self.offer(jobs)
        if main.start_job(f"Installing {len(jobs)} app{'s' if len(jobs) != 1 else ''}", work, done):
            job = main.job

    def offer(self, jobs):
        """Ask which new screen reader and speech engine to use."""
        new = {j.package: j.files for j in jobs if j.status == "installed" and j.package}
        if new and self.after.GetValue():
            self.main.set_up(new)

    def ask_replace(self, stuck):
        one = len(stuck) == 1
        return self.main.ask((f"{stuck[0].title} was" if one else f"{len(stuck)} apps were") + " not installed, because a newer version, or the same app from another maker, is on the device"
                             + (".\n\n" if one else ":\n" + "\n".join(j.title for j in stuck) + "\n\n")
                             + f"The program can remove the installed {'one' if one else 'ones'} first. That deletes {'its' if one else 'their'} data and settings and cannot be undone. If the app can save its settings to a file, do that before.\n\n"
                             "The new app gets the access that the old one had. A screen reader or speech engine that is in use is turned on again, and the device is silent for up to a minute. "
                             f"If the new app does not go in, the old one comes back, without its data.\n\nReplace {'it' if one else 'them'} now?")

    def replace(self, jobs, stuck, flags, everything):
        main = self.main

        def work(job):
            chooser = origin.Chooser(job.raw, everything, lambda package: job.recorder.remember([("source", "", package)]))
            for n, one in enumerate(stuck, 1):
                if job.stop.is_set():
                    break
                wx.CallAfter(main.say, f"{n} of {len(stuck)}, {one.title}")
                swap.swap(main.adb, job.raw, job.serial, one, flags, chooser, job.report, job.stop)
                job.report(f"{n} of {len(stuck)}: {one.title}: {one.message}")
                wx.CallAfter(self.fill)
            good = sum(j.status == "installed" for j in stuck)
            bad = [j.message for j in stuck if j.status == "failed"]
            return good == len(stuck), f"{good} of {len(stuck)} replaced. " + (errors.main_reason(bad) + " Press F6 for each reason." if bad else "")

        def done(_ok):
            for page in main.pages:
                if page.built and isinstance(page, (ReaderPage, RescuePage)):
                    page.device_changed()
            self.fill()
            self.offer(jobs)
        main.start_job(f"Replacing {len(stuck)} app{'s' if len(stuck) != 1 else ''}", work, done)


# ----- Take back changes -------------------------------------------------------------------------------------------

class ChangesPage(BasePage):
    title = "Take back changes"
    intro = "See what this program changed on the device, and take back one change or all of them to start over."
    ABOUT = ("Before this program changes something, it writes down on this PC how it was. This page compares that with the device as it is now.\n"
             "Take back all changes puts back permissions, app switches, battery and Data Saver exceptions, access to notifications and Do Not Disturb, settings, volumes, screen size, "
             "apps that were turned off, the speech engine and the screen reader. If you want, it also removes the apps that this program installed.\n"
             "Speech comes first: the screen reader that shall speak afterwards is started and checked before anything else is taken away. If it does not start, the present one stays on. "
             "At the end the program asks whether the device speaks. If not, speech rescue starts.\n"
             "While the device is connected over Wi-Fi, wireless debugging stays on. With a cable it is taken back too.\n"
             "What cannot be taken back: files and app data that were changed or deleted, restarts, updates of apps that were already there, switches such as Wi-Fi on or off, and what you or an app changed on the device itself.\n"
             "Changes made with version 1.0.1 or older, with another PC or with another program are not in the list. For those use Reset one app: it takes away every right that a PC can take away from that app. "
             "The app then asks for what it needs, as if it were new. Its data stays.\n"
             "The record belongs to this PC. If you use two PCs, take back on each of them.")

    def build(self):
        self.lines, self.found = [], {}
        self.list = self.first = w.listbox(self, self.box, "Changes on this device", ["Not read yet"], 230, 3)
        w.buttons(self, self.box, ("Take &back all changes...", self.main.take_back), ("Take back the selected &change", self.one), ("&Reset one app...", self.reset))
        w.reading_box(self, self.box, "How this works", 130, 1, self.ABOUT)

    def shown(self):
        self.device_changed()

    def device_changed(self):
        """Reading takes a moment, so it is done only while the page is in front."""
        d = self.main.device
        if self.main.current is not self:
            return
        if not (d and d.ready):
            self.fill(None)
            return
        serial = d.serial
        sh = lambda c: self.main.adb.shell(c, serial)

        def read():
            items = dict(self.main.book_of_changes.items(*changes.identify(sh, serial)))
            found = changes.pending(sh, items)
            return found, changes.rows(found, items)
        self.main.background(read, self.fill)

    refresh = device_changed

    def fill(self, value):
        self.found, self.lines = value or ({}, [])
        d = self.main.device
        nothing = "No changes by this program" if value else "The device did not answer" if d and d.ready else "No device is ready"
        w.set_items(self.list, [g.text for g in self.lines] or [nothing], self.list.GetSelection())

    def on_enter(self, control):
        if control is self.list:
            self.one()
        return control is self.list

    def on_run(self):
        self.main.take_back()

    def one(self):
        i = self.list.GetSelection()
        if not self.main.ready():
            return
        if not 0 <= i < len(self.lines):
            self.main.say("There is no change to take back")
            return
        line = self.lines[i]
        app = line.keys[0][0] == "installed"
        question = f"{changes.app_name(line.app)} will be removed from the device, with its data." if app else f"This will be put back as it was before:\n\n{line.text}"
        if self.main.ask(question + "\n\nContinue?"):
            self.main.start_take_back(self.main.serial, set(line.keys), False, app)

    def reset(self):
        def use(package):
            if not self.main.ask(f"{changes.app_name(package)} will lose every permission and switch that a PC can take away, also those that you gave it on the device yourself. "
                                 "It stays installed and keeps its data, and it asks again for what it needs. This cannot be undone with Take back all changes. Continue?"):
                return
            main, serial = self.main, self.main.serial

            def work(job):
                items = main.book_of_changes.items(*changes.identify(job.raw, serial))
                job.result = changes.reset_app(job.raw, main.book_of_changes, items, package, job.report, job.stop)
                return job.result.ok, job.result.summary

            def done(_ok):
                for page in main.pages:
                    if page.built:
                        page.device_changed()
                if job.result and job.result.speaks:
                    wx.CallLater(2500, main.ask_still_speaks)
            if main.start_job(f"Reset {changes.app_name(package)}", work, done):
                job = main.job
        self.main.pick_app(use)


# ----- Any command -------------------------------------------------------------------------------------------------

DANGER = re.compile(r"(^|\s)(rm\s+-\w*[rR]\w*|flash\S*|erase|format|wipe\S*|-w|set-device-owner|remove-user|MASTER_CLEAR\S*|update|oem|uninstall|pm\s+(?:clear|disable\S*|hide|suspend)|reset-permissions|testharness)(\s|$)")
PROGRAMS = [("shell", "device command (adb shell)"), ("adb", "adb"), ("fastboot", "fastboot"), ("scrcpy", "scrcpy"), ("etc1tool", "etc1tool"), ("hprof-conv", "hprof-conv"),
            ("sqlite3", "sqlite3"), ("aapt2", "aapt2"), ("apksigner", "apksigner"), ("zipalign", "zipalign"), ("sdkmanager", "sdkmanager"), ("avdmanager", "avdmanager"), ("emulator", "emulator")]
EXPLORE = [      # title, how to list, how to read names, how to ask for help, how to use a chosen one
    ("Services that take commands", ("shell", ["cmd -l"]), r"^\s+(\S+)$", "cmd {} help", "cmd {} "),
    ("Services that report their state", ("shell", ["dumpsys -l"]), r"^\s+(\S+)$", "dumpsys {} -h", "dumpsys {}"),
    ("Programs on the device", ("shell", ["ls /system/bin"]), r"^(\S+)$", "{} --help", "{} "),
    ("Settings: system", ("shell", ["settings list system"]), r"^([\w.]+)=", "settings get system {}", "settings put system {} "),
    ("Settings: secure", ("shell", ["settings list secure"]), r"^([\w.]+)=", "settings get secure {}", "settings put secure {} "),
    ("Settings: global", ("shell", ["settings list global"]), r"^([\w.]+)=", "settings get global {}", "settings put global {} "),
    ("Device properties", ("shell", ["getprop"]), r"^\[([^\]]+)\]", "getprop {}", "setprop {} "),
]


def split_line(line: str) -> list:
    """Split a command line the way the programs of this system do."""
    if not line.strip():
        return []
    if LINUX:
        return linux.split_line(line)
    count = ctypes.c_int()
    parse = ctypes.windll.shell32.CommandLineToArgvW
    parse.restype = ctypes.POINTER(ctypes.c_wchar_p)
    parse.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_int)]
    ctypes.windll.kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    got = parse("x " + line, ctypes.byref(count))
    try:
        return [got[i] for i in range(1, count.value)]
    finally:
        ctypes.windll.kernel32.LocalFree(got)


def read_line(line: str, program: str):
    """One typed line -> (tool, arguments). A line that starts with adb, fastboot or another program name decides for itself."""
    line = re.sub(r"^\s*(?:PS [^>]*>|[A-Za-z]:\\[^>]*>|\$|>)\s*", "", line).strip()
    m = re.match(r"^(?:\S*[\\/])?([\w-]+)(?:\.exe)?(?:\s+|$)(.*)$", line, re.S)
    names = [p for p, _t in PROGRAMS if p != "shell"]
    if m and m.group(1).lower() in names and (m.group(1).lower() != "sqlite3" or program == "sqlite3"):
        program, line = m.group(1).lower(), m.group(2)
    if program == "adb":
        line = re.sub(r"^-[de]\s+|^-s\s+\S+\s+", "", line)              # the device is chosen in the window
        m = re.match(r"^shell\s+(.+)$", line, re.S)
        if m:
            program, line = "shell", m.group(1)
            if len(line) > 1 and line[0] == line[-1] and line[0] in "\"'" and line[0] not in line[1:-1]:
                line = line[1:-1]
    return program, [line] if program == "shell" else split_line(line)


class AnyPage(BasePage):
    title = "Any command"
    intro = "Type or paste any adb, shell or fastboot command, and explore what this device's Android version offers."

    def build(self):
        self.line = self.first = w.text(self, self.box, "Commands, one on each line", "", wx.TE_MULTILINE | wx.TE_DONTWRAP)
        self.line.SetMinSize(self.FromDIP(wx.Size(-1, 80)))
        self.program = w.choice(self, self.box, "Kind of command, when a line does not start with adb or another program name", [t for _p, t in PROGRAMS])
        w.buttons(self, self.box, ("&Run", self.on_run), ("Earlier commands...", self.earlier), ("Open a device &shell window", self.shell_window))
        self.topic = w.choice(self, self.box, "Explore", [e[0] for e in EXPLORE])
        self.names = w.listbox(self, self.box, "Found on this device", ["Press Read this list"], 170, 1)
        w.buttons(self, self.box, ("Read this &list", self.explore), ("Show &help or value of the selected one", self.show_help), ("&Use it in the command box", self.use), ("adb's own help", self.adb_help), ("fastboot's own help", self.fastboot_help))
        self.read = None

    def device_changed(self):
        self.read = None
        w.set_items(self.names, ["Press Read this list"])

    def on_enter(self, control):
        if control is self.names:
            self.show_help()
            return True
        return False

    def on_run(self):
        lines = [s.strip() for s in self.line.GetValue().splitlines() if s.strip()]
        if not lines:
            self.main.tell("Type a command first.")
            self.line.SetFocus()
            return
        program = PROGRAMS[self.program.GetSelection()][0]
        steps = [read_line(s, program) for s in lines]
        if any(tool == "adb" and args == ["shell"] or tool == "shell" and not args[0] for tool, args in steps):
            self.shell_window()
            return
        if any(DANGER.search(s) for s in lines) and not self.main.ask("This can delete data or change the system for good:\n\n" + "\n".join(lines) + "\n\nRun it?"):
            return
        history = self.main.settings["history"]
        for s in lines:
            if s in history:
                history.remove(s)
            if not re.search(r"\bpair\b|passw|connect-network|--old|set-p|locksettings", s):          # secrets are not kept
                history.insert(0, s)
        del history[50:]
        self.main.run_steps(lines[0] if len(lines) == 1 else f"{len(lines)} commands", steps)

    def earlier(self):
        history = self.main.settings["history"]
        if not history:
            self.main.say("There are no earlier commands")
            return
        value = w.pick(self, "Earlier commands", [(s, s) for s in history], self.main.say, list_label="Commands")
        if value:
            self.line.SetValue(value)
            self.line.SetFocus()

    def explore(self):
        if not self.main.ready():
            return
        serial, item = self.main.serial, EXPLORE[self.topic.GetSelection()]
        tool, args = item[1]

        def show(r):
            found = sorted(set(re.findall(item[2], r.out, re.M))) if r else []
            if not found:
                self.main.tell("This device gave no list. " + (r.why if r and not r.ok else errors.NO_ANSWER if not r else errors.tell("Unknown command")))
                return
            self.read = item
            w.set_items(self.names, found)
            self.main.say(f"{len(found)} found")
            self.names.SetFocus()
        self.main.say("Reading")
        self.main.background(lambda: self.main.adb.run([tool, *args], serial), show)

    def chosen(self):
        if not self.read:
            self.main.say("Press Read this list first")
            return ""
        return self.names.GetStringSelection()

    def show_help(self):
        name = self.chosen()
        if name:
            self.main.run_steps(name, [("shell", [self.read[3].format(sh_quote(name))])])

    def use(self):
        name = self.chosen()
        if name:
            self.program.SetSelection(0)
            self.line.SetValue(self.read[4].format(sh_quote(name)))
            self.line.SetFocus()
            self.line.SetInsertionPointEnd()

    def adb_help(self):
        self.main.run_steps("adb's own help", [("adb", ["help"])])

    def fastboot_help(self):
        self.main.run_steps("fastboot's own help", [("fastboot", ["help"])])

    def shell_window(self):
        if not self.main.ready():
            return
        argv = self.main.adb.argv(["shell"], self.main.serial)
        log.info("open a shell window")
        try:
            if LINUX:
                linux.open_terminal(argv, self.main.adb.env())
            else:
                subprocess.Popen(argv, creationflags=subprocess.CREATE_NEW_CONSOLE, env=self.main.adb.env(), cwd=tempfile.gettempdir())
            self.main.say("A new window with the device's shell opens. Type exit to close it.")
        except OSError as e:
            self.main.tell(f"The window could not be opened. {errors.of_exception(e)}")
