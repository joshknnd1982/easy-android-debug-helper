"""One category of commands: a list, an explanation, labeled fields, the exact command and a Run button."""
import os

import wx

from .. import paths, permissions, removal
from ..catalog.core import Missing, build, preview
from ..system import LINUX, either
from . import widgets as w
from .base import BasePage

PICKS = {"package": "Choose app...", "permission": "Choose permission...", "appop": "Choose switch...", "key": "Choose button...",
         "open": "Choose file...", "open_many": "Choose files...", "save": "Choose where to save...", "folder": "Choose folder..."}


def free_name(name: str) -> str:
    """A file name in Documents that does not exist yet."""
    folder = paths.documents_dir()
    stem, ext = os.path.splitext(name)
    path, n = folder / name, 2
    while path.exists():
        path, n = folder / f"{stem} {n}{ext}", n + 1
    return str(path)


class CommandPage(BasePage):
    def __init__(self, parent, main, page):
        self.page, self.title = page, page.title
        self.command, self.controls = None, {}
        super().__init__(parent, main)

    def build(self):
        self.list = self.first = w.listbox(self, self.box, f"{self.page.title} commands", [c.title for c in self.page.commands], 170, 3)
        self.about = w.reading_box(self, self.box, "What it does", 60, 1)
        self.fields = wx.Panel(self, style=wx.TAB_TRAVERSAL)
        self.fields.SetName("Fields")
        self.fields_box = wx.BoxSizer(wx.VERTICAL)
        self.fields.SetSizer(self.fields_box)
        self.box.Add(self.fields, 0, wx.EXPAND)
        self.preview = w.reading_box(self, self.box, "Command that will run", 45, 0)
        self.run_button, _copy = w.buttons(self, self.box, ("&Run this command", self.on_run), ("&Copy the command", self.copy))
        self.list.Bind(wx.EVT_LISTBOX, lambda e: self.select(self.list.GetSelection()))
        self.list.Bind(wx.EVT_LISTBOX_DCLICK, lambda e: self.on_run())
        self.list.SetSelection(0)
        self.select(0)

    def show_command(self, command):
        index = self.page.commands.index(command)
        self.list.SetSelection(index)
        self.select(index)

    def select(self, index):
        if index < 0 or self.command is self.page.commands[index]:
            return
        self.command = c = self.page.commands[index]
        about = c.help or c.title + "."
        if c.long and "Stop" not in about:
            about += " Press Escape to stop it."
        if index == 0:
            about = self.page.intro + "\n" + about
        self.about.SetValue(about)
        self.fields.Freeze()
        self.fields_box.Clear(True)
        self.controls = {p.key: self.make(p) for p in c.params}
        self.fields.Thaw()
        if LINUX:
            self.fields.Show(bool(c.params))                # the Tab key would stop at an empty panel
        self.Layout()
        self.SetupScrolling(scroll_x=False, scrollToTop=False)
        self.show_preview()

    def make(self, p):
        parent, sizer = self.fields, self.fields_box
        if p.kind == "flag":
            box = w.check(parent, sizer, p.label, bool(p.default))
            box.Bind(wx.EVT_CHECKBOX, lambda e: self.show_preview())
            return box
        if p.kind == "choice":
            start = p.default if isinstance(p.default, int) else 0
            control = w.choice(parent, sizer, p.label, [words for _v, words in p.choices], start)
            control.Bind(wx.EVT_CHOICE, lambda e: self.show_preview())
            return control
        value = str(p.default or "") if p.kind != "open_many" else ""
        if p.kind == "package" and not p.optional:
            value = self.main.last_package
        if p.kind == "save" and value:
            value = free_name(value)
        if p.kind == "folder" and not value:
            value = str(paths.documents_dir())
        control = w.text(parent, sizer, p.label, value)
        control.Bind(wx.EVT_TEXT, lambda e: self.show_preview())
        if p.kind in PICKS:
            first = next(x for x in self.command.params if x.kind == p.kind) is p
            w.buttons(parent, sizer, (PICKS[p.kind] if first else f"Choose: {p.label}...", lambda: self.pick(p, control)))
        return control

    def pick(self, p, control):
        value, say = None, self.main.say
        if p.kind == "package":
            self.main.pick_app(control.SetValue)
            return
        if p.kind == "permission":
            value = w.pick(self, "Choose a permission", [(x["name"], f"{permissions.title(x['name'])}, {x['label'] or permissions.short(x['name'])}") for x in permissions.grantable()], say, start=control.GetValue())
        elif p.kind == "appop":
            value = w.pick(self, "Choose an app switch", [(x["name"], permissions.spoken(x["name"]).capitalize() + ", " + x["name"]) for x in permissions.appops()], say, start=control.GetValue())
        elif p.kind == "key":
            value = w.pick(self, "Choose a button", [(str(n), f"{permissions.spoken(k.replace('KEYCODE_', '')).capitalize()}, {n}") for n, k in permissions.keycodes()], say, start=control.GetValue())
        elif p.kind == "folder":
            with wx.DirDialog(self, p.label, control.GetValue()) as d:
                value = d.GetPath() if d.ShowModal() == wx.ID_OK else None
        else:
            style = {"open": wx.FD_OPEN | wx.FD_FILE_MUST_EXIST, "open_many": wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE, "save": wx.FD_SAVE}[p.kind]
            folder, name = os.path.split(control.GetValue()) if p.kind != "open_many" else ("", "")
            with wx.FileDialog(self, p.label, folder, name, either("All files (*.*)|*.*", "All files|*"), style) as d:
                if d.ShowModal() == wx.ID_OK:
                    value = " | ".join(d.GetPaths()) if p.kind == "open_many" else d.GetPath()
        if value is not None:
            control.SetValue(str(value))
            control.SetFocus()

    def values(self) -> dict:
        out = {}
        for p in self.command.params:
            control = self.controls[p.key]
            if p.kind == "choice":
                out[p.key] = p.choices[control.GetSelection()][0]
            elif p.kind == "open_many":
                out[p.key] = [f.strip() for f in control.GetValue().split("|") if f.strip()]
            else:
                out[p.key] = control.GetValue()
        return out

    def show_preview(self):
        try:
            text = preview(self.command, self.values(), self.main.serial)
        except Missing as e:
            text = f"Not complete yet: {e}"
        if text != self.preview.GetValue():
            self.preview.SetValue(text)

    def device_changed(self):
        if self.command:
            self.show_preview()

    def copy(self):
        self.show_preview()
        self.main.copy_text(self.preview.GetValue(), "The command is copied")

    def on_enter(self, control) -> bool:
        if control is self.list or control in self.controls.values():
            self.on_run()
            return True
        return False

    def on_run(self):
        command, values = self.command, self.values()
        try:
            steps = build(command, values)
            for p in command.params:
                if p.kind == "open_many" and not values[p.key]:
                    raise Missing(p, f"{p.label}: no file is chosen.")
        except Missing as e:
            self.main.tell(str(e))
            self.controls[e.param.key].SetFocus()
            return
        for p in command.params:
            if p.kind in ("open", "open_many"):
                for path in values[p.key] if p.kind == "open_many" else [values[p.key]]:
                    if path and not os.path.exists(path):
                        self.main.tell(f"This file does not exist: {path}")
                        self.controls[p.key].SetFocus()
                        return
            if p.kind == "save" and os.path.exists(values[p.key]) and not self.main.ask(f"{values[p.key]} already exists. Replace it?"):
                self.controls[p.key].SetFocus()
                return
        protected = next((x for x in (removal.refuse(tool, args) for tool, args in steps) if x), "")
        if protected:
            self.main.tell(protected)
            return
        text = preview(command, values, self.main.serial)
        if command.warn and not self.main.ask(f"{command.title}\n\n{command.warn}\n\n{text}"):
            self.main.say("Not run")
            return
        if values.get("package") and "package" in [p.key for p in command.params if p.kind == "package"]:
            self.main.last_package = values["package"]
        self.main.run_steps(command.title, steps, long=command.long)
