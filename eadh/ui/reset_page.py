"""The Factory reset page: one button, one question, and the PC does the rest."""
import time
import webbrowser

import wx

from .. import checkup, errors, paths, reset, setup_help
from . import widgets as w
from .base import BasePage

FIND_HUB = "https://www.google.com/android/find"
OTHER = "Nothing was erased, because the device of the question is not the chosen one any more. " + errors.DO + "choose the device in the list Device, and try again."


class ResetPage(BasePage):
    title = "Factory reset"
    intro = "Erase everything on the device from this PC, over USB or Wi-Fi, so that it is like new. This cannot be undone."
    HOW = ("Press Factory reset now and answer one question. The PC does the rest, and you do not have to touch the device.\n"
           "The program puts a tiny helper app on the device, which Android then allows to erase it. When a device does not accept that, the program opens the erase page in the device's own settings and presses its buttons. Only then it may ask you for the PIN of the device.\n"
           "What is deleted: all apps, accounts, messages, contacts, pictures, music and settings. A memory card is erased only when you check the box. An eSIM usually stays.\n"
           "What you should do first: copy pictures and other files to this PC with the page Files and storage, and make sure that you know the Google account on the device and its password. "
           "If you want to sell the device or give it away, first remove the account in its settings, usually under Passwords and accounts. Otherwise Android asks the next owner for your account.\n"
           "Ready for this PC is Android's test mode, for Android 10 and later. The device skips its first setup and still trusts this PC, so you can set up speech from here at once. "
           "But it has no screen lock, gets no system updates by itself, and stays in this mode until the next factory reset. It needs a USB cable, because the device forgets its Wi-Fi.\n"
           "A device that is not here, for example a lost one, can be erased with Google Find Hub over the internet. The button opens Google's page, where you sign in. The device must be on, connected to the internet, and have your Google account.\n"
           "For a device that does not start any more, the page Fastboot (bootloader) has the command Erase all user data. It works only when the bootloader is unlocked.")

    def build(self):
        self.kind = self.first = w.choice(self, self.box, "After the reset the device is", [words for _k, words in reset.KINDS])
        self.save = w.check(self, self.box, "First save my accessibility settings in a file on this PC", True)
        self.card = w.check(self, self.box, "Also erase the memory card, if there is one", False)
        w.buttons(self, self.box, ("Factory reset &now...", self.on_run), ("Erase a device that is not here, with Google Find H&ub", lambda: webbrowser.open(FIND_HUB)))
        w.reading_box(self, self.box, "How this works", 150, 1, self.HOW)
        self.after = w.reading_box(self, self.box, "After the reset", 150, 1, setup_help.after_reset())

    def shown(self):
        self.device_changed()

    def device_changed(self):
        """The steps fit the device. They stay when it leaves, because that is when they are needed."""
        info = self.main.info
        if info:
            text = setup_help.after_reset(info["kind"], bool(info.get("fireos")))
            if text != self.after.GetValue():
                self.after.SetValue(text)

    def on_run(self):
        m = self.main
        if m.job:
            m.say(f"{m.job.title} is still running. Press Escape to stop it.")
            return
        if not m.ready():
            return
        serial, kind = m.serial, reset.KINDS[self.kind.GetSelection()][0]
        card, save = self.card.GetValue(), self.save.GetValue()
        others = sum(d.serial != serial for d in m.devices)

        def show(facts):
            if not facts:
                m.tell(errors.NO_ANSWER)
            elif m.job or m.serial != serial:
                m.say(OTHER)
            elif not m.ask(reset.question(facts, serial, kind, card, save, others, bool(m.device and m.device.wireless))):
                m.say("Nothing was erased")
            elif m.job or m.serial != serial:           # the device can leave while the question is open, and the program then takes the next one
                m.tell(OTHER)
            else:
                self.start(serial, kind, card, save, facts)
        m.say("Looking at the device")
        m.background(lambda: reset.look(lambda c: m.adb.shell(c, serial)), show)

    def start(self, serial, kind, card, save, facts):
        """Every command names the device of the question, whatever is chosen in the window meanwhile."""
        m = self.main

        def raw(command):
            return m.adb.shell(command, serial)

        def private(command, what):
            return m.adb.shell(command, serial, private=what)

        def work(job):
            def aloud(text):
                job.report(text)
                wx.CallAfter(m.say, text)
            job.own_words = True                # after the order to erase, Escape comes too late, and the person must hear that
            if save:
                saved = save_settings(raw, facts.name)
                if not saved:
                    return False, reset.NOTHING + "Your accessibility settings could not be saved first. " + errors.DO + "try again, or turn off the check box for it."
                job.report(f"Your accessibility settings are saved in {saved}")
            job.result = reset.Reset(m.adb, serial, raw, private, lambda words: m.ask_code(job, words), job.report, job.stop, aloud).run(kind, card, facts)
            return job.result.ok, job.result.words

        def done(ok):
            result = job.result
            if not result or not result.started:
                return
            m.forget_erased(serial)
            m.infos.pop(serial, None)
            m.apps_cache.clear()
            if kind == reset.NEW:
                m.erasing = reset.Watch(serial, facts)
            m.wake.set()
            if kind == reset.TEST and ok and any(d.serial == serial and d.ready for d in m.adb.devices()):
                wx.CallLater(4000, lambda: None if m.closing or m.job or m.serial != serial else m.set_up())
        if m.start_job("Factory reset", work, done):
            job = m.job


def save_settings(sh, name: str) -> str:
    """Returns where they are, or an empty string. An older file is never written over."""
    text = checkup.collect(sh, name)
    if not text:
        return ""
    clean = "".join(c for c in name.split(",")[0] if c.isalnum() or c in " -_").strip() or "Android device"
    path = paths.documents_dir() / f"accessibility settings of {clean}, {time.strftime('%Y-%m-%d %H-%M-%S')}.json"
    try:
        with open(path, "x", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        return ""
    return str(path)
