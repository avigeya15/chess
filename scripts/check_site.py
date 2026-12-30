#!/usr/bin/env python3
"""Validate the site before it goes live.

Checks that achievements.json / rating.json are valid JSON with the
expected shape, and that every inline <script> in index.html parses.
Run by GitHub Actions on every push; also runnable locally:
    python3 scripts/check_site.py
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
errors = []


def check_json(name, required_keys):
    path = ROOT / name
    if not path.exists():
        errors.append(f"{name}: missing")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        errors.append(f"{name}: invalid JSON — {exc}")
        return
    for key in required_keys:
        if key not in data:
            errors.append(f"{name}: missing key '{key}'")


def check_achievements():
    path = ROOT / "achievements.json"
    if not path.exists():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return  # already reported
    for section in ("dip", "others"):
        for i, item in enumerate(data.get(section, [])):
            for field in ("date", "title", "details", "place"):
                if not item.get(field):
                    errors.append(f"achievements.json {section}[{i}]: missing '{field}'")
            if '"' in str(item.get("title", "")):
                errors.append(
                    f"achievements.json {section}[{i}]: title contains straight "
                    'quote " — use Bulgarian „ “ instead'
                )


def check_scripts():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    scripts = [
        s
        for s in re.findall(r"<script(?![^>]*src)[^>]*>(.*?)</script>", html, re.S)
        if "@context" not in s
    ]
    for i, script in enumerate(scripts):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".js", encoding="utf-8", delete=False
        ) as tmp:
            tmp.write(script)
            tmp_path = tmp.name
        result = subprocess.run(
            ["node", "--check", tmp_path], capture_output=True, text=True
        )
        if result.returncode != 0:
            errors.append(f"index.html script #{i}: syntax error\n{result.stderr}")


def main():
    check_json("achievements.json", ["dip", "others"])
    check_json("rating.json", ["standard", "rapid", "blitz"])
    check_achievements()
    check_scripts()
    if errors:
        print("Site check FAILED:")
        for error in errors:
            print(" -", error)
        return 1
    print("Site check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
