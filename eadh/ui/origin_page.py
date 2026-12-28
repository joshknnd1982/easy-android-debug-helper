"""The page on which installed apps are made to appear installed from Google Play, and back."""
import wx

from .. import origin
from . import widgets as w
from .base import BasePage
from .list_view import list_view


class OriginPage(BasePage):
    title = "Appear installed from Google Play"
    intro = "Banking apps and others can object to a screen reader, speech engine or other app that did not come from a store. Here you make it appear installed from Google Play."
    HOW = ("Screen readers, speech engines and the screen reader switcher BounceBack get this by themselves when you install them with this program. This page is for apps that were on the device before, for apps that lost it, and to look at how it is.\n"
           "Space marks an app in the list and takes the mark away again. The buttons work on the marked apps. Without marks, the selected app is meant.\n"
           "Android lets nobody change the name of the store later. So the app is installed once more over itself, from its own files on the device. Its data, settings and permissions stay. "
           "A screen reader or speech engine that is in use is started again, so speech stops for a moment.\n"
           "When an app updates itself, or another program updates it, that program becomes its source. Then do it again here.\n"
           "What this cannot do: Android also notes that a PC started the installation. Most apps do not ask for that, but one that does can see it. "
           "And some banking apps refuse to run while USB debugging is on. Ctrl+Shift+D turns it off when you are finished.\n"
           "Take back all changes, Ctrl+Shift+Z, also puts back the source of each app.")
    SHOW = [("all", "All apps that you installed"), ("speech", "Screen readers and speech engines"), ("other", "Apps that do not appear installed from Google Play")]

    def build(self):
        self.apps, self.shown_apps, self.marked, self.play, self.answered = [], [], set(), True, False
        self.show = self.first = w.choice(self, self.box, "Show", [words for _k, words in self.SHOW])
        self.show.Bind(wx.EVT_CHOICE, lambda e: self.fill(True))
        self.list = list_view(self, self.box, "Installed apps", [("App", 230), ("Marked", 70), ("Appears installed from", 230), ("Package name", 330)], 210, 3)
        self.list.Bind(wx.EVT_LIST_ITEM_SELECTED, lambda e: self.describe())
        self.list.Bind(wx.EVT_KEY_DOWN, self.on_list_key)
        self.about = w.reading_box(self, self.box, "About the selected app", 60, 1)
        w.buttons(self, self.box, ("&Make it appear installed from Google Play", self.on_run), ("All screen readers and speech &engines", self.all_speech),
                  ("As it was &before", self.back), ("Mar&k or take the mark away", self.toggle))
        w.reading_box(self, self.box, "How this works", 90, 1, self.HOW)
        self.fill()

    # ----- reading -------------------------------------------------------------------------------------------------

    def shown(self):
        self.device_changed()

    def device_changed(self):
        d = self.main.device
        if self.main.current is not self:
            return
        if not (d and d.ready):
            self.got(d, None)
            return
        serial = d.serial
        self.main.background(lambda: origin.look(lambda c: self.main.adb.shell(c, serial)), lambda value: self.got(d, value))

    def refresh(self):
        self.device_changed()

    def got(self, device, value):
        if (self.main.device and self.main.device.serial) != (device and device.serial):
            return                                          # another device was chosen while this one was read
        self.answered = value is not None
        self.apps, self.play = value or ([], True)
        self.marked &= {a.package for a in self.apps}
        self.fill()

    @property
    def current(self):
        i = self.list.GetSelection()
        return self.shown_apps[i] if 0 <= i < len(self.shown_apps) else None

    def fill(self, first=False):
        kind, before = self.SHOW[self.show.GetSelection()][0], None if first else self.current
        self.shown_apps = [a for a in self.apps if kind == "all" or (a.speech if kind == "speech" else not a.from_play)]
        rows = [(a.name, "marked" if a.package in self.marked else "", origin.source_name(a.installer), a.package if a.package != a.name else "") for a in self.shown_apps]
        d = self.main.device
        nothing = "No device is ready" if not (d and d.ready) else "The apps are being read" if not self.answered else "No app of this kind is on the device"
        same = next((i for i, a in enumerate(self.shown_apps) if before and a.package == before.package), min(self.list.GetSelection(), len(rows) - 1) if not first else 0)
        self.list.set_rows(rows or [(nothing, "", "", "")], max(0, same))
        self.describe()

    def describe(self):
        text = self.current.about if self.current else self.intro
        if not self.play:
            text = f"{origin.NO_PLAY}\n{text}"
        if text != self.about.GetValue():
            self.about.SetValue(text)

    # ----- marks and doing -----------------------------------------------------------------------------------------

    def on_list_key(self, event):
        if event.GetKeyCode() == wx.WXK_SPACE and not event.HasAnyModifiers():
            self.toggle()
        else:
            event.Skip()

    def toggle(self):
        app = self.current
        if not app:
            self.main.say("No app is selected")
            return
        self.marked ^= {app.package}
        self.fill()
        n = len(self.marked)
        self.main.say(f"{'Marked' if app.package in self.marked else 'Not marked'}. {n} app{'s' if n != 1 else ''} marked")

    def chosen(self):
        apps = [a for a in self.apps if a.package in self.marked] or ([self.current] if self.current else [])
        if not apps:
            self.main.tell("Select an app in the list first, or mark several with Space.")
        return apps

    def on_enter(self, control):
        if control is self.list:
            self.on_run()
            return True
        return False

    def on_run(self):
        if self.main.ready():
            self.start(self.chosen(), origin.PLAY)

    def all_speech(self):
        if not self.main.ready():
            return
        apps = [a for a in self.apps if a.speech]
        if apps:
            self.start(apps, origin.PLAY)
        else:
            self.main.tell("You installed no screen reader and no speech engine on this device. Those that came with it are trusted already." if self.answered else "The apps are being read. Try again in a moment.")

    def back(self):
        """The source that the record of changes knows, or no store."""
        if self.main.ready():
            self.start(self.chosen(), None)

    def start(self, apps, installer):
        if not apps:
            return
        if installer == origin.PLAY and not self.play:
            self.main.tell(origin.NO_PLAY)
            return

        def work(job):
            job.report(f"{len(apps)} app{'s' if len(apps) != 1 else ''}. A big app takes a minute or more.")
            if installer is None:
                job.result = origin.put_back(job.sh, apps, job.recorder.items, job.report, job.stop)
            else:
                job.result = origin.set_all(job.sh, apps, installer, job.report, job.stop)
            return job.result

        def done(_ok):
            self.marked.clear()
            for page in self.main.pages:
                if page.built:
                    page.device_changed()
        self.main.start_job("Changing where the app seems to come from" if len(apps) == 1 else f"Changing where {len(apps)} apps seem to come from", work, done)

    def on_explain(self):
        self.main.say(self.about.GetValue() or self.intro, True)
