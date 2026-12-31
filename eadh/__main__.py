"""Start the program: python -m eadh"""
import argparse
import ctypes
import json
import os
import sys
import tempfile


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="eadh", description="Easy Android Debug Helper")
    parser.add_argument("--rescue-speech", action="store_true", help="bring speech back on the device as soon as it is connected")
    parser.add_argument("--self-test", metavar="FILE", help="open every page without showing the window, write the result to FILE and end")
    args, _unknown = parser.parse_known_args(argv)
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))      # sharp on every screen
    except (AttributeError, OSError):
        pass
    os.chdir(tempfile.gettempdir())             # never keep the program's own folder in use
    from . import log
    from .system import LINUX
    log.start()
    import wx
    if LINUX:
        from .ui import gtk
        gtk.prepare()
    app = wx.App(redirect=False)
    app.SetAppName("Easy Android Debug Helper")
    from .ui.main import MainWindow
    if args.self_test:
        return self_test(MainWindow, args.self_test)
    window = MainWindow(rescue_now=args.rescue_speech)
    window.Show()
    wx.CallAfter(window.welcome)
    if args.rescue_speech:
        wx.CallAfter(window.show_page, 1)
        wx.CallAfter(window.say, "Speech rescue starts as soon as the device is connected.")
    elif not window.adb.available:
        wx.CallAfter(offer_tools, window)
    app.MainLoop()
    log.close()
    return 0


def offer_tools(window):
    """Rule r2: offer to install the tools. The question comes once; the button stays on the page."""
    if window.settings["asked_install"]:
        return
    window.settings["asked_install"] = True
    window.settings.save()
    window.pages[0].install()


def self_test(window_class, target: str) -> int:
    import platform
    import wx
    from . import VERSION, apkinfo, linux, permissions, reset, speech, system, winusb
    window = window_class(poll=False)
    for i in range(len(window.pages)):
        window.show_page(i, False)
    if system.LINUX:
        roads = {"message_bus": bool(linux.bus()), "tools": window.adb.folder, "scrcpy": window.adb.exe("scrcpy")}
    else:
        roads = {"nvda_client": bool(speech._load_nvda()), "jaws_road": speech.com_works()}
    result = {"version": VERSION, "processor": speech.processor(), "linux" if system.LINUX else "windows": system.name() if system.LINUX else platform.version(), "python": platform.python_version(), "wx": wx.version(),
              "pages": [p.title for p in window.pages], "permissions": len(permissions.by_name()), "explained": len(permissions.by_name().keys() & permissions.plain_words().keys()), **roads, "helper_app": apkinfo.read_apk(reset.helper_file()).package == reset.HELPER, "usb": winusb.plugged_in(),
              "ok": all(p.built for p in window.pages) and all(v or k == "scrcpy" for k, v in roads.items())}
    result["ok"] = result["ok"] and result["helper_app"] and result["explained"] == result["permissions"]
    window.Destroy()
    wx.CallAfter(wx.GetApp().ExitMainLoop)
    wx.GetApp().MainLoop()
    with open(target, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
