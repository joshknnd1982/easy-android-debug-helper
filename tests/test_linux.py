"""What is different on Linux. Most of it can be tried on Windows too, because it only reads files and makes texts."""
import json
import os
import pathlib
import subprocess
import sys

import pytest

from eadh import linux, tools_install
from eadh.system import LINUX

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEXTS = """
import json, re, sys
from eadh import system
system.LINUX = sys.argv[1] == "linux"
from eadh import catalog, errors, keys, reset, setup_help, sideload
texts = [what + " " + do for _p, what, do in errors.KNOWN] + [errors.not_installed(t) for t in errors.TOOLS if t != "winget"]
texts += [str(v) for table in (errors.CODES, errors.WINDOWS) for v in table.values()]
texts += [" ".join([p.title, p.intro, *(" ".join([c.title, c.help or "", *(x.label for x in c.params)]) for c in p.commands)]) for p in catalog.PAGES]
texts += [setup_help.instructions(k, h, r, pc) for k in range(len(setup_help.DEVICES)) for h in range(len(setup_help.CONNECTIONS)) for r in range(len(setup_help.READERS)) for pc in ("", "linda", "orca")]
texts += [reset.Watch.SEEN, sideload.WILDCARD, keys.as_text()]
sys.stdout.buffer.write(json.dumps(texts).encode())
"""


def texts_on(system):
    r = subprocess.run([sys.executable, "-c", TEXTS, system], capture_output=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr.decode()
    return json.loads(r.stdout)


def test_the_texts_name_the_right_system():
    windows, on_linux = texts_on("windows"), texts_on("linux")
    assert len(windows) == len(on_linux) > 500
    for text in on_linux:
        for word in ("Windows", ".exe", "NVDA", "JAWS", "Narrator", "Device Manager", "File Explorer", "*.*"):
            assert word not in text, (word, text[max(0, text.find(word) - 100):][:300])
    assert sum("Windows" in t for t in windows) > 10 and 10 < sum(a != b for a, b in zip(windows, on_linux)) < len(windows)


@pytest.mark.skipif(os.name == "nt", reason="Windows allows no colon in a file name")
def test_usb_devices_are_found_in_the_list_of_the_kernel(tmp_path):
    def device(name, vendor, product, *parts):
        folder = tmp_path / name
        folder.mkdir()
        (folder / "idVendor").write_text(vendor + "\n")
        (folder / "product").write_text(product + "\n")
        for n, (kind, sub, protocol) in enumerate(parts):
            part = folder / f"{name}:1.{n}"
            part.mkdir()
            for file, value in (("bInterfaceClass", kind), ("bInterfaceSubClass", sub), ("bInterfaceProtocol", protocol)):
                (part / file).write_text(value + "\n")
    assert linux.plugged_in(tmp_path) == {"names": [], "debugging": False}
    device("1-1", "046d", "Keyboard", ("03", "01", "01"))
    device("1-2", "05ac", "iPhone", ("06", "01", "01"))
    assert linux.plugged_in(tmp_path) == {"names": [], "debugging": False}
    device("1-3", "18d1", "Pixel_9", ("06", "01", "01"))
    assert linux.plugged_in(tmp_path) == {"names": ["Pixel 9"], "debugging": False}
    device("1-4", "04e8", "Galaxy", ("ff", "42", "01"))
    assert linux.plugged_in(tmp_path) == {"names": ["Pixel 9"], "debugging": True}


def test_folders(tmp_path, monkeypatch):
    monkeypatch.setattr(linux.Path, "home", lambda: tmp_path)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    assert linux.data_dir() == tmp_path / ".local" / "share" / "EasyAndroidDebugHelper" and linux.documents_dir() == tmp_path
    (tmp_path / "Documents").mkdir()
    assert linux.documents_dir() == tmp_path / "Documents"
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "user-dirs.dirs").write_text('# comment\nXDG_DOCUMENTS_DIR="$HOME/My Papers"\n')
    assert linux.documents_dir() == tmp_path                                    # the folder is not there
    (tmp_path / "My Papers").mkdir()
    assert linux.documents_dir() == tmp_path / "My Papers"
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    assert linux.data_dir() == tmp_path / "data" / "EasyAndroidDebugHelper"


def test_a_command_line_is_split_as_a_shell_does_it():
    assert linux.split_line("push '/home/me/a b.txt' /sdcard/") == ["push", "/home/me/a b.txt", "/sdcard/"]
    assert linux.split_line("shell echo it's") == ["shell", "echo", "it's"]


def test_which_screen_reader_a_process_is(tmp_path, monkeypatch):
    real = linux.Path
    monkeypatch.setattr(linux, "Path", lambda p: tmp_path / "cmdline" if str(p).startswith("/proc/") else real(p))
    for line, name in (("/nix/store/x/bin/python3\0/nix/store/y/bin/.orca-wrapped\0", "orca"), ("/nix/store/x/bin/python3\0/nix/store/y/share/linda/linda.py\0-r\0", "linda"), ("/usr/bin/other\0", "")):
        (tmp_path / "cmdline").write_bytes(line.encode())
        assert linux.reader_of(1) == name


@pytest.mark.skipif(not LINUX, reason="only on Linux")
def test_the_tools_that_came_with_the_program_are_used(tmp_path, monkeypatch):
    from eadh import adb
    tool = tmp_path / "adb"
    tool.write_text("#!/bin/sh\n")
    monkeypatch.setenv("EADH_TOOLS_DIR", str(tmp_path))
    assert tools_install.built_in() == ""                                       # it may not be run
    tool.chmod(0o755)
    assert tools_install.built_in() == adb.find_platform_tools("") == str(tmp_path)
    monkeypatch.delenv("EADH_TOOLS_DIR")
    assert tools_install.built_in() == ""


@pytest.mark.skipif(not LINUX, reason="only on Linux")
def test_downloaded_tools_that_do_not_start_change_nothing(tmp_path):
    (tmp_path / "adb").write_bytes(b"\x7fELF that is not a program")
    with pytest.raises(tools_install.InstallError, match="do not start on this Linux"):
        tools_install.make_ready(tmp_path)
    (tmp_path / "adb").write_text("#!/bin/sh\nexit 0\n")
    (tmp_path / "adb").chmod(0o755)
    tools_install.make_ready(tmp_path)


@pytest.mark.skipif(not LINUX, reason="only on Linux")
def test_the_right_terminal_program_is_started(tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(linux, "_start", lambda argv, env=None: started.append(argv))
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(FileNotFoundError):
        linux.open_terminal(["adb", "shell"], {})
    for name in ("xterm", "mate-terminal"):
        (tmp_path / name).write_text("#!/bin/sh\n")
        (tmp_path / name).chmod(0o755)
        linux.open_terminal(["adb", "shell"], {})
    assert started == [[str(tmp_path / "xterm"), "-e", "adb", "shell"], [str(tmp_path / "mate-terminal"), "-x", "adb", "shell"]]
