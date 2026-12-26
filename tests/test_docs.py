"""The documents say the same as the program."""
import re
import subprocess
import sys
from pathlib import Path

import eadh
from eadh import keys

ROOT = Path(__file__).resolve().parent.parent


def test_generated_parts_are_up_to_date():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "update_docs.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_readme():
    text = (ROOT / "README.md").read_text("utf-8")
    assert eadh.VERSION not in text, "the README must not name a version; it links to the newest one"
    assert keys.as_markdown() in text and "](CHANGELOG.md)" in text and "/releases/latest)" in text
    for link in re.findall(r"\]\((?!http)([^)#]+)\)", text):
        assert (ROOT / link).exists(), link


def test_changelog_has_this_version():
    text = (ROOT / "CHANGELOG.md").read_text("utf-8")
    part = text.split(f"## {eadh.VERSION}", 1)[1].split("\n## ")[0]
    items = [line for line in part.splitlines() if line.startswith("- ")]
    assert items and all("How to test:" in i for i in items)


def test_documents_stay_readable():
    for path in [*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md")]:
        assert path.stat().st_size < 55_000, path.name
