#!/usr/bin/env python3
"""Generate a self-contained animated ASCII SVG from the public GitHub calendar."""
import argparse
import datetime as dt
import re
import time
import urllib.request
from html.parser import HTMLParser
from html import escape
from pathlib import Path

class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells, self.tips = {}, {}
        self.tip, self.parts = None, []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "td" and "data-date" in a and "data-level" in a:
            if "id" in a:
                self.cells[a["id"]] = (dt.date.fromisoformat(a["data-date"]), int(a["data-level"]))
        elif tag == "tool-tip" and a.get("for", "").startswith("contribution-day-component-"):
            self.tip, self.parts = a["for"], []
    def handle_data(self, data):
        if self.tip:
            self.parts.append(data)
    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.tip:
            self.tips[self.tip] = "".join(self.parts).strip()
            self.tip = None

def fetch(user):
    req = urllib.request.Request(f"https://github.com/users/{user}/contributions",
                                headers={"User-Agent": "Fedora-ASCII-Contributions/1.0",
                                         "Accept-Language": "en-US,en;q=0.9"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=25) as response:
                return response.read().decode("utf-8")
        except (OSError, UnicodeError):
            if attempt == 2: raise
            time.sleep(2 ** attempt)

def parse(html):
    parser = CalendarParser()
    parser.feed(html)
    days = {}
    for id_, (date, level) in parser.cells.items():
        tip = parser.tips.get(id_, "")
        match = re.match(r"([\d,]+) contributions?\b", tip)
        if not match and not tip.startswith("No contributions"):
            raise ValueError(f"Unrecognized contribution data: {date}")
        count = int(match.group(1).replace(",", "")) if match else 0
        if level not in range(5) or (count == 0) != (level == 0):
            raise ValueError(f"Invalid level for {date}")
        days[date] = (level, count)
    dates = sorted(days)
    if not 360 <= len(dates) <= 380 or (dates[-1]-dates[0]).days+1 != len(dates):
        raise ValueError("Incomplete calendar; refusing to replace previous SVG")
    return days

def draw(days, username):
    dates = sorted(days)
    first = dates[0] - dt.timedelta(days=(dates[0].weekday()+1)%7)
    weeks = (dates[-1]-first).days//7+1
    total = sum(count for _,count in days.values())

    palette = [
        "#223248",
        "#28558c",
        "#397bc0",
        "#63b1f0",
        "#b2e2ff"
    ]

    w, h = 1000, 245
    start, top, step, side = 55, 73, 17, 14

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">',
        '<title id="title">Fedora contribution calendar</title>',
        f'<desc id="desc">{escape(username)}: {total} contributions from {dates[0]} to {dates[-1]}.</desc>',
        '<rect width="100%" height="100%" rx="10" fill="#101923"/>',
        '<g font-family="DejaVu Sans Mono, Consolas, monospace" font-size="13" fill="#a9bdd4">'
    ]

    def text(x, y, value, color="#a9bdd4", size=13,
             anchor="start", weight="normal"):
        return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}">{escape(value)}</text>'

    out += [
        text(24,29,"praful@HypeLinux:~$ ./contributions","#81c7ff",14),
        text(976,29,"FEDORA / KDE","#98b7d6",12,"end"),
        text(24,52,f"{total:,} contributions in the last year",
             "#ebf4ff",17,weight="bold")
    ]

    for date in dates:
        if date.day == 1:
            col = (date-first).days//7
            out.append(
                text(start+col*step,66,date.strftime("%b"),size=11)
            )

    for row,label in [(1,"Mon"),(3,"Wed"),(5,"Fri")]:
        out.append(text(24,top+row*step+11,label,size=11))

    for date in dates:
        delta = (date-first).days
        col,row = divmod(delta,7)
        level,count = days[date]

        x = start+col*step
        y = top+row*step

        out.append(
            f'<rect x="{x}" y="{y}" width="{side}" height="{side}" '
            f'rx="2.5" fill="{palette[level]}" stroke="#39516a" '
            f'stroke-width=".55"><title>{date}: {count} contributions'
            f'</title></rect>'
        )

    scan_end = start+(weeks-1)*step

    out.append(
        f'<rect x="{start}" y="196" width="14" height="2" rx="1" '
        f'fill="#81c7ff"><animate attributeName="x" '
        f'values="{start};{scan_end};{start}" dur="8s" '
        f'repeatCount="indefinite"/></rect>'
    )

    out += [
        text(24,224,f"{dates[0]} to {dates[-1]}",size=12),
        text(809,224,"Less",size=12),
        text(976,224,"More",size=12,anchor="end")
    ]

    for i,color in enumerate(palette):
        out.append(
            f'<rect x="{848+17*i}" y="212" width="14" height="14" '
            f'rx="2.5" fill="{color}" stroke="#39516a" stroke-width=".55"/>'
        )

    out.append('</g></svg>')

    return "\n".join(out)+"\n"


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--username",default="PrafulCodes")
    ap.add_argument("--output",default="fedora-ascii-contributions.svg")
    ap.add_argument("--input-html",type=Path,help="Use a saved calendar for offline testing")
    a=ap.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}",a.username):
        ap.error("Invalid GitHub username")
    days=parse(a.input_html.read_text() if a.input_html else fetch(a.username))
    svg=draw(days,a.username)
    output=Path(a.output)
    temp=output.with_suffix(".svg.tmp")
    temp.write_text(svg)
    temp.replace(output)
    print(f"Rendered {len(days)} days, {sum(c for _,c in days.values())} contributions.")

if __name__=="__main__":
    main()
