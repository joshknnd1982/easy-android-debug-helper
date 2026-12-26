"""The device's notifications as text, for when the device cannot speak them, or to copy a code or an address to the PC.

Notifications are private: messages and login codes are in them. Callers run READ in the way that is not logged.
"""
import re
from dataclasses import dataclass

READ = "date +%s; dumpsys notification --noredact"
GROUP_SUMMARY, ONGOING = 0x200, 0x2


@dataclass
class Notice:
    app: str
    title: str = ""
    text: str = ""
    more: str = ""
    seconds: int = -1               # how long ago; -1 when the device does not say
    ongoing: bool = False

    @property
    def ago(self) -> str:
        if self.seconds < 0:
            return ""
        if self.seconds < 60:
            return "just now"
        for size, word in ((86400, "day"), (3600, "hour"), (60, "minute")):
            n = self.seconds // size
            if n:
                return f"{n} {word}{'s' if n != 1 else ''} ago"
        return ""

    def line(self, name) -> str:
        words = [self.title, self.text.replace("\n", " ")[:300], name(self.app), self.ago, "stays until it ends" if self.ongoing else ""]
        return ", ".join(x for x in words if x)

    def about(self, name) -> str:
        body = self.more if self.text in self.more else "\n".join(x for x in (self.text, self.more) if x)
        return "\n".join(x for x in (self.title, body, f"From {name(self.app)}" + (f", {self.ago}" if self.ago else "")) if x)


def _extras(block: str) -> dict:
    """The texts in one notification. A value can have more than one line; it ends where the next name begins."""
    m = re.search(r"^[ \t]+extras=\{\n(.*?)^[ \t]+\}[ \t]*$", block, re.M | re.S)
    out = {}
    if m:
        for part in re.split(r"^[ \t]+(?=[\w.]+=)", m.group(1), flags=re.M):
            name, _, value = part.partition("=")
            words = re.match(r"\w*(?:String|CharSequence|Spann\w+|Text\w*) \((.*?)\)?\s*$", value, re.S)
            lines = re.match(r"\w+\[\] \(\d+\)\n(.*)$", value, re.S)
            if words:
                out[name] = words.group(1).strip()
            elif lines:
                out[name] = "\n".join(re.sub(r"^\s*\[\d+\] ", "", line).rstrip() for line in lines.group(1).splitlines())
    return out


def parse(dump: str) -> list:
    """Every notification once, the newest first. Notifications that only hold a group together are left out when their group is there."""
    now = re.match(r"\s*(\d{9,})\s*$", dump.partition("\n")[0])
    found, seen = [], set()
    for block in re.split(r"^\s*(?=NotificationRecord\(0x)", dump, flags=re.M)[1:]:
        head = block.partition("\n")[0]
        app, key = re.search(r"\bpkg=([\w.]+)", head), re.search(r"\bkey=(.*?)(?:: Notification\(|$)", head)
        if not app or (key and key.group(1) in seen):
            continue
        seen.add(key.group(1) if key else head)
        flags = re.search(r"\bflags=(0x[0-9a-fA-F]+|[A-Z_|]+)", block)
        flags = flags.group(1) if flags else "0x0"
        bits = int(flags, 16) if flags.startswith("0x") else GROUP_SUMMARY * ("GROUP_SUMMARY" in flags) | ONGOING * ("ONGOING" in flags)
        x = _extras(block)
        title = x.get("android.title.big") or x.get("android.title") or ""
        text = x.get("android.text", "")
        more = x.get("android.bigText") or x.get("android.textLines") or ""
        sent = re.search(r"\bmUpdateTimeMs=(\d+)", block) or re.search(r"\bmCreationTimeMs=(\d+)", block)
        seconds = max(0, int(now.group(1)) - int(sent.group(1)) // 1000) if now and sent else -1
        found.append((Notice(app.group(1), title, text or x.get("android.summaryText", ""), "" if more == text else more, seconds, bool(bits & ONGOING)), bool(bits & GROUP_SUMMARY)))
    apps = {n.app for n, summary in found if not summary}
    kept = [n for n, summary in found if (n.title or n.text or n.more) and not (summary and n.app in apps)]
    return sorted(kept, key=lambda n: (n.ongoing, n.seconds if n.seconds >= 0 else 10 ** 9))
