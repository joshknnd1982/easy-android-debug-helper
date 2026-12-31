"""What the program's own code calls the controls of every page, in the order of the Tab key. The labels are the words that Windows shows and
that NVDA and JAWS read there. Written as JSON: expected.py FILE. The installed program is compared with it (play.py)."""
import json
import os
import sys
import tempfile

os.environ["EADH_DATA_DIR"], os.environ["EADH_NO_SPEECH"] = tempfile.mkdtemp(), "1"
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))]
import wx  # noqa: E402

from eadh.ui import gtk, list_view  # noqa: E402
from eadh.ui.main import MainWindow  # noqa: E402

KINDS = ((wx.TextCtrl, "text"), (wx.ListBox, "list"), (list_view.ListView, "table"), (wx.Choice, "choice"), (wx.CheckBox, "check"), (wx.Button, "button"), (wx.Notebook, "pages"))


def controls(parent):
    out = []
    for child in parent.GetChildren():
        kind = next((name for c, name in KINDS if isinstance(child, c)), "")
        if kind:
            label = child.caption.GetLabelText() if hasattr(child, "caption") else child.GetName() if kind == "pages" else child.GetLabelText()
            out.append((kind, label.rstrip(":")))
        if isinstance(child, wx.Panel) and child.IsShown():
            out += controls(child)
    return out


gtk.prepare()
app = wx.App(redirect=False)
window = MainWindow(poll=False)
window.set_devices([], {"names": [], "debugging": False})
pages = []
for i, page in enumerate(window.pages):
    window.show_page(i, False)
    pages.append((page.title, controls(page)))
json.dump({"window": controls(window), "pages": pages}, open(sys.argv[1], "w"))
os._exit(0)
