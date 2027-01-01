"""The main window: one multi-page dialog, the device list and the shared command output."""
import os
import re
import threading
import time

import wx

from .. import APP_NAME, ISSUES_URL, VERSION, WELCOME, WINDOW_TITLE, apkinfo, catalog, changes, device, errors, finish, keys, linux, log, newreader, origin, paths, repair, rescue, reset, screen, screenreader, setup_help, speech, winusb
from ..adb import Adb, Result, find_platform_tools
from ..settings import Settings
from ..system import LINUX, either
from . import widgets as w
from .command_page import CommandPage

NO_DEVICE = {"devices", "connect", "pair", "disconnect", "mdns", "version", "help", "start-server", "kill-server", "keygen", "detach", "attach", "wait-for"}
FASTBOOT_FREE = {"devices", "help", "--version", "--help"}
POLL_SECONDS = 3
SHOWN_LIMIT = 1_200_000
KEPT_LIMIT = 60_000_000


class Job:
    """What a running command may use: report text, read the stop signal, talk to the device."""

    def __init__(self, main, title, serial):
        self.main, self.title, self.serial = main, title, serial
        self.stop, self.result, self.started = threading.Event(), None, time.monotonic()
        self.once, self.waits = errors.Once(), False
        self.own_words = False                  # true: what the job says at its end is right after Escape too
        self.recorder = changes.Recorder(self.raw, main.book_of_changes, serial)

    def report(self, text):
        self.main.write(errors.on_lines(self.once(text)).rstrip("\n") + "\n")

    def sh(self, command):
        """Run a device command. What it changes is remembered first, so that it can be taken back."""
        self.recorder.before(command)
        return self.raw(command)

    def raw(self, command):
        """Without remembering: for questions, and for taking back."""
        return self.main.adb.shell(command, self.serial)

    def private(self, command, what):
        """For what is on the person's screen, and for what they type. The log only says what kind of command it was."""
        return self.main.adb.shell(command, self.serial, private=what)


