"""Uninstall apps: a list with marks, what each app is, and a way back for built-in apps."""
import wx

from .. import errors, removal
from . import widgets as w
from .base import BasePage
from .list_view import list_view


class RemovalPage(BasePage):
    title = "Uninstall apps"
    intro = "Remove apps you do not want, also bloatware that came with the device. Important system apps, drivers, and what speaks now are protected."
    HOW = ("Choose under Show which apps you want to go through. In the list, Space marks an app and takes the mark away again. Then press Uninstall. Without marks, the selected app is meant.\n"
           "Mark all bloatware marks every app in the Bloatware list. Go through the list before you press Uninstall, and take the mark away from what you want to keep.\n"
           "Built-in apps are removed for you, not from the system part of the device. So they do not run any more, and you can put them back: choose the list of removed apps under Show and press Put back, "
           "or use Take back all changes. Their data is deleted. This gives back little storage space, but saves battery and mobile data and makes the list of apps shorter. "
           "When a device does not let a built-in app be removed, it is turned off instead.\n"
           "An app that you installed is deleted with its data. To get it back, install it again.\n"
           "Protected are parts of Android, drivers, apps by the maker of the device that this program does not know, and what is in use now: the screen reader, the speech engine, the keyboard, the home screen, "
           "the phone app, and the app that shows web pages inside other apps. A big system update can bring removed apps back.")

    def build(self):
        self.apps, self.shown_apps, self.marked, self.user, self.answered = [], [], set(), "0", False
        self.show = self.first = w.choice(self, self.box, "Show", [words for _k, words in removal.KINDS])
        self.show.Bind(wx.EVT_CHOICE, lambda e: self.fill(True))
        self.words = w.text(self, self.box, "Only apps with these words")
        self.words.Bind(wx.EVT_TEXT, lambda e: self.fill(True))
        self.list = list_view(self, self.box, "Apps", [("App", 230), ("Marked", 70), ("What it is", 420), ("Package name", 260)], 210, 3)
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda e: self.describe())
        self.list.Bind(wx.EVT_KEY_DOWN, self.on_list_key)
        self.about = w.reading_box(self, self.box, "About the selected app", 80, 1)
        w.buttons(self, self.box, ("&Uninstall...", self.uninstall), ("Put &back", self.put_back), ("Mar&k or take the mark away", self.toggle),
                  ("Mark &all bloatware", self.mark_all), ("Take all marks away", self.unmark))
        w.reading_box(self, self.box, "How this works", 90, 1, self.HOW)
        self.fill()

    # ----- reading -------------------------------------------------------------------------------------------------

    def shown(self):
        self.device_changed()

    def device_changed(self):
        """Reading takes some seconds, so it is done only while the page is in front."""
        d = self.main.device
        if self.main.current is not self:
            return
        if not (d and d.ready):
            self.got(d, None)
            return
        serial = d.serial
        self.main.background(lambda: removal.look(lambda c: self.main.adb.shell(c, serial)), lambda value: self.got(d, value))

    def refresh(self):
        self.device_changed()

    def got(self, device, value):
        if (self.main.device and self.main.device.serial) != (device and device.serial):
            return                                          # another device was chosen while this one was read
        self.answered = value is not None
        self.user, self.apps = value or ("0", [])
        self.marked &= {a.package for a in self.apps if a.kind in ("bloat", "extra", "other", "mine", "gone")}
        self.fill()

    @property
    def kind(self):
        return removal.KINDS[self.show.GetSelection()][0]

    @property
    def current(self):
        i = self.list.GetSelection()
        return self.shown_apps[i] if 0 <= i < len(self.shown_apps) else None

    def fill(self, first=False):
        before, words = None if first else self.current, self.words.GetValue().lower().split()
        self.shown_apps = [a for a in self.apps if a.kind == self.kind and all(x in f"{a.name} {a.package} {a.what}".lower() for x in words)]
        rows = [(a.name, "marked" if a.package in self.marked else "", a.note, a.package if a.package != a.name else "") for a in self.shown_apps]
        d = self.main.device
        nothing = ("No device is ready" if not (d and d.ready) else "The apps are being read" if not self.answered
                   else "No app fits these words" if words else "No app of this kind is on the device")
        same = next((i for i, a in enumerate(self.shown_apps) if before and a.package == before.package), min(self.list.GetSelection(), len(rows) - 1) if not first else 0)
        self.list.set_rows(rows or [(nothing, "", "", "")], max(0, same))
        self.describe()

    def describe(self):
        text = self.current.about if self.current else self.intro
        if text != self.about.GetValue():
            self.about.SetValue(text)

    # ----- marks ---------------------------------------------------------------------------------------------------

    def on_list_key(self, event):
        if event.GetKeyCode() == wx.WXK_SPACE and not event.HasAnyModifiers():
            self.toggle()
        else:
            event.Skip()

    def toggle(self):
        app = self.current
        if not app:
            self.main.say("No app is selected")
        elif app.kind == "kept":
            self.main.say(f"{app.name} is protected and cannot be marked. {app.reason}")
        else:
            self.marked ^= {app.package}
            self.fill()
            self.main.say(f"{'Marked' if app.package in self.marked else 'Not marked'}. {self.count()}")

    def count(self):
        n = len(self.marked)
        return f"{n} app{'s' if n != 1 else ''} marked"

    def mark_all(self):
        if not self.main.ready():
            return
        found = {a.package for a in self.apps if a.kind == "bloat"}
        self.marked |= found
        self.show.SetSelection(0)
        self.words.ChangeValue("")
        self.fill(True)
        if found:
            self.list.SetFocus()
            self.main.say(f"{self.count()}. Go through the list, and press Space on what you want to keep.")
        else:
            self.main.say("No bloatware that this program knows is on the device" if self.answered else "The apps are being read")

    def unmark(self):
        self.marked.clear()
        self.fill()
        self.main.say("No app is marked")

    def chosen(self, gone):
        """The marked apps, or the selected one, that fit the button. Tells what is missing."""
        fits = [a for a in self.apps if a.package in self.marked and (a.kind == "gone") == gone]
        if not fits and self.current and (self.current.kind == "gone") == gone:
            fits = [self.current]
        if not fits:
            self.main.tell("Choose the list of removed or turned off apps under Show, and select an app there." if gone
                           else "Select an app in the list first, or mark several with Space.")
        elif fits[0].kind == "kept":
            self.main.tell(f"{fits[0].name} is protected. {fits[0].reason}" + ("" if errors.DO in fits[0].reason else " " + removal.ELSEWHERE))
            fits = []
        return fits

    # ----- doing ---------------------------------------------------------------------------------------------------

    def uninstall(self):
        apps = self.chosen(False) if self.main.ready() else []
        if not apps:
            return
        own, builtin = [a for a in apps if not a.builtin], [a for a in apps if a.builtin]
        text = ""
        if builtin:
            text += f"{len(builtin)} built-in app{'s' if len(builtin) != 1 else ''} will be removed, with {'their' if len(builtin) != 1 else 'its'} data. You can put {'them' if len(builtin) != 1 else 'it'} back on this page:\n" + "\n".join(a.name for a in builtin) + "\n\n"
        if own:
            text += f"{len(own)} app{'s' if len(own) != 1 else ''} that you installed will be deleted, with {'their' if len(own) != 1 else 'its'} data. This cannot be undone:\n" + "\n".join(a.name for a in own) + "\n\n"
        if self.main.ask(text + "Continue?"):
            self.run("Uninstalling", lambda job: removal.remove(job.sh, self.user, apps, job.report, job.stop)[:2])
        else:
            self.main.say("Nothing was removed")

    def put_back(self):
        apps = self.chosen(True) if self.main.ready() else []
        if apps:
            self.run("Putting back", lambda job: removal.put_back(job.sh, self.user, apps, job.report, job.stop))

    def run(self, title, work):
        def done(_ok):
            self.marked.clear()
            self.main.apps_cache.clear()
            for page in self.main.pages:
                if page.built:
                    page.device_changed()
        self.main.start_job(title, work, done)

    def on_enter(self, control):
        if control is self.list:
            (self.put_back if self.kind == "gone" else self.uninstall)()
            return True
        return False

    def on_run(self):
        (self.put_back if self.kind == "gone" else self.uninstall)()

    def on_explain(self):
        self.main.say(self.current.about if self.current else self.intro, True)
