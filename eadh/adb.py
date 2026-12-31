"""Finding and running adb, fastboot and the other command line tools."""
import os
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import errors, log, paths
from .system import LINUX, either

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PLATFORM_TOOLS = ("adb", "fastboot", "etc1tool", "hprof-conv", "sqlite3", "mke2fs", "make_f2fs")


@dataclass
class Result:
    code: int
    out: str
    argv: list = field(default_factory=list)
    words: str = ""             # set when the reason is already known in plain words

    @property
    def ok(self) -> bool:
        return not looks_failed(self.code, self.out)

    @property
    def why(self) -> str:
        """What went wrong in plain English, and what a person can do about it. Never empty."""
        return self.words or errors.of(self)

    @property
    def why_private(self) -> str:
        """The same without repeating the tool's own words, for a command that holds something personal."""
        return self.words or errors.of(self, quote=False)


@dataclass
class Device:
    serial: str
    state: str                       # device, unauthorized, offline, recovery, sideload, bootloader ...
    model: str = ""
    product: str = ""
    transport: str = ""

    @property
    def name(self) -> str:
        return (self.model or self.product or "Android device").replace("_", " ")

    @property
    def wireless(self) -> bool:
        return ":" in self.serial or "_adb-tls-connect" in self.serial

    @property
    def ready(self) -> bool:
        return self.state == "device"

    def describe(self) -> str:
        words = {
            "device": "ready",
            "unauthorized": "waiting for you to allow this computer on the device",
            "authorizing": "asking the device for permission",
            "offline": "connected but not answering",
            "recovery": "in recovery mode",
            "sideload": "waiting for a system update file",
            "rescue": "in rescue mode",
            "bootloader": "in the bootloader (fastboot)",
            "no permissions": either("blocked by a USB driver problem", "blocked, because Linux does not let you use it over USB"),
        }.get(self.state, self.state)
        how = "emulator" if self.serial.startswith("emulator-") else "Wi-Fi or network" if self.wireless else "USB"
        return f"{self.name}, {words}, {how}, {self.serial}"


FAIL_WORDS = re.compile(
    r"^(?:Failure\b|Error\b|error:|adb(?:\.exe)?: |fastboot: error|FAILED\b|Exception occurred|java\.lang\.|"
    r"android\.\w+\.\w*Exception|cmd: Can't find service|Unknown command|failed to |cannot |Security exception|"
    r".*\bSecurityException\b|.*inaccessible or not found|Failed: |No shell command implementation)", re.M | re.I)


def looks_failed(code: int, out: str) -> bool:
    """adb and Android often print an error and still return 0, so both are read."""
    if code != 0:
        return True
    return bool(FAIL_WORDS.search(out[:4000]))


def sh_quote(text: str) -> str:
    """Quote one value for the device's shell."""
    text = str(text)
    if text and re.fullmatch(r"[\w@%+=:,./-]+", text, re.A):
        return text
    return "'" + text.replace("'", "'\\''") + "'"


# ----- finding the tools -------------------------------------------------------------------------------------------

def _exe(folder, name: str):
    for ext in ("",) if LINUX else (".exe", ".bat", ".cmd"):
        path = Path(folder) / (name + ext)
        if path.is_file() and (not LINUX or os.access(path, os.X_OK)):
            return str(path)
    return None


