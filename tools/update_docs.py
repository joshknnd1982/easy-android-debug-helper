"""Write the parts of the documents that come from the program itself, so they can never disagree with it.

python tools/update_docs.py          write them
python tools/update_docs.py --check  only say whether they are up to date
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from eadh import system  # noqa: E402

system.LINUX = False       # the documents describe the Windows program, also when this runs on Linux; linux/README.md has the differences
from eadh import catalog, keys, permissions  # noqa: E402
from eadh.screenreader import KNOWN_READERS, POWERS  # noqa: E402

LIMIT = 50_000          # a document stays small enough to open everywhere
ADB_HELP = ROOT / "tests" / "data" / "adb_help.txt"
FASTBOOT_HELP = ROOT / "tests" / "data" / "fastboot_help.txt"
PAGE_PLACES = {"push": "files", "root": "developer"}


def command_text(tool, template):
    text = re.sub(r"\{(\w+)\}", r"<\1>", template)
    return ("adb shell " if tool == "shell" else tool + " ") + text


def pages_md():
    return "\n".join(f"- **{p.title}**, {len(p.commands)} commands. {p.intro}" for p in catalog.PAGES)


def powers_md():
    lines = []
    for p in POWERS:
        names = ", ".join([n.split(".")[-1] if n.startswith("android.") else "Shizuku permission" for n in p.perms] + [f"{o} switch" for o in p.ops])
        lines.append(f"- **{p.title}**. {p.why}" + (f" Android's name: {', '.join(dict.fromkeys(names.split(', ')))}." if names else ""))
    return "\n".join(lines)


def readers_md():
    return ", ".join(sorted({n for n in KNOWN_READERS.values()}, key=str.lower))


def commands_md():
    """Files with every command, split before they get too long."""
    head = "# Every command in the program, part {}\n\nMade by `tools/update_docs.py` from the program's own list. Words in angle brackets are filled in on the page.\n"
    files, now = [], ""
    for page in catalog.PAGES:
        text = f"\n## {page.title}\n\n{page.intro}\n\n" + "\n".join(
            f"- {c.title}: `{'`, then `'.join(command_text(t, x) for t, x in c.steps)}`" for c in page.commands) + "\n"
        if now and len(now) + len(text) > LIMIT - 1000:
            files.append(now)
            now = ""
        now += text
    files.append(now)
    return {f"docs/COMMANDS-{i}.md": head.format(i) + t for i, t in enumerate(files, 1)}


def where(verb, tool):
    found = []
    for page in catalog.PAGES:
        for c in page.commands:
            for t, x in c.steps:
                values = " ".join(v for p in c.params for v, _w in p.choices)
                if t == tool and re.search(rf"(^|\s){re.escape(verb)}(\s|$|-(?!\w*{re.escape(verb)}))", x) or (t == tool and re.search(rf"(^|\s){re.escape(verb)}(\s|$)", values)):
                    found.append(f"{page.title}: {c.title}")
    if verb == "logcat":
        found = [f"{p.title}: {c.title}" for p in catalog.PAGES for c in p.commands if c.steps[0][1].startswith("logcat")]
    if verb == "shell":
        return "all pages, and Any command"
    return "; ".join(dict.fromkeys(found[:2])) or "MISSING"


def audit_md():
    shell = sorted({x.split()[0] for p in catalog.PAGES for c in p.commands for t, x in c.steps if t == "shell"})
    services = sorted({x.split()[1] for p in catalog.PAGES for c in p.commands for t, x in c.steps if t == "shell" and x.startswith("cmd ") and len(x.split()) > 1 and x.split()[1] != "-l"})
    dumps = sorted({x.split()[1] for p in catalog.PAGES for c in p.commands for t, x in c.steps if t == "shell" and x.startswith("dumpsys ") and re.match(r"[a-z]", x.split()[1])})
    others = sorted({t for p in catalog.PAGES for c in p.commands for t, _x in c.steps} - {"shell", "adb", "fastboot"})

    def table(path, tool):
        verbs = list(dict.fromkeys(re.findall(r"^ ([a-z][\w-]+)", path.read_text("utf-8"), re.M)))
        return "\n".join(f"- `{v}`: {where(v, tool)}" for v in verbs)

    return f"""# Audit of adb and the other command line tools

Made by `tools/update_docs.py`. The left side comes from the help text of the real programs (platform tools 37.0.3, kept in `tests/data`), the right side is the place in this program. A test fails when a command is missing.

## adb

{table(ADB_HELP, "adb")}

`adb shell` has its own switches (`-e`, `-n`, `-T`, `-t`, `-x`). They only matter in a command window; the Any command page opens one.

## fastboot

{table(FASTBOOT_HELP, "fastboot")}

## Programs on the device

Checked in the source code of Android 17 (branch `android17-qpr2-release`). Used on the pages: {', '.join(f'`{s}`' for s in shell)}.

Services used through `cmd`: {', '.join(f'`{s}`' for s in services)}.

Services used through `dumpsys`: {', '.join(f'`{s}`' for s in dumps)}.

Every phone has more services than any list can hold, and each maker adds its own. The Any command page therefore asks the connected device itself for its services, programs, settings and properties, and shows their help.

## Other programs for the PC without a window

Used on the pages: {', '.join(f'`{s}`' for s in others)}. `make_f2fs` and `mke2fs` are started by fastboot itself when it formats a partition.

Left out on purpose:

- `gradle`, `lint`, `d8`, `r8`, `aidl` and the NDK tools: they build apps and do nothing with a device.
- `perfetto` for Windows and `systrace`: the device's own `perfetto` is on the Developer and testing page.
- `apkanalyzer` and `bundletool`: they need Java and are for people who publish apps. The Sideload apps page opens .apks files without them.
"""


def replace_part(text, name, value):
    start, end = f"<!-- {name}: start -->", f"<!-- {name}: end -->"
    a, b = text.index(start) + len(start), text.index(end)
    return text[:a] + "\n" + value + "\n" + text[b:]


def wanted():
    readme = (ROOT / "README.md").read_text("utf-8")
    for name, value in (("keys", keys.as_markdown()), ("pages", pages_md()), ("access", powers_md()), ("readers", readers_md())):
        readme = replace_part(readme, name, value)
    return {"README.md": readme, "docs/ADB_AUDIT.md": audit_md(), **commands_md()}


def main():
    bad = []
    files = wanted()
    for name, text in files.items():
        path = ROOT / name
        if not path.exists() or path.read_text("utf-8") != text:
            bad.append(name)
            if "--check" not in sys.argv:
                path.write_text(text, "utf-8", newline="\n")
        if len(text.encode()) > 55_000:
            print(f"{name} is too long: {len(text.encode())} bytes")
            return 1
    if "MISSING" in files["docs/ADB_AUDIT.md"]:
        print("MISSING in the audit:", re.findall(r"`([\w-]+)`: MISSING", files["docs/ADB_AUDIT.md"]))
        return 1
    print(("Not up to date: " if "--check" in sys.argv else "Written: ") + (", ".join(bad) or "nothing"))
    print(f"{sum(len(p.commands) for p in catalog.PAGES)} commands, {len(catalog.PAGES)} command pages, {len(permissions.data()['permissions'])} permissions, {len(POWERS)} kinds of access")
    return 1 if bad and "--check" in sys.argv else 0


if __name__ == "__main__":
    sys.exit(main())
