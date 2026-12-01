"""Import journal entries written somewhere else (notes app, a text file).

Format: each entry starts with a line that begins with its date; everything until the next date line
belongs to it. Accepted date forms: 2026-11-18, 2026/11/18, 11/18, 11/18/2026, Nov 18, November 18 2026.
Text on the date line after the date (and an optional ':' or '-') is part of the entry.

    2026-11-18: Slept around 1am, maybe 6 hours. Long day in lab...
    11/19
    Bed at 11:30. Went for a run with Sam, felt great.
"""
from __future__ import annotations

import re
from datetime import date

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep",
                                       "oct", "nov", "dec"], start=1)}
_ISO = re.compile(r"^\s*(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b\s*[:\-–—]?\s*(.*)$")
_MDY = re.compile(r"^\s*(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b\s*[:\-–—]?\s*(.*)$")
_NAME = re.compile(r"^\s*([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?(?:\s+(\d{4}))?\b\s*[:\-–—]?\s*(.*)$")


def _date_line(line: str, default_year: int) -> tuple[str, str] | None:
    """If the line starts with a date, return (iso_date, rest_of_line)."""
    try:
        if m := _ISO.match(line):
            y, mo, d, rest = m.groups()
            return date(int(y), int(mo), int(d)).isoformat(), rest
        if m := _MDY.match(line):
            mo, d, y, rest = m.groups()
            y = int(y) if y else default_year
            y = y + 2000 if y < 100 else y
            return date(y, int(mo), int(d)).isoformat(), rest
        if (m := _NAME.match(line)) and m.group(1)[:3].lower() in MONTHS:
            mon, d, y, rest = m.groups()
            return date(int(y) if y else default_year, MONTHS[mon[:3].lower()], int(d)).isoformat(), rest
    except ValueError:            # e.g. 13/45 is not a date
        return None
    return None


def parse_entries(text: str, default_year: int | None = None) -> dict[str, str]:
    """Return {date: entry text}. Lines before the first date line are ignored."""
    default_year = default_year or date.today().year
    out: dict[str, list[str]] = {}
    current = None
    for line in text.splitlines():
        hit = _date_line(line, default_year)
        if hit:
            current, rest = hit
            out.setdefault(current, [])
            if rest.strip():
                out[current].append(rest.strip())
        elif current and line.strip():
            out[current].append(line.strip())
    return {d: " ".join(parts) for d, parts in sorted(out.items()) if parts}
