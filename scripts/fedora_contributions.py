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
    palette = ["#57718c", "#62a0ea", "#83c5ff", "#b4e0ff", "#ffffff"]
    glyphs = ["-", "+", "*", "#", "@"]
    w, h = 1000, 268
    start, step = 64, 17
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title desc">',
           '<title id="title">Fedora ASCII contribution history</title>',
           f'<desc id="desc">{escape(username)}: {total} contributions from {dates[0]} to {dates[-1]}. Daily activity encoded by ASCII characters.</desc>',
           '<rect width="100%" height="100%" rx="8" fill="#0e1622"/>',
           '<g font-family="DejaVu Sans Mono, Consolas, monospace" font-size="13" fill="#a7bed8">']
    def t(x,y,content,fill=None,size=None,extra=""):
        attrs = (f' fill="{fill}"' if fill else "")+(f' font-size="{size}"' if size else "")
        return f'<text x="{x}" y="{y}"{attrs} {extra}>{escape(content)}</text>'
    out += [t(24,29,"praful@HypeLinux:~$ ./contributions", "#79c2ff", 15),
            t(24,52,"OS: Fedora Linux  |  DE: KDE Plasma  |  Shell: Bash", "#afc8e4", 13),
            t(24,77,f"[ {total:,} contributions ]  {dates[0]} to {dates[-1]}", "#e0edff", 14)]
    for date in dates:
        if date.day == 1:
            col = (date-first).days//7
            out.append(t(start+col*step,101,date.strftime("%b"),"#79a4cc",11))
    for row,label in [(0,"Sun"),(1,"Mon"),(2,"Tue"),(3,"Wed"),(4,"Thu"),(5,"Fri"),(6,"Sat")]:
        out.append(t(24,119+row*18,label,"#8da6bf",12))
    for col in range(weeks):
        out.append('<g>')
        # Each column reveals in sequence, holds, then the loop starts again.
        # Base visibility remains 1 for SVG renderers without animation support.
        at = 0.02 + 0.42*col/max(1,weeks-1)
        out.append(f'<animate attributeName="opacity" values="0.75;0.75;1;1;0.75" keyTimes="0;{at:.5f};{at+.025:.5f};.97;1" dur="6s" repeatCount="indefinite"/>')
        for row in range(7):
            date = first+dt.timedelta(days=col*7+row)
            if date not in days: continue
            level,count = days[date]
            out.append(t(start+col*step,119+row*18,glyphs[level],palette[level],18,'font-weight="bold"'))
        out.append('</g>')
    out.append(t(24,247,f"@{username}  |  Less", "#a7bed8",12))
    for i,glyph in enumerate(glyphs):
        out.append(t(235+28*i,247,glyph,palette[i],14))
    out.append(t(376,247,"More", "#a7bed8",12))
    out.append(t(976,247,"[ public activity ]","#789bc1",12,'text-anchor="end"'))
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