def sdk_roots() -> list:
    roots = [os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT")]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        roots.append(os.path.join(local, "Android", "Sdk"))
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
        if base:
            roots += [os.path.join(base, "Android", "android-sdk"), os.path.join(base, "Android", "Sdk")]
    if LINUX:
        roots.append(os.path.expanduser("~/Android/Sdk"))           # where Android Studio puts it
    return [r for r in dict.fromkeys(roots) if r and os.path.isdir(r)]


def candidate_folders(chosen: str = "") -> list:
    folders = [chosen, os.environ.get("EADH_TOOLS_DIR"), str(paths.data_dir() / "platform-tools")]
    folders += [os.path.join(r, "platform-tools") for r in sdk_roots()]
    found = shutil.which("adb")
    if found:
        folders.append(os.path.dirname(os.path.realpath(found)))
    local = os.environ.get("LOCALAPPDATA", "")
    winget = Path(local) / "Microsoft" / "WinGet" / "Packages"
    if local and winget.is_dir():
        for pattern in ("Google.PlatformTools*/platform-tools", "Genymobile.scrcpy*/scrcpy-*"):
            folders += [str(p) for p in winget.glob(pattern)]
    if not LINUX:
        drive = os.environ.get("SystemDrive", "C:")
        folders += [drive + r"\platform-tools", drive + r"\adb"]
    return [f for f in dict.fromkeys(folders) if f]


def find_platform_tools(chosen: str = "") -> str:
    """The folder that holds adb, or an empty string."""
    for folder in candidate_folders(chosen):
        if _exe(folder, "adb"):
            return folder
    return ""


def _version_key(path: Path):
    return [int(n) for n in re.findall(r"\d+", path.name)]


def find_tool(name: str, tools_folder: str = "") -> str:
    """The full path of any supported command line tool, or an empty string."""
    if tools_folder:
        path = _exe(tools_folder, name)
        if path:
            return path
    if name in PLATFORM_TOOLS:
        for folder in candidate_folders():
            path = _exe(folder, name)
            if path:
                return path
    places = []
    for root in sdk_roots():
        build_tools = Path(root) / "build-tools"
        if build_tools.is_dir():
            places += sorted(build_tools.iterdir(), key=_version_key, reverse=True)
        places += [Path(root) / "emulator", Path(root) / "cmdline-tools" / "latest" / "bin", Path(root) / "tools" / "bin"]
    local = os.environ.get("LOCALAPPDATA", "")
    if name == "scrcpy" and local:
        places += sorted((Path(local) / "Microsoft" / "WinGet" / "Packages").glob("Genymobile.scrcpy*/scrcpy-*"), reverse=True)
    for folder in places:
        path = _exe(folder, name)
        if path:
            return path
    return shutil.which(name) or ""


# ----- running -----------------------------------------------------------------------------------------------------

def server_port() -> int:
    value = os.environ.get("ANDROID_ADB_SERVER_PORT", "")
    return int(value) if value.isdigit() and 0 < int(value) < 65536 else 5037


def server_running() -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", server_port())) == 0


def ask_server(request: str, timeout: float = 5) -> str:
    """One question to the adb server in adb's own protocol. Raises OSError when it does not answer."""
    def read(s, count):
        data = b""
        while len(data) < count:
            block = s.recv(count - len(data))
            if not block:
                raise OSError("the adb server closed the connection")
            data += block
        return data

    with socket.create_connection(("127.0.0.1", server_port()), timeout) as s:
        s.settimeout(timeout)
        s.sendall(f"{len(request):04x}{request}".encode())
        if read(s, 4) != b"OKAY":
            raise OSError("the adb server refused the question")
        try:
            return read(s, int(read(s, 4), 16)).decode("utf-8", "replace")
        except ValueError as e:
            raise OSError("the adb server gave a strange answer") from e


class Adb:
    """Runs commands. One object for the whole program; safe to use from worker threads."""

    def __init__(self, folder: str = ""):
        self.folder = folder
        self.started_server = False
        self._server_lock = threading.Lock()

    @property
    def available(self) -> bool:
        return bool(self.folder and _exe(self.folder, "adb"))

    def exe(self, tool: str = "adb") -> str:
        return find_tool(tool, self.folder)

    def env(self) -> dict:
        env = dict(os.environ)
        env.pop("ANDROID_SERIAL", None)           # the device is always chosen in the program
        if self.folder:
            env["PATH"] = self.folder + os.pathsep + env.get("PATH", "")
            env["ADB"] = os.path.join(self.folder, either("adb.exe", "adb"))
        return env

    def ensure_server(self) -> None:
        """Start adb's background server without giving it our pipes, which would make the first command wait for ever."""
        if not self.available:
            return
        with self._server_lock:
            if server_running():
                return
            log.info("starting the adb server")
            with tempfile.TemporaryFile() as sink:
                try:
                    subprocess.run([self.exe(), "start-server"], stdin=subprocess.DEVNULL, stdout=sink, stderr=sink,
                                   creationflags=NO_WINDOW, env=self.env(), timeout=30, cwd=tempfile.gettempdir())
                    self.started_server = True
                except (OSError, subprocess.TimeoutExpired):
                    log.error("the adb server did not start")

    def stop_server(self) -> None:
        """End the server only when this program started it, so nothing of ours stays running.
        A start that is still going on is waited for: otherwise its server would stay behind."""
        waited = self._server_lock.acquire(timeout=15)
        try:
            if not (self.started_server and self.available):
                return
            for _attempt in range(2):
                try:
                    subprocess.run([self.exe(), "kill-server"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=8, cwd=tempfile.gettempdir())
                except (OSError, subprocess.TimeoutExpired):
                    log.error("the adb server did not stop")
                end = time.monotonic() + 2
                while server_running() and time.monotonic() < end:
                    time.sleep(0.1)
                if not server_running():
                    break
            self.started_server = False
        finally:
            if waited:
                self._server_lock.release()

    def argv(self, args: list, serial: str = "", tool: str = "adb") -> list:
        exe = self.exe(tool)
        if not exe:
            raise FileNotFoundError(tool)
        select = ["-s", serial] if serial and tool in ("adb", "fastboot", "scrcpy") else []
        if exe.lower().endswith((".bat", ".cmd")):
            return ["cmd.exe", "/d", "/c", exe, *map(str, args)]
        return [exe, *select, *map(str, args)]

    def stream(self, argv: list, on_text, stop: threading.Event = None, timeout: float = None, private: str = "") -> Result:
        """Run a command, hand its text to on_text as it comes, and return everything at the end.
        private: what the log says in place of the command and its answer, when they hold something personal."""
        if os.path.basename(argv[0]).lower() == either("adb.exe", "adb"):
            self.ensure_server()
        started = time.monotonic()
        log.info(f"run {private or argv}")
        try:
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    creationflags=NO_WINDOW, env=self.env(), cwd=tempfile.gettempdir())
        except OSError as e:
            log.error(f"could not start {argv[0]}")
            return Result(-1, f"error: could not start {os.path.basename(argv[0])}: {e}", argv, errors.of_exception(e))
        chunks, done = [], threading.Event()

        def watch():
            while not done.wait(0.1):
                if (stop and stop.is_set()) or (timeout and time.monotonic() - started > timeout):
                    proc.kill()
                    return

        watcher = threading.Thread(target=watch, daemon=True)
        watcher.start()
        fd = proc.stdout.fileno()
        import codecs
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        while True:
            try:
                data = os.read(fd, 65536)
            except OSError:
                break
            text = decoder.decode(data, final=not data).replace("\r\n", "\n").replace("\r", "\n")
            if text:
                chunks.append(text)
                if on_text:
                    on_text(text)
            if not data:
                break
        code = proc.wait()
        done.set()
        proc.stdout.close()
        out = "".join(chunks)
        if timeout and time.monotonic() - started > timeout and not (stop and stop.is_set()):
            out += "\nerror: the command took too long and was stopped."
            code = code or -2
        log.info(f"done code={code} in {time.monotonic() - started:.2f}s, {len(out)} characters" + ("" if private else f": {out[:400]!r}"))
        return Result(code, out, argv)

    def run(self, args: list, serial: str = "", tool: str = "adb", timeout: float = 60, private: str = "") -> Result:
        try:
            return self.stream(self.argv(args, serial, tool), None, None, timeout, private)
        except FileNotFoundError:
            return Result(-1, f"error: {tool} is not installed on this PC.", [], errors.not_installed(tool))

    def shell(self, command: str, serial: str = "", timeout: float = 0, private: str = "") -> Result:
        timeout = timeout or (1200 if "eadh_install" in command else 60)          # the device installs a big app itself; see origin.py
        return self.run(["shell", command], serial, timeout=timeout, private=private)

    def devices(self) -> list:
        self.ensure_server()
        try:
            return parse_devices(ask_server("host:devices-l"))
        except OSError:
            return parse_devices(self.run(["devices", "-l"], timeout=20).out)

    def fastboot_devices(self) -> list:
        out = self.run(["devices"], tool="fastboot", timeout=10).out
        return [Device(m.group(1), "bootloader") for m in re.finditer(r"^(\S+)\s+fastbootd?\s*$", out, re.M)]


def parse_devices(text: str) -> list:
    devices = []
    for line in text.splitlines():
        if line.startswith(("List of devices", "* ", "adb: ", "adb.exe: ", "adb server")) or not line.strip():
            continue
        m = re.match(r"^(.+?)\s+(device|offline|unauthorized|authorizing|recovery|rescue|sideload|bootloader|host|"
                     r"connecting|detached|no permissions)\b(.*)$", line)
        if not m:
            continue
        info = dict(re.findall(r"(\w+):(\S+)", m.group(3)))
        devices.append(Device(m.group(1).strip(), m.group(2), info.get("model", ""), info.get("product", ""),
                              info.get("transport_id", "")))
    return devices