class MainWindow(wx.Dialog):
    def __init__(self, adb=None, settings=None, poll=True, rescue_now=False):
        super().__init__(None, title=WINDOW_TITLE, style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.MINIMIZE_BOX | wx.MAXIMIZE_BOX | wx.DIALOG_NO_PARENT)
        self.SetIcons(wx.IconBundle(str(paths.package_dir() / "assets" / "app.ico")))
        self.settings = settings or Settings()
        speech.enabled = self.settings["speak"]
        self.adb = adb or Adb(find_platform_tools(self.settings["tools_folder"]))
        self.devices, self.infos, self.serial, self.usb = [], {}, "", {"names": [], "debugging": False}
        self.last_package, self.job, self.rescue_now, self.closing = "", None, rescue_now, False
        self.chunks, self.kept, self.pending, self.lock, self.latest, self.back = [], 0, [], threading.Lock(), 0, None
        self.apps_cache, self.book_of_changes, self.erasing, self.waiting = {}, changes.Book(), None, None
        self.build()
        self.Bind(wx.EVT_CHAR_HOOK, self.on_key)
        self.Bind(wx.EVT_CLOSE, self.on_close)
        self.flush_timer = w.Timer(self, self.flush)
        self.wake, self.poll_thread = threading.Event(), None
        if poll:
            self.poll_thread = threading.Thread(target=self.poll, daemon=True, name="devices")
            self.poll_thread.start()

    # ----- building ------------------------------------------------------------------------------------------------

    def build(self):
        from .checkup_page import CheckupPage
        from .notices_page import NoticesPage
        from .origin_page import OriginPage
        from .pages import AnyPage, ChangesPage, DevicePage, PermissionPage, ReaderPage, RescuePage, SideloadPage
        from .removal_page import RemovalPage
        from .reset_page import ResetPage
        from .screen_page import ScreenPage
        outer = wx.BoxSizer(wx.VERTICAL)
        self.device_choice = w.choice(self, outer, "Device", ["No device"])
        self.device_choice.Bind(wx.EVT_CHOICE, lambda e: self.choose_device(self.device_choice.GetSelection()))
        self.status = w.reading_box(self, outer, "Status", 38, 0, "Looking for devices")
        self.book = wx.Notebook(self, style=wx.NB_MULTILINE)
        self.book.SetName("Pages")
        if LINUX:
            w.gtk.name(self.book, "Pages")
        self.pages = [kind(self.book, self) for kind in (DevicePage, RescuePage, ReaderPage, PermissionPage, SideloadPage, ChangesPage, ScreenPage, NoticesPage, CheckupPage, RemovalPage, OriginPage, ResetPage)]
        self.pages += [CommandPage(self.book, self, p) for p in catalog.PAGES]
        self.pages.append(AnyPage(self.book, self))
        self.any_page = self.pages[-1]
        for page in self.pages:
            self.book.AddPage(page, page.title)
        w.arrange_once(self.book)
        self.book.Bind(wx.EVT_NOTEBOOK_PAGE_CHANGED, self.on_page)
        outer.Add(self.book, 5, wx.EXPAND | wx.ALL, w.GAP)
        self.output = w.reading_box(self, outer, "Command output", 100, 1)
        self.output.Unbind(wx.EVT_SET_FOCUS)
        w.buttons(self, outer, ("Sto&p", self.stop), ("&Save output...", self.save_output), ("Copy ou&tput", lambda: self.copy_text(self.output.GetValue(), "The output is copied")),
                  ("Clear output", self.clear_output), ("&Find a command...", self.find), ("&Go to page...", self.go_to_page), ("&Options...", self.options),
                  ("&Help", self.help), ("Save problem report...", self.save_report), ("Close", self.Close))
        self.SetSizer(outer)
        self.SetEscapeId(wx.ID_NONE)
        size = wx.GetClientDisplayRect().GetSize()
        self.SetSize(wx.Size(min(self.FromDIP(1000), size.x), min(self.FromDIP(860), size.y)))
        self.Centre()
        self.current.open()

    @property
    def current(self):
        return self.pages[max(0, self.book.GetSelection())]

    def welcome(self):
        if LINUX:
            self.waiting = []                                   # Orca breaks off a message when a new window comes up, so messages wait for that
            self.begin = w.Timer(self, self.let_speak)
            self.begin.StartOnce(5000)
            w.gtk.start_with(self, lambda: (self.focus_page(), self.begin.StartOnce(700)))
        self.say(WELCOME)
        self.focus_page()

    def let_speak(self):
        """The window is up and was read: now the messages from the start."""
        messages, self.waiting = self.waiting or [], None
        for text, interrupt in messages:
            self.say(text, interrupt)

    def focus_page(self):
        first = self.current.first
        if first:
            first.SetFocus()

    def on_page(self, event):
        event.Skip()
        if not self.closing:
            self.current.open()

    def show_page(self, index, focus=True):
        self.book.ChangeSelection(index % len(self.pages))
        self.current.open()
        if focus:
            if not isinstance(self.current, CommandPage):       # on a command page the list itself says the page's name
                self.say(self.current.title + " page")
            self.focus_page()

    # ----- speaking and asking -------------------------------------------------------------------------------------

    def say(self, text, interrupt=False):
        if LINUX and self.waiting is not None:
            self.waiting.append((text, interrupt))
        elif LINUX:
            speech.say(text, interrupt, w.gtk.widget(self), w.gtk.notify)
        else:
            speech.say(text, interrupt, self.GetHandle())

    def tell(self, text):
        wx.MessageBox(text, APP_NAME, wx.OK | wx.ICON_INFORMATION, self)

    def ask(self, text) -> bool:
        return wx.MessageBox(text, APP_NAME, wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self) == wx.YES

    def ask_or_leave(self, text):
        """For a question whose No does something: True, False, or None for Cancel and Escape, which change nothing."""
        answer = wx.MessageBox(text, APP_NAME, wx.YES_NO | wx.CANCEL | wx.NO_DEFAULT | wx.ICON_WARNING, self)
        return {wx.YES: True, wx.NO: False}.get(answer)

    def copy_text(self, text, words):
        if wx.TheClipboard.Open():
            wx.TheClipboard.SetData(wx.TextDataObject(text))
            wx.TheClipboard.Flush()
            wx.TheClipboard.Close()
            self.say(words)
        else:
            self.say("The clipboard is in use by another program. Try again.")

    # ----- devices -------------------------------------------------------------------------------------------------

    def poll(self):
        turn = 0
        while not self.closing:
            try:
                found = self.adb.devices() if self.adb.available else []
                if self.adb.available and not any(d.ready for d in found) and turn % 4 == 0:
                    found += self.adb.fastboot_devices()
                elif not any(d.ready for d in found):
                    found += [d for d in self.devices if d.state == "bootloader"]
                usb = winusb.plugged_in() if not found else {"names": [], "debugging": False}
                if not self.closing:
                    wx.CallAfter(self.set_devices, found, usb)
            except Exception:                      # the search for devices must never end
                log.error("looking for devices failed")
            turn += 1
            if self.wake.wait(POLL_SECONDS):
                self.wake.clear()
                turn = 0

    def set_devices(self, found, usb):
        if self.closing:
            return
        first = self.status.GetValue() == "Looking for devices"
        before, self.usb = self.device, usb
        changed = [(d.serial, d.state) for d in found] != [(d.serial, d.state) for d in self.devices]
        self.devices = found
        if not any(d.serial == self.serial for d in found) or (before and not before.ready and any(d.ready for d in found)):
            best = next((d for d in found if d.ready), found[0] if found else None)
            self.serial = best.serial if best else ""
        now = self.device
        if changed or first:
            w.set_items(self.device_choice, [d.describe() for d in found] or ["No device"])
            if now:
                self.device_choice.SetSelection(found.index(now))
        text = self.status_text()
        if text != self.status.GetValue():
            self.status.SetValue(text)
            if changed or first or (not found and usb["names"]):
                self.say(text)
        if self.erasing:
            self.watch_reset()
        if (now.serial, now.state) != (before.serial, before.state) if now and before else now is not before:
            self.device_is_new()

    def device_is_new(self):
        self.apps_cache.clear()
        d = self.device
        if d and d.ready and d.serial not in self.infos:
            self.background(lambda: device.read_info(lambda c: self.adb.shell(c, d.serial)), lambda info: self.got_info(d.serial, info))
        for page in self.pages:
            if page.built:
                page.device_changed()
        if d and d.ready and self.rescue_now:
            self.rescue_now = False
            self.rescue_speech()

    def got_info(self, serial, info):
        if info:
            self.infos[serial] = info
            self.status.SetValue(self.status_text())
            self.say(device.short(info))
            for line in device.advice(info):
                self.write(line + "\n")

    def choose_device(self, index):
        if 0 <= index < len(self.devices) and self.devices[index].serial != self.serial:
            self.serial = self.devices[index].serial
            self.status.SetValue(self.status_text())
            self.device_is_new()

    @property
    def device(self):
        return next((d for d in self.devices if d.serial == self.serial), None)

    @property
    def info(self) -> dict:
        return self.infos.get(self.serial, {})

    def status_text(self):
        if not self.adb.available:
            return "Android's platform tools, which hold adb, are not installed. The Device and setup page can install them."
        d = self.device
        if d is None and self.erasing and not self.usb["names"]:
            return reset.WORKING
        if d is None:
            if self.usb["names"]:
                return f"{either('Windows', 'Linux')} sees {', '.join(self.usb['names'])}, but USB debugging is off or not allowed yet. The Device and setup page has the steps."
            return "No Android device is connected. The Device and setup page has the steps."
        if d.state == "unauthorized":
            return f"{d.name} waits for you to allow this computer. {setup_help.ALLOW_SHORT}"
        if d.state in ("offline", "authorizing", "no permissions"):
            return f"{d.describe()}. {errors.find('device offline' if d.state == 'offline' else 'device still authorizing' if d.state == 'authorizing' else 'no permissions')}"
        name = device.short(self.info) if d.ready and self.info else ""
        text = f"{name}, ready, {d.serial}." if name else d.describe() + "."
        if len(self.devices) > 1:
            text += f" {len(self.devices)} devices are connected."
        return text

    def ready(self) -> bool:
        """True when the chosen device can take commands. Otherwise the reason is told."""
        if self.device and self.device.ready:
            return True
        self.tell(self.status_text())
        return False

    # ----- running -------------------------------------------------------------------------------------------------

    def background(self, work, done):
        """A short question to the device that does not use the command output."""
        def run():
            try:
                value = work()
            except Exception:
                log.error("background work failed")
                value = None
            if not self.closing:
                wx.CallAfter(lambda: None if self.closing else done(value))
        threading.Thread(target=run, daemon=True).start()

    def start_job(self, title, work, done=None, speak_start=True) -> bool:
        """Run work(job) in the background. It returns (worked, sentence to speak)."""
        if self.job:
            self.say(f"{self.job.title} is still running. Press Escape to stop it.")
            return False
        self.job = job = Job(self, title, self.serial)
        self.flush()
        self.latest = self.output.GetLastPosition()
        self.write(f"{title}, {time.strftime('%H:%M:%S')}\n")
        if speak_start:
            self.say(title)
        self.flush_timer.Start(150)

        def run():
            try:
                ok, words = work(job)
            except Exception as e:
                log.error(f"{title} failed")
                ok, words = False, errors.of_exception(e)
            if not self.closing:
                wx.CallAfter(self.end_job, job, ok, words, done)
        threading.Thread(target=run, daemon=True, name="job").start()
        return True

    def end_job(self, job, ok, words, done):
        if self.closing:
            return
        self.job = None
        self.flush_timer.Stop()
        if job.stop.is_set() and not job.own_words:
            ok, words = False, "Stopped."
        self.write(errors.on_lines(words) + "\n\n")
        self.flush()
        if w.focused(self) is not self.output:
            self.output.SetInsertionPoint(self.latest)
        self.say(words, True)
        if done:
            done(ok)
        if self.settings["focus_output"] and self.IsActive() and w.focused(self) is not self.output:
            self.toggle_output()

    def run_steps(self, title, steps, long=False):
        """steps are (tool, arguments) as made by catalog.core.build."""
        for tool, args in steps:
            word = args[0] if args else ""
            if tool in ("adb", "shell", "fastboot") and not self.adb.available:
                self.tell(self.status_text())
                return
            if tool != "shell" and not self.adb.exe(tool):
                self.tell(errors.not_installed(tool))
                return
            if tool == "fastboot" and word not in FASTBOOT_FREE and not (self.device and self.device.state == "bootloader"):
                self.tell("Fastboot commands need a device in the bootloader, and none is chosen. What you can do: use the command Restart to the bootloader (fastboot), on the page Restart, recovery and system updates.")
                return
            needs = tool in ("shell", "scrcpy") and word != "--version" or tool == "adb" and word.split("-for")[0] + ("-for" if "-for" in word else "") not in NO_DEVICE
            waits = tool == "adb" and word in ("sideload", "reboot", "reconnect", "get-state", "get-devpath", "get-serialno")
            if needs and not (self.device and (self.device.ready or waits)):
                self.tell(self.status_text())
                return
        self.start_job(title, lambda job: self.do_steps(job, steps), lambda ok: ok and self.offer_new(steps))

    def offer_new(self, steps):
        """After one of adb's own install commands: ask which screen reader and speech engine to use, as after sideloading."""
        new = {}
        for _args, file in self.app_files(steps):
            try:
                new.setdefault(apkinfo.read_apk(file).package, []).append(file)
            except (apkinfo.NotAnApk, OSError, ValueError):
                log.info("an installed file could not be read again")
        new.pop("", None)
        if new:
            self.apps_cache.clear()
            self.set_up(new)

    def do_steps(self, job, steps):
        outs, failed = [], None
        for i, (tool, args) in enumerate(steps):
            if job.stop.is_set():
                break
            last = i == len(steps) - 1
            if failed and not (last and tool == "shell" and args[0].startswith("rm ")):
                continue
            if tool == "shell":
                job.recorder.before(args[0])
            argv = self.adb.argv(["shell", args[0]], job.serial) if tool == "shell" else self.adb.argv(args, job.serial, tool)
            result = self.adb.stream(argv, lambda text: self.show_progress(job, text), job.stop)
            outs.append(result.out)
            if not result.ok and not failed and not job.stop.is_set():
                failed = result
        if not failed and not job.stop.is_set():
            self.mark_installed(job, steps)
        return self.words_for(failed or Result(0, "".join(outs)), bool(failed))

    @staticmethod
    def app_files(steps):
        """(arguments, app file) for each of adb's own install commands."""
        return [(args, a) for tool, args in steps if tool == "adb" and args and args[0] in ("install", "install-multiple", "install-multi-package") for a in args[1:] if a.lower().endswith(".apk")]

    def mark_installed(self, job, steps):
        """A screen reader or speech engine appears installed from Google Play, whichever command installed it."""
        done = set()
        for args, file in self.app_files(steps):
            try:
                package = apkinfo.read_apk(file).package
                if package and package not in done and "-i" not in args and (origin.is_speech(package) or apkinfo.speaks(file)):
                    done.add(package)
                    job.report(origin.set_source(job.sh, package, origin.PLAY)[1])
            except (apkinfo.NotAnApk, OSError, ValueError):
                log.info("an installed file could not be read again")

    def show_progress(self, job, text):
        """What a command writes while it runs. When it waits for a device, that is said at once, with what can be done."""
        self.write(text)
        words = "" if job.waits else errors.waiting(text)
        if words:
            job.waits = True
            self.write("\n" + errors.on_lines(words) + "\n")
            wx.CallAfter(self.say, words)

    @staticmethod
    def words_for(result, failed):
        text = result.out.strip()
        lines = [s for s in text.splitlines() if s.strip()]
        if failed:
            if not text and result.code == 1 and result.argv and re.search(r"\|\s*grep\b[^|;]*$", str(result.argv[-1])):
                return True, "Nothing was found."                   # grep ends this way; it is not an error
            return False, "Failed. " + result.why
        if not lines:
            return True, "Done."
        if len(lines) <= 3 and len(text) <= 250:
            return True, "Done. " + " ".join(lines)
        return True, f"Done. {len(lines)} lines. Press F6 to read them."

    def stop(self):
        if self.job:
            self.say("Stopping")
            self.job.stop.set()
        else:
            self.say("Nothing is running")

    def write(self, text):
        """Add text to the output. Safe from every thread."""
        with self.lock:
            self.pending.append(text)
        if wx.IsMainThread() and not self.job:
            self.flush()

    def flush(self):
        with self.lock:
            text, self.pending = "".join(self.pending), []
        if not text or self.closing:
            return
        text = text.replace("\0", "")
        if self.kept < KEPT_LIMIT:
            self.chunks.append(text)
            self.kept += len(text)
        shown = text[-SHOWN_LIMIT // 2:]
        point = self.output.GetInsertionPoint()
        self.output.Freeze()
        if self.output.GetLastPosition() + len(shown) > SHOWN_LIMIT:
            keep = self.output.GetValue()[-SHOWN_LIMIT // 3:]
            self.output.SetValue("The beginning is not shown because the output is very long. Save output writes all of it.\n" + keep)
            self.latest = point = 0
        self.output.AppendText(shown)
        self.output.SetInsertionPoint(point)
        self.output.Thaw()

    # ----- output --------------------------------------------------------------------------------------------------

    def toggle_output(self):
        now = w.focused(self)
        if now is self.output:
            (self.back if self.back else self.current.first).SetFocus()
        else:
            self.back = now
            self.output.SetFocus()

    def clear_output(self):
        self.chunks, self.kept, self.latest = [], 0, 0
        self.output.SetValue("")
        self.say("The output is empty")

    def save_output(self):
        if not self.chunks:
            self.say("There is no output to save")
            return
        path = self.save_dialog("Save the command output", f"android output {time.strftime('%Y-%m-%d %H-%M')}.txt", "Text files (*.txt)|*.txt")
        if path:
            self.write_file(path, "".join(self.chunks))

    def save_dialog(self, title, name, kinds):
        with wx.FileDialog(self, title, str(paths.documents_dir()), name, kinds, wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT) as d:
            return w.name_ending(d.GetPath(), os.path.splitext(name)[1]) if d.ShowModal() == wx.ID_OK else ""

    def write_file(self, path, text):
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            self.say("Saved")
        except OSError as e:
            log.error("a file could not be saved")
            self.tell(f"The file could not be saved. {errors.of_exception(e)}")

    def save_report(self):
        path = self.save_dialog("Save a problem report", "android helper problem report.txt", "Text files (*.txt)|*.txt")
        if not path:
            return
        try:
            log.save_report(path, f"Status: {self.status_text()}\nDevice: {device.about(self.info)}\nTools: {self.adb.folder}\nPages opened: {', '.join(p.title for p in self.pages if p.built)}\n"
                                  f"Last output:\n{self.output.GetValue()[-20000:]}")
        except OSError as e:
            self.tell(f"The report could not be saved. {errors.of_exception(e)}")
            return
        self.tell(f"The report is saved as {path}\n\nRead it before you send it: it can hold names of your apps and devices. Send it with a description of the problem to\n{ISSUES_URL}")

    # ----- finding -------------------------------------------------------------------------------------------------

    def find(self):
        items = [((i, c.id), f"{c.title}, on page {p.title}") for i, p in enumerate(self.pages) if isinstance(p, CommandPage) for c in p.page.commands]
        value = w.pick(self, "Find a command", items, self.say, list_label="Commands")
        if value:
            index, wanted = value
            self.show_page(index, False)
            page = self.pages[index]
            page.show_command(next(c for c in page.page.commands if c.id == wanted))
            page.first.SetFocus()

    def go_to_page(self):
        value = w.pick(self, "Go to page", [(i, p.title) for i, p in enumerate(self.pages)], self.say, list_label="Pages", start=self.book.GetSelection())
        if value is not None:
            self.show_page(value)

    def pick_app(self, use):
        """Let the user choose an installed app; use(package) gets the answer."""
        if not self.ready():
            return
        serial, focus = self.serial, w.focused(self)

        def load(flag):
            out = self.adb.shell(f"pm list packages {flag}", serial).out
            return sorted(line[8:].strip() for line in out.splitlines() if line.startswith("package:"))

        def show(loaded):
            if not loaded or not loaded["all"]:
                self.tell("The device gave no list of apps. " + errors.NO_ANSWER)
                return
            from ..rescue import ENGINE_NAMES
            from ..screenreader import COMPANIONS, KNOWN_READERS
            names = {**ENGINE_NAMES, **COMPANIONS, **KNOWN_READERS}
            self.apps_cache[serial] = loaded
            mine, everything = ([(p, f"{names[p]}, {p}" if p in names else p) for p in loaded[k]] for k in ("mine", "all"))
            value = w.pick(self, "Choose an app", mine, self.say, list_label="Apps", start=self.last_package,
                           extra=("Show built-in apps too", False, lambda d, on: d.replace(everything if on else mine)))
            if value:
                self.last_package = value
                use(value)
            if focus:
                focus.SetFocus()

        if serial in self.apps_cache:
            show(self.apps_cache[serial])
        else:
            self.say("Reading the list of apps")
            self.background(lambda: {"mine": load("-3"), "all": load("")}, show)

    # ----- rescue --------------------------------------------------------------------------------------------------

    def rescue_speech(self, engine=""):
        if self.job:                                    # speech is more important than anything else
            self.job.stop.set()
            wx.CallLater(400, self.rescue_speech, engine)
            return
        if not self.ready():
            return
        serial = self.serial
        remembered = self.settings["good_speech"].get(serial)

        def work(job):
            result = rescue.rescue(job.sh, engine, remembered, job.report)
            job.result = result
            return result.ok, result.summary

        def done(_ok):
            result = job.result
            if result and result.undo and serial not in self.settings["undo_speech"]:
                self.settings["undo_speech"][serial] = result.undo
                self.settings.save()
            for page in self.pages:
                if page.built:
                    page.device_changed()

        if self.start_job("Speech rescue", work, done):
            job = self.job

    def normal_speech(self):
        """For speech that is too fast, too slow, too high, too low, too quiet or too loud to be understood."""
        if self.job:
            self.say(f"{self.job.title} is still running. Press Escape to stop it.")
            return
        if not self.ready():
            return
        serial = self.serial

        def work(job):
            job.result = rescue.normal_speech(job.sh, job.report)
            return job.result.ok, " ".join(text for ok, text in job.result.steps[-1:])

        def done(ok):
            result = job.result
            if result and result.undo:                      # Undo the last rescue brings the oldest values back
                kept = self.settings["undo_speech"].setdefault(serial, {})
                for key, value in result.undo.items():
                    kept.setdefault(key, value)
                self.settings.save()
            for page in self.pages:
                if page.built:
                    page.device_changed()
            services = screenreader.split_services((result.undo.get("enabled_accessibility_services") or "") if result else "")
            if ok and services:
                wx.CallLater(2500, self.ask_understand, serial, [screenreader.full_component(s) for s in services])
        if self.start_job("Normal speech", work, done):
            job = self.job

    def ask_understand(self, serial, services):
        """Only a person can tell. No goes one step further: the settings inside the screen reader itself."""
        if self.closing or self.job or self.serial != serial or self.ask("Can you understand the device now?\n\nYes: everything is well. No: there is one more step."):
            return
        reader = next((s for s in services if screenreader.is_reader(s)), services[0]).split("/")[0]
        name = screenreader.reader_name(reader)
        if not self.ask(f"{name} also has a speed, a pitch, a volume and a voice of its own. A PC cannot change them one by one, but it can reset {name} to how it was when it was new.\n\n"
                        f"This deletes all settings that you made inside {name}, such as your own gestures and labels, and cannot be undone. {name} keeps its access and is turned on again.\n\nReset {name} now?"):
            self.tell("Nothing more was changed. What you can do: on the Speech rescue page, press Try the next engine, because another voice may be easier to understand.")
            return

        def work(job):
            return newreader.fresh_reader(job.raw, reader, job.report)

        def done(ok):
            if ok:
                wx.CallLater(2500, still)

        def still():
            if not self.closing and not self.job and not self.ask("Can you understand the device now?"):
                self.tell("Then the voice itself may be the cause. What you can do: on the Speech rescue page, press Try the next engine. "
                          "Or press Open the device's speech settings, and choose another voice or language on the device.")
        self.start_job(f"Resetting {name}", work, done)

    def repair(self):
        """Caches, sound settings and the speech engine: the usual causes of speech that stops, stutters or is one-sided."""
        if self.job:
            self.say(f"{self.job.title} is still running. Press Escape to stop it.")
            return
        parts = self.ask_repair() if self.ready() else None
        if not parts:
            return
        if repair.VOICE in parts and not self.ask("Resetting the speech engine deletes its settings and the voices that were downloaded. This cannot be undone. "
                                                  "The device then needs the internet to get a voice again, and it can be silent until then.\n\nReset the speech engine?"):
            parts.discard(repair.VOICE)
            if not parts:
                self.say("Nothing was changed")
                return
        serial = self.serial

        def work(job):
            job.result = repair.repair(job.sh, parts, job.report, job.stop, job.raw)
            return job.result.ok, job.result.summary

        def done(ok):
            result = job.result
            if result and result.undo:
                kept = self.settings["undo_speech"].setdefault(serial, {})
                for key, value in result.undo.items():
                    kept.setdefault(key, value)
                self.settings.save()
            for page in self.pages:
                if page.built:
                    page.device_changed()
            if ok:
                wx.CallLater(2500, self.ask_repaired, serial)
        if self.start_job("Fixing speech and sound", work, done):
            job = self.job

    def ask_repair(self):
        """Returns the chosen parts, or None."""
        with w.Dialog(self, "Fix speech and sound problems", (640, 330)) as d:
            w.reading_box(d, d.box, "What happens", 90, 1, "Choose what to do. The screen reader and the speech engine are started again at the end, so speech stops for a moment. "
                          "Speech rate, pitch and volume can be put back with Undo the last rescue. Sound settings can be put back with Ctrl+Shift+Z.")
            boxes = [(key, w.check(d, d.box, label, on)) for key, label, on in repair.PARTS]
            d.finish(first=boxes[0][1])
            d.FindWindow(wx.ID_OK).SetLabel("Fix now")
            if d.ShowModal() != wx.ID_OK:
                return None
            parts = {key for key, box in boxes if box.GetValue()}
        if not parts:
            self.say("Nothing was chosen, so nothing was changed")
        return parts

    def ask_repaired(self, serial):
        if self.closing or self.job or self.serial != serial or self.ask("Do speech and sound work now?"):
            return
        if self.ask("A restart clears the memory of Android itself and starts its sound system again. That often helps.\n\nAfter a restart the device can be silent until it is unlocked with its PIN, pattern or password. "
                    "Only you can do that, on the device.\n\nRestart the device now?"):
            self.run_steps("Restart the device", [("adb", ["reboot"])])
        else:
            self.tell("What you can do: press F9 to bring speech back with a working speech engine. Or on the Speech rescue page, press Try the next engine. "
                      "Or press Ctrl+Shift+F again, and also choose Reset the speech engine.")

    # ----- a new screen reader or speech engine --------------------------------------------------------------------

    def set_up(self, new=None):
        """Offer to set up a screen reader and a speech engine. new holds what was just installed: {package: its files}."""
        if self.job or not self.ready():
            if self.job:
                self.say(f"{self.job.title} is still running. Press Escape to stop it.")
            return
        serial = self.serial

        def show(found):
            if not found or self.job:
                return
            if new and not found["new"]:
                return                                  # ordinary apps, or a password manager and the like: nothing to set up
            answer = self.ask_setup(found, found["new"])
            if answer:
                self.start_setup(serial, *answer)
            elif new:
                self.say("Nothing was changed. The new apps are on the device. Press F8 when you want to choose.")
        if not new:
            self.say("Looking for screen readers and speech engines")

        def work():
            found = newreader.look(lambda c: self.adb.shell(c, serial))
            found["known"] |= {p for p, files in (new or {}).items() if p in found["readers"] and any(apkinfo.is_screen_reader(f) for f in files)}
            found["new"] = {p for p in new or {} if p in found["engines"] or p in found["known"] or (p == screenreader.SHORTCUT_MENU and p in found["readers"])}
            return found
        self.background(work, show)

    def ask_setup(self, found, new):
        """Returns (reader, engine, open its app, what the volume keys start) or None."""
        keep = "Keep the present one"
        menus = [p for p in found["readers"] if p == screenreader.SHORTCUT_MENU]
        found = {**found, "readers": [p for p in found["readers"] if p not in menus]}
        fresh = new & found["known"]
        readers = sorted(found["readers"], key=lambda p: p not in fresh)
        engines = sorted(found["engines"], key=lambda p: p not in new)

        def rows(packages, name, on):
            return [keep] + [name(p) + (f", {p}" if name(p) != p else "") + (", just installed" if p in new else "") + (", in use" if p in on else "") for p in packages]
        count = lambda n, word: [f"{n} new {word}{'s' if n != 1 else ''}"] if n else []
        several, news = len(fresh) > 1 or len(new & set(engines)) > 1, " and ".join(count(len(fresh), "screen reader") + count(len(new & set(engines)), "speech engine"))
        if several:
            self.say(f"{news} are on the device. Choose which screen reader and which speech engine you want to use together.")
        with w.Dialog(self, "Which screen reader and speech engine do you want to use together?" if several else "Set up a screen reader and speech engine", (620, 380)) as d:
            w.reading_box(d, d.box, "What happens", 90, 1, (f"{news} are on the device. Choose one of each. The others stay on the device, and with F8 you can choose again at any time.\n" if several else "") + "The device gets the screen reader and speech engine that you choose here. The screen reader is turned on and gets all the access it asks for, "
                          "so you do not have to allow anything on the device. Both appear installed from Google Play when they name no store, and so does BounceBack if it is on the device, for banking apps and others that ask for it. A screen reader that is on now is turned off. If the new one does not start, the present one comes back.")
            reader = w.choice(d, d.box, "Screen reader", rows(readers, screenreader.reader_name, found["on"]), 1 if readers and readers[0] in fresh else 0)
            engine = w.choice(d, d.box, "Speech engine", rows(engines, newreader.engine_name, [found["engine"]]), 1 if engines and engines[0] in new else 0)
            volume = w.choice(d, d.box, "Holding both volume keys starts", ["The new screen reader, if you choose one above", "The same as now"] + [screenreader.reader_name(p) for p in menus], 2 if new & set(menus) else 0)
            app = w.check(d, d.box, "Open the new screen reader's app when finished", True)
            d.finish(first=reader)
            d.FindWindow(wx.ID_OK).SetLabel("Set up now")
            if d.ShowModal() != wx.ID_OK:
                return None
            r, e, v = reader.GetSelection(), engine.GetSelection(), volume.GetSelection()
            return readers[r - 1] if r else "", engines[e - 1] if e else "", app.GetValue(), ["", newreader.KEEP, *menus][v]

    def start_setup(self, serial, reader, engine, open_app, shortcut="", full=False, hidden=False):
        if not reader and not engine and shortcut in ("", newreader.KEEP):
            self.say("Nothing was changed")
            return

        def work(job):
            job.result = newreader.set_up(job.sh, reader, engine, open_app, job.report, job.stop, full, hidden, shortcut)
            return job.result.ok, job.result.summary

        def done(ok):
            result = job.result
            for page in self.pages:
                if page.built:
                    page.device_changed()
            if not result or not result.changed_speech:
                return
            kept = self.settings["undo_speech"].setdefault(serial, {})
            for key, value in result.undo.items():              # the oldest values stay; a setup adds the volume key shortcut
                kept.setdefault(key, value)
            self.settings.save()
            if ok or engine:
                wx.CallLater(2500, self.ask_heard, serial, engine, result.undo)
        if self.start_job("Giving full access" if full else "Setting up", work, done):
            job = self.job

    # ----- full access, and taking everything back -----------------------------------------------------------------

    def full_access(self):
        """One button: everything Android accepts from a PC, for the screen reader and the speech engine."""
        if self.job:
            self.say(f"{self.job.title} is still running. Press Escape to stop it.")
            return
        if not self.ready():
            return
        serial = self.serial

        def show(found):
            if self.job:
                return
            if not found or not (found["readers"] or found["engines"]):
                self.tell("No screen reader and no speech engine was found on the device. What you can do: install one on the Sideload apps page first.")
                return
            answer = self.ask_full(found)
            if answer:
                reader, engine, hidden = answer
                self.start_setup(serial, reader, engine, False, "", True, hidden)
        self.say("Looking for screen readers and speech engines")
        self.background(lambda: newreader.look(lambda c: self.adb.shell(c, serial)), show)

    def ask_full(self, found):
        """Returns (reader, engine, hidden functions) or None."""
        leave = "Leave it as it is"
        readers = sorted(found["readers"], key=lambda p: (p != found["reader"], p not in found["known"]))
        engines = sorted(found["engines"], key=lambda p: (p != found["engine"], p != rescue.GOOGLE))

        def rows(packages, name, on):
            return [leave] + [name(p) + (f", {p}" if name(p) != p else "") + (", in use" if p == on else "") for p in packages]
        with w.Dialog(self, "Full access without root or Shizuku", (640, 420)) as d:
            text = w.reading_box(d, d.box, "What happens", 150, 1, "The screen reader and the speech engine that you choose get every permission and switch that they ask for and that Android accepts from a PC. "
                          "The phone does not have to be rooted, and the Shizuku app is not needed. The access stays after a restart.\n"
                          "Both also appear installed from Google Play when they name no store, for banking apps and others that ask for it.\n"
                          "With it an app can read your screen, messages, notifications, contacts and calls. Choose only apps that you trust.\n"
                          "You can take all of it back on this PC with Ctrl+Shift+Z.\n"
                          "Two limits: Android keeps a few rights for its own apps, also when Shizuku runs. And a feature that an app's maker wrote only for Shizuku still needs Shizuku.")
            reader = w.choice(d, d.box, "Screen reader", rows(readers, screenreader.reader_name, found["reader"]), 1 if found["reader"] in readers else 0)
            engine = w.choice(d, d.box, "Speech engine", rows(engines, newreader.engine_name, found["engine"]), 1 if found["engine"] in engines else 0)
            hidden = w.check(d, d.box, "Also allow Android's hidden functions. This is for all apps on the device", True)
            d.finish(first=text)
            d.FindWindow(wx.ID_OK).SetLabel("Give full access now")
            if d.ShowModal() != wx.ID_OK:
                return None
            r, e = reader.GetSelection(), engine.GetSelection()
            return readers[r - 1] if r else "", engines[e - 1] if e else "", hidden.GetValue()

    def take_back(self):
        """Show what was changed and put it back after a question."""
        if self.job:
            self.say(f"{self.job.title} is still running. Press Escape to stop it.")
            return
        if not self.ready():
            return
        serial = self.serial
        sh = lambda c: self.adb.shell(c, serial)        # noqa: E731

        def read():
            items = dict(self.book_of_changes.items(*changes.identify(sh, serial)))
            found = changes.pending(sh, items)
            old = {k: items[k] for k in found if changes.is_speech(k)}
            return items, found, changes.speech_now(sh), changes.speech_before(sh, old) if old else None

        def show(value):
            if self.job:
                return
            if value is None:
                self.tell(errors.NO_ANSWER)
                return
            items, found, now, before = value
            if not found:
                self.tell("There is nothing to take back: this program has no record of a change on this device that is still there. "
                          "Changes made with version 1.0.1 or older were not recorded. For those, use Reset one app on the Take back changes page.")
                return
            answer = self.ask_take_back(changes.rows(found, items), now, before)
            if answer:
                self.start_take_back(serial, None, *answer)
        self.say("Reading what was changed")
        self.background(read, show)

    def ask_take_back(self, lines, now, before):
        """Returns (keep the present speech, remove apps) or None."""
        apps = [g for g in lines if g.keys[0][0] == "installed"]
        with w.Dialog(self, "Take back all changes", (640, 460)) as d:
            others = [g.text for g in lines if g not in apps]
            words = f"{len(others)} change{'s' if len(others) != 1 else ''} will be put back as before:\n" + "\n".join(others) if others else ""
            if apps:
                words += ("\n" if words else "") + "Apps that this program installed. They stay, unless you check the box below:\n" + "\n".join(changes.app_name(g.app) for g in apps)
            text = w.reading_box(d, d.box, "What will be put back", 220, 1, words)
            speech_choice = None
            if before is not None and (before.services, before.engine) != (now.services, now.engine):
                speech_choice = w.choice(d, d.box, "What should speak afterwards", [f"As it was before: {before.describe()}", f"Keep what speaks now: {now.describe()}"], 0 if before.readers else 1)
            remove = w.check(d, d.box, "Also remove the apps that this program installed, with their data", False) if apps else None
            d.finish(first=text)
            d.FindWindow(wx.ID_OK).SetLabel("Take back now")
            if d.ShowModal() != wx.ID_OK:
                return None
            return bool(speech_choice and speech_choice.GetSelection() == 1), bool(remove and remove.GetValue())

    def start_take_back(self, serial, keys_, keep_speech, remove_apps):
        """keys_: only these changes; None means all of them."""
        def work(job):
            items = self.book_of_changes.items(*changes.identify(job.raw, serial))
            job.result = changes.take_back(job.raw, self.book_of_changes, items, keys_, keep_speech, remove_apps, job.report, job.stop, ":" in serial or "_adb" in serial)
            return job.result.ok, job.result.summary

        def done(ok):
            self.apps_cache.clear()
            for page in self.pages:
                if page.built:
                    page.device_changed()
            if ok and keys_ is None and not keep_speech:
                self.settings["undo_speech"].pop(serial, None)          # that was taken back too
                self.settings["good_speech"].pop(serial, None)
                self.settings.save()
            if job.result and job.result.speaks:
                wx.CallLater(2500, self.ask_still_speaks)
        if self.start_job("Taking back changes", work, done):
            job = self.job

    def finish(self):
        """Turn debugging off. This cannot be taken back over adb, because there is no connection afterwards."""
        if self.job:
            self.say(f"{self.job.title} is still running. Press Escape to stop it.")
            return
        if not self.ready() or not self.ask(finish.QUESTION):
            return
        device_, adb = self.device, self.adb

        def work(job):
            return finish.turn_off(job.raw, lambda: [d for d in adb.devices() if d.serial == job.serial and d.ready], device_.wireless, job.stop)
        self.start_job("Turning debugging off", work, lambda ok: self.wake.set())

    def go_to_reset(self):
        self.show_page(next(i for i, p in enumerate(self.pages) if p.title == "Factory reset"))

    def forget_erased(self, serial):
        """What was remembered to bring speech back on an erased device is not true any more."""
        for key in ("undo_speech", "good_speech"):
            self.settings[key].pop(serial, None)
        self.settings.save()

    def watch_reset(self):
        """The device was told to erase itself. Say when it is back, because nobody can hear that from the device."""
        watch = self.erasing
        if self.job:
            return
        if watch.back(self.devices):
            self.erasing = None

            def show(mark):
                words = watch.words(mark)
                if words == reset.NOT_ERASED:
                    self.tell(words)
                else:
                    self.write(words + "\n")
                    self.say(words)
            self.background(lambda: changes.identify(lambda c: self.adb.shell(c, watch.serial), watch.serial)[1], show)
        elif watch.plugged(self.usb["names"]):
            self.erasing = None
            self.write(watch.SEEN + "\n")
            self.say(watch.SEEN)

    def ask_code(self, job, words):
        """Called from a job, not from the window's own thread: ask for the PIN of the device. An empty answer means no."""
        answer, ready = [], threading.Event()

        def show():
            try:
                answer.append("" if self.closing or job.stop.is_set() else self.code_dialog(words))
            finally:
                ready.set()
        wx.CallAfter(show)
        while not ready.wait(0.1):
            if self.closing:
                return ""
        return answer[0] if answer else ""

    def code_dialog(self, words):
        with w.Dialog(self, "PIN or password of the device", (520, 220)) as d:
            w.reading_box(d, d.box, "What it is for", 70, 1, words + "The device asks for its PIN or password before it goes on. Type it here. It is used once and not kept. A pattern cannot be typed. Cancel stops, and nothing is erased.")
            code = w.text(d, d.box, "PIN or password", style=wx.TE_PASSWORD)
            d.finish(first=code)
            while d.ShowModal() == wx.ID_OK:
                value = code.GetValue()
                if value and not screen.can_type(value):
                    return value
                self.say("Write the PIN or password first" if not value else "Android can type only the letters, digits and signs of an English keyboard")
                code.SetFocus()
        return ""

    def go_to_origin(self):
        self.show_page(next(i for i, p in enumerate(self.pages) if p.title == "Appear installed from Google Play"))

    def ask_still_speaks(self):
        """Only a person can hear it. No brings speech back at once."""
        if not self.closing and not self.job and self.ask_or_leave("Does the device still speak?\n\nYes: everything is well. No: speech rescue starts now and brings speech back. Cancel: nothing is changed.") is False:
            self.rescue_speech()

    def ask_heard(self, serial, engine, undo):
        """Only a person can tell whether the device speaks. No puts back the screen reader, its volume key shortcut and the engine."""
        if self.closing:
            return
        heard = self.ask_or_leave("Does the device speak now?\n\nYes: keep the new speech. No: put back the screen reader, its volume key shortcut and the speech engine from before. The new app keeps its permissions; to take them away, press Ctrl+Shift+Z or remove the app. Then you can choose another combination. Cancel: nothing is changed now.")
        if heard is None:
            return
        if heard:
            self.settings["undo_speech"].pop(serial, None)
            self.settings.save()
            return

        def work(job):
            lines = rescue.undo(job.sh, undo)
            return all(ok for ok, _text in lines), " ".join(text for _ok, text in lines)

        def done(_ok):
            if engine and self.ask(f"Some speech engines need a voice first, which you download in their own app. Open {newreader.engine_name(engine)} on the device now?"):
                self.start_job("Opening the app", lambda job: (True, "It is open on the device.") if newreader.open_app(job.sh, engine) else (False, "This engine has no app of its own to open. What you can do: open the device's speech settings on the Speech rescue page, and download a voice there."))
            elif self.ask("Do you want to choose another combination of screen reader and speech engine?"):
                self.set_up()
        self.start_job("Putting the former speech back", work, done)

    # ----- options, help, keys -------------------------------------------------------------------------------------

    def options(self):
        with w.Dialog(self, "Options", (520, 200)) as d:
            speak = w.check(d, d.box, "Speak results through my screen reader", self.settings["speak"])
            move = w.check(d, d.box, "Go to the command output when a command ends", self.settings["focus_output"])
            w.buttons(d, d.box, ("Open the folder with settings and logs", self.open_data_folder))
            d.finish(first=speak)
            if d.ShowModal() == wx.ID_OK:
                self.settings["speak"], self.settings["focus_output"] = speak.GetValue(), move.GetValue()
                speech.enabled = self.settings["speak"]
                self.settings.save()

    def open_data_folder(self):
        if LINUX:
            linux.open_folder(paths.data_dir())
        else:
            os.startfile(paths.data_dir())

    def help_text(self):
        return (f"{WINDOW_TITLE}, version {VERSION}\n\nKeys\n{keys.as_text()}\n\nPages\n" +
                "\n".join(f"{i + 1}. {p.title}. {p.page.intro if isinstance(p, CommandPage) else p.intro}" for i, p in enumerate(self.pages)) +
                f"\n\nTab moves between the controls of a page, then to the command output and the buttons at the end.\n"
                f"Questions and problems: {ISSUES_URL}\n")

    def help(self):
        with w.Reader(self, "Help", self.help_text()) as d:
            d.ShowModal()

    def say_status(self):
        text = self.status_text()
        if self.job:
            text += f" Running: {self.job.title}, {int(time.monotonic() - self.job.started)} seconds."
        self.say(text, True)

    def refresh_all(self):
        self.say("Looking for devices")
        self.apps_cache.clear()
        self.wake.set()
        self.current.refresh()

    def on_key(self, event):
        code, ctrl, shift, alt = event.GetKeyCode(), event.ControlDown(), event.ShiftDown(), event.AltDown()
        code = {wx.WXK_NUMPAD_PAGEDOWN: wx.WXK_PAGEDOWN, wx.WXK_NUMPAD_PAGEUP: wx.WXK_PAGEUP}.get(code, code)       # the same keys on the number pad
        action, focus = None, w.focused(self)
        if not alt and not ctrl and not shift:
            action = {wx.WXK_ESCAPE: self.stop, wx.WXK_F1: self.help, wx.WXK_F2: self.say_status, wx.WXK_F3: self.normal_speech, wx.WXK_F5: self.refresh_all,
                      wx.WXK_F6: self.toggle_output, wx.WXK_F7: self.full_access, wx.WXK_F8: self.set_up, wx.WXK_F9: self.rescue_speech}.get(code)
            if code in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and focus and not isinstance(focus, wx.Button) and self.current.on_enter(focus):
                return
            if code in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and isinstance(focus, wx.TextCtrl) and focus.IsMultiLine() and focus.IsEditable():
                event.Skip()
                return
        elif ctrl and not alt:
            if code in (wx.WXK_TAB, wx.WXK_PAGEDOWN, wx.WXK_PAGEUP):
                back = code == wx.WXK_PAGEUP or (code == wx.WXK_TAB and shift)
                self.show_page(self.book.GetSelection() + (-1 if back else 1))
                return
            if shift:
                action = {ord("S"): self.rescue_speech, ord("N"): self.set_up, ord("R"): self.refresh_all, ord("A"): self.full_access, ord("Z"): self.take_back, ord("V"): self.normal_speech, ord("F"): self.repair, ord("P"): self.go_to_origin, ord("D"): self.finish, ord("E"): self.go_to_reset}.get(code)
            elif ord("0") <= code <= ord("9"):
                self.show_page((code - ord("1")) % 10)
                return
            else:
                action = {ord("G"): self.go_to_page, ord("F"): self.find, ord("R"): lambda: self.current.on_run(), ord("E"): lambda: self.current.on_explain(), ord("O"): self.toggle_output,
                          ord("I"): self.say_status, ord("D"): self.device_choice.SetFocus, ord("S"): self.save_output, ord("L"): self.clear_output,
                          ord("H"): self.help, ord("Q"): self.Close}.get(code)
        if action:
            action()
        elif not w.typed(event, focus):
            event.Skip()

    # ----- closing -------------------------------------------------------------------------------------------------

    def on_close(self, event):
        if self.job and event.CanVeto() and not self.ask(f"{self.job.title} is still running. Stop it and close the program?"):
            event.Veto()
            return
        self.closing = True
        if self.job:
            self.job.stop.set()
        self.flush_timer.Stop()
        self.wake.set()
        self.settings.save()
        self.Hide()
        if self.poll_thread:
            self.poll_thread.join(3)
        self.adb.stop_server()
        self.Destroy()
        wx.CallAfter(wx.GetApp().ExitMainLoop)
