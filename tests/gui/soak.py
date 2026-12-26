"""Use the window for a while with its normal event loop, as a busy person would. Started through run_gui.py:
python tests/run_gui.py --soak [seconds] [folder for pictures]"""
import ctypes
import faulthandler
import pathlib
import random
import sys
import time

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1])]
import conftest  # noqa: E402,F401
import wx  # noqa: E402
from fake import FakeAdb, FakePhone  # noqa: E402
from test_device_tools import NOTES, VIEW  # noqa: E402

from eadh.settings import Settings  # noqa: E402
from eadh.ui.command_page import CommandPage  # noqa: E402
from eadh.ui.main import MainWindow  # noqa: E402


def picture(window, path):
    window.Refresh()
    window.Update()
    size = window.GetSize()
    image = wx.Bitmap(size.x, size.y)
    dc = wx.MemoryDC(image)
    ctypes.windll.user32.PrintWindow(ctypes.c_void_p(window.GetHandle()), ctypes.c_void_p(int(dc.GetHandle())), 2)
    dc.SelectObject(wx.NullBitmap)
    image.SaveFile(str(path), wx.BITMAP_TYPE_PNG)


def main(seconds=20, folder=""):
    faulthandler.enable(sys.stdout)
    app, rng = wx.App(redirect=False), random.Random(4)
    phone = FakePhone()
    phone.view, phone.notes = VIEW, NOTES
    window = MainWindow(FakeAdb(phone), Settings(), poll=True)
    window.tell, window.ask = lambda t: None, lambda t: rng.random() < 0.8
    window.Show()
    counts = {"pages": 0, "commands": 0, "rescues": 0, "device pages": 0, "unplugged": 0}
    end = time.monotonic() + seconds

    def step():
        if folder and counts["pages"] == 0:
            for i in (*range(10), len(window.pages) - 1):
                window.show_page(i)
                window.current.Update()
                app.ProcessPendingEvents()
                picture(window, pathlib.Path(folder) / f"page{i}.png")
        if time.monotonic() > end:
            window.Close(True)
            return
        dice = rng.random()
        if dice < 0.35:
            window.show_page(rng.randrange(len(window.pages)))
            counts["pages"] += 1
        elif dice < 0.9 and isinstance(window.current, CommandPage):
            page = window.current
            page.show_command(rng.choice(page.page.commands))
            if not page.command.long:
                page.on_run()
                counts["commands"] += 1
        elif dice < 0.9 and hasattr(window.current, "act" if dice < 0.6 else "check" if dice < 0.75 else "copy"):
            window.current.on_run()
            counts["device pages"] += 1
        elif dice < 0.94:
            window.rescue_speech()
            counts["rescues"] += 1
        elif dice < 0.96:
            phone.state = "offline" if phone.state == "device" else "device"
            window.wake.set()
            counts["unplugged"] += 1
        else:
            window.toggle_output()
        wx.CallLater(15, step)

    wx.CallLater(800, step)
    app.MainLoop()
    print("ended well", counts, "output", window.kept if window else "closed")
    return 0


if __name__ == "__main__":
    out = open(sys.argv[1], "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = out
    sys.exit(main(int(sys.argv[2]) if len(sys.argv) > 2 else 20, sys.argv[3] if len(sys.argv) > 3 else ""))
