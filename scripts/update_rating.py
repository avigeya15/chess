#!/usr/bin/env python3
"""Update rating.json from the official FIDE monthly rating list.

Downloads the combined FIDE rating list (Standard/Rapid/Blitz) published at
ratings.fide.com, finds one player by FIDE ID, and writes a small
rating.json next to the site's index.html. If anything fails, the existing
rating.json is left untouched so the site never shows zeros.
"""

import io
import json
import sys
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

FIDE_ID = "2961547"  # Avigeya Vasileva
# Combined list with STD/RPD/BLZ in one XML file (players_list_xml.zip).
URLS = [
    "https://ratings.fide.com/download/players_list_xml.zip",
    "http://ratings.fide.com/download/players_list_xml.zip",
]
OUTPUT = Path(__file__).resolve().parent.parent / "rating.json"


def download() -> bytes:
    last_error = None
    for url in URLS:
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": "avigeya-site-rating-updater/1.0"}
            )
            with urllib.request.urlopen(request, timeout=180) as response:
                data = response.read()
            if len(data) > 100_000:
                return data
            last_error = f"too small response from {url}: {len(data)} bytes"
        except Exception as exc:  # noqa: BLE001 - report and try next URL
            last_error = f"{url}: {exc}"
    raise RuntimeError(f"Could not download FIDE list. Last error: {last_error}")


def find_player(zip_bytes: bytes) -> dict:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        xml_names = [n for n in archive.namelist() if n.lower().endswith(".xml")]
        if not xml_names:
            raise RuntimeError(f"No XML in archive: {archive.namelist()}")
        with archive.open(xml_names[0]) as stream:
            for _event, elem in ET.iterparse(stream, events=("end",)):
                if elem.tag != "player":
                    continue
                fide_id = (elem.findtext("fideid") or "").strip()
                if fide_id == FIDE_ID:
                    player = {
                        "name": (elem.findtext("name") or "").strip(),
                        "standard": to_int(elem.findtext("rating")),
                        "rapid": to_int(elem.findtext("rapid_rating")),
                        "blitz": to_int(elem.findtext("blitz_rating")),
                    }
                    elem.clear()
                    return player
                elem.clear()
    raise RuntimeError(f"FIDE ID {FIDE_ID} not found in rating list")


def to_int(value):
    try:
        number = int(str(value).strip())
        return number if number > 0 else None
    except (TypeError, ValueError):
        return None


def main() -> int:
    player = find_player(download())
    if not any(player[key] for key in ("standard", "rapid", "blitz")):
        print(f"No ratings found for {FIDE_ID}: {player}", file=sys.stderr)
        return 1

    today = date.today()
    result = {
        "fide_id": int(FIDE_ID),
        "name": player["name"],
        "standard": player["standard"],
        "rapid": player["rapid"],
        "blitz": player["blitz"],
        "list": today.strftime("%Y-%m"),
        "updated": today.isoformat(),
        "source": "https://ratings.fide.com/profile/" + FIDE_ID,
    }
    OUTPUT.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Wrote {OUTPUT}: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
