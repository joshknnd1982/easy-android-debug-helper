"""The small language the command pages are written in.

A command has one or more steps. A step is (tool, template). The template is split at spaces; {name} is replaced by the
value of the parameter with that name. For the device shell every typed value is quoted, so spaces and signs are safe.
"""
import re
from dataclasses import dataclass, field

from ..adb import sh_quote


@dataclass
class Param:
    key: str
    label: str
    kind: str = "text"          # text, number, choice, flag, package, permission, appop, key, open, open_many, save, folder, remote, raw
    default: object = ""
    fmt: str = ""               # for optional values: how it is written, for example "--user {}"
    optional: bool = False
    choices: list = field(default_factory=list)      # (value, words)


@dataclass
class Command:
    title: str
    steps: list
    help: str = ""
    params: list = field(default_factory=list)
    warn: str = ""              # asked before running; empty means no question
    long: bool = False          # runs until it is stopped
    page: str = ""

    @property
    def id(self) -> str:
        return self.page + "/" + re.sub(r"\W+", "-", self.title.lower()).strip("-")

    @property
    def tools(self) -> list:
        return [t for t, _ in self.steps]


@dataclass
class Page:
    id: str
    title: str
    intro: str
    commands: list = field(default_factory=list)


class Missing(ValueError):
    """A value the user still has to give. The parameter is in .param."""

    def __init__(self, param: Param, text: str):
        super().__init__(text)
        self.param = param


# ----- short names for writing pages -------------------------------------------------------------------------------

def C(title, steps, help="", *params, warn="", long=False):
    if isinstance(steps, str):
        steps = [("shell", steps)]
    elif isinstance(steps, tuple):
        steps = [steps]
    return Command(title, steps, help, list(params), warn, long)


def H(title, template, help="", *params, warn="", long=False):
    """A command of adb itself, run on the PC."""
    return Command(title, [("adb", template)], help, list(params), warn, long)


def T(key, label, default="", opt="", kind="text"):
    return Param(key, label, kind, default, opt, bool(opt))


def N(key, label, default="", opt=""):
    return Param(key, label, "number", str(default), opt, bool(opt))


def F(key, label, flag, on=False):
    return Param(key, label, "flag", on, flag, True)


def CH(key, label, choices, default=0):
    return Param(key, label, "choice", default, "", True, [(c, c) if isinstance(c, str) else c for c in choices])


def PKG(key="package", label="App package name", opt=""):
    return Param(key, label, "package", "", opt, bool(opt))


def RAW(key, label, default="", opt=""):
    return Param(key, label, "raw", default, opt, bool(opt))


def REMOTE(key="remote", label="File or folder on the device", default="/sdcard/", opt=""):
    return Param(key, label, "remote", default, opt, bool(opt))


def OPEN(key="file", label="File on this PC", opt=""):
    return Param(key, label, "open", "", opt, bool(opt))


def SAVE(key="save", label="Save on this PC as", default="", opt=""):
    return Param(key, label, "save", default, opt, bool(opt))


def FOLDER(key="folder", label="Folder on this PC", opt=""):
    return Param(key, label, "folder", "", opt, bool(opt))


USER = N("user", "User number, empty for the current user", "", "--user {}")
STREAM = CH("stream", "Which volume", [("3", "media"), ("10", "accessibility, used by screen readers"), ("2", "ringtone"),
            ("5", "notifications"), ("4", "alarm"), ("0", "phone calls"), ("1", "system sounds"), ("8", "dial tones"),
            ("11", "assistant")])


# ----- building the real command -----------------------------------------------------------------------------------

def _tokens(param: Param, value, shell: bool) -> list:
    if param.kind == "flag":
        return param.fmt.split() if value else []
    if param.kind == "choice":
        return str(value).split()
    if param.kind == "open_many":
        return [str(v) for v in value]
    text = str(value).strip() if param.kind != "text" else str(value)
    if text == "":
        if param.optional:
            return []
        raise Missing(param, f"{param.label} is empty.")
    if param.kind == "number" and not re.fullmatch(r"-?\d+(\.\d+)?", text):
        raise Missing(param, f"{param.label} must be a number.")
    if param.kind == "package" and not re.fullmatch(r"[\w.:/$-]+", text):
        raise Missing(param, f"{param.label} may hold only letters, digits, dots and underscores.")
    if param.kind != "raw" and shell:
        text = sh_quote(text)
    if param.fmt:
        return [t.replace("{}", text) for t in param.fmt.split()]
    return [text]


def build_step(command: Command, step, values: dict):
    """Returns (tool, list of arguments). For the shell the list has one string."""
    tool, template = step
    shell = tool == "shell"
    params = {p.key: p for p in command.params}
    out = []
    for token in template.split():
        names = re.findall(r"\{(\w+)\}", token)
        if not names:
            out.append(token)
            continue
        if token == "{" + names[0] + "}":
            p = params[names[0]]
            out += _tokens(p, values.get(p.key, p.default), shell)
            continue
        skip = False
        for name in names:                      # a value inside a longer word, for example file={path}
            p = params[name]
            got = _tokens(p, values.get(p.key, p.default), shell)
            if not got:
                skip = True
            token = token.replace("{" + name + "}", " ".join(got))
        if not skip:
            out.append(token)
    return tool, [" ".join(out)] if shell else out


def build(command: Command, values: dict) -> list:
    return [build_step(command, s, values) for s in command.steps]


def preview(command: Command, values: dict, serial: str = "") -> str:
    """The text a person would type at a command prompt."""
    lines = []
    for tool, args in build(command, values):
        select = f"-s {serial} " if serial and tool in ("adb", "shell", "fastboot", "scrcpy") else ""
        if tool == "shell":
            text = args[0].replace('"', '\\"')
            lines.append(f'adb {select}shell "{text}"')
        else:
            lines.append(f"{tool} {select}" + " ".join(f'"{a}"' if " " in a or not a else a for a in args))
    return "\n".join(lines)
