"""Every command page, in the order of the tabs."""
from . import access, apps, connect, device, tools

_order = ("apps", "running", "installing", "switches", "a11y", "tts", "sound", "phone", "screen", "input", "files", "network",
          "battery", "settings", "users", "info", "tv", "other", "backup", "restart", "connect", "developer", "fastboot", "pctools")
_all = {p.id: p for m in (connect, apps, access, device, tools) for p in m.PAGES}
PAGES = [_all[i] for i in _order]
for _page in PAGES:
    for _command in _page.commands:
        _command.page = _page.id


def search(words: str) -> list:
    """Commands that hold every word, best matches (in the title) first."""
    wanted = words.lower().split()
    hits = []
    for page in PAGES:
        for command in page.commands:
            title = command.title.lower()
            text = " ".join([title, page.title.lower(), command.help.lower(), " ".join(t for _, t in command.steps).lower()])
            if wanted and all(w in text for w in wanted):
                hits.append((-sum(w in title for w in wanted), len(hits), page, command))
    return [(p, c) for _, _, p, c in sorted(hits, key=lambda h: h[:2])]
