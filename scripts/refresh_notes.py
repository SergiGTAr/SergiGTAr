#!/usr/bin/env python3
"""Refresh the latest field notes of the profile README from the site's feed.

The feed is the source of truth: the block between the two markers is replaced
with the newest entries of the English edition. If the feed cannot be read, or
does not look like the site's feed, the block is left exactly as it was, so the
profile keeps its last good state.
"""

from __future__ import annotations

import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
FEED = "https://sergigtar.dev/en/rss.xml"
ORIGIN = "https://sergigtar.dev"
START = "<!-- notes:start -->"
END = "<!-- notes:end -->"
COUNT = 3
TIMEOUT = 20
LIMIT = 1_000_000


def fetch(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "sergigtar-profile-notes/1.0",
            "Accept": "application/rss+xml, application/xml",
        },
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        if response.status != 200:
            raise ValueError(f"HTTP {response.status}")
        if response.geturl() != FEED:
            raise ValueError("unexpected feed URL")
        data = response.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("feed exceeds the size limit")
        return data


def notes(xml: bytes) -> list[tuple[datetime, str, str]]:
    root = ET.fromstring(xml)
    channel = root.find("channel") if root.tag == "rss" else None
    if channel is None:
        raise ValueError("the answer is not an RSS feed")
    entries: list[tuple[datetime, str, str]] = []
    seen: set[str] = set()
    for item in channel.findall("item"):
        title = " ".join((item.findtext("title") or "").split())
        link = (item.findtext("link") or "").strip()
        published = (item.findtext("pubDate") or "").strip()
        if not title or len(title) > 250 or not published or link in seen:
            continue
        if not re.fullmatch(re.escape(ORIGIN) + r"/en/articles/[a-z0-9]+(?:-[a-z0-9]+)*/", link):
            continue
        date = parsedate_to_datetime(published)
        if date.tzinfo is None:
            raise ValueError("missing time zone")
        entries.append((date, title, link))
        seen.add(link)
    if len(entries) < COUNT:
        raise ValueError("the feed lists fewer notes than the section shows")
    entries.sort(key=lambda entry: entry[0], reverse=True)
    return entries[:COUNT]


def render(entries: list[tuple[datetime, str, str]]) -> str:
    lines = [START]
    for published, title, link in entries:
        safe = re.sub(r"([\\\[\]*_~`])", r"\\\1", escape(title, quote=False))
        lines.append(f"- [{safe}]({link}) · `{published.date().isoformat()}`")
    lines.append(END)
    return "\n".join(lines)


def main() -> int:
    text = README.read_text(encoding="utf-8")
    if (
        text.count(START) != 1
        or text.count(END) != 1
        or text.index(START) > text.index(END)
    ):
        print(
            "The markers of the notes section are missing or repeated; nothing was changed."
        )
        return 1
    try:
        block = render(notes(fetch(FEED)))
    except Exception as error:  # The section keeps its last good state.
        print(
            f"The feed could not be used ({error}); the notes section was left as it was."
        )
        return 1
    updated = re.sub(
        re.escape(START) + r".*?" + re.escape(END), lambda _: block, text, flags=re.S
    )
    if updated != text:
        README.write_text(updated, encoding="utf-8", newline="\n")
        print("The notes section was updated.")
    else:
        print("The notes section is already up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
