"""Draws the cards of the profile page into assets/.

    pip install fonttools uharfbuzz
    python tools/make_cards.py             # redraw from tools/counts.json
    python tools/make_cards.py --refresh   # count the merged pull requests first

Text becomes outlines, so the cards look the same on every device.
"""
import json
import math
import os
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
USER = "tanmaythanvi"

INK, PANEL, CREAM = "#15171C", "#1C1F27", "#F6F1E7"
LIME, TANGERINE, SKY = "#C8F04A", "#FF8B3D", "#7CC4FF"
PINK, YELLOW, GREEN, CORAL = "#FF9BB3", "#FFD548", "#76DB9A", "#FF5E45"

THEMES = {
    "dark": {"bg": PANEL, "text": CREAM, "soft": "#A9ADB8", "bar": TANGERINE},
    "light": {"bg": CREAM, "text": INK, "soft": "#5C5F68", "bar": "#D4560F"},
}

NAMES = {
    "ultralytics": "Ultralytics",
    "buzz": "Buzz",
    "ui-ux-pro-max-skill": "UI UX Pro Max",
}


class Face:
    def __init__(self, name):
        path = HERE / "fonts" / f"{name}.ttf"
        self.font = TTFont(path)
        self.outlines = self.font.getGlyphSet()
        self.order = self.font.getGlyphOrder()
        self.hb = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
        self.upem = self.font["head"].unitsPerEm

    def shape(self, text, track=0.0):
        """Glyph names with their x positions, and the width, all in font units."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf, {"kern": True, "liga": False, "calt": False})
        x, run = 0.0, []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            run.append((self.order[info.codepoint], x + pos.x_offset))
            x += pos.x_advance + track
        return run, x - track

    def outline(self, glyph):
        pen = SVGPathPen(self.outlines, ntos=lambda v: str(round(v)))
        self.outlines[glyph].draw(pen)
        return pen.getCommands()


FACES = {name: Face(name) for name in ("display", "text", "mono")}


class Card:
    def __init__(self, width, height, bg, label, radius=34, margin=0):
        self.w, self.h, self.label, self.m = width, height, label, margin
        self.defs, self.css, self.body = {}, [], []
        self.add(f'<rect width="{width}" height="{height}" rx="{radius}" fill="{bg}"/>')

    def add(self, markup):
        self.body.append(markup)

    def style(self, css):
        if css not in self.css:
            self.css.append(css)

    def glyphs(self, text, x, y, size, fill, face="text", anchor="start", track=0.0, attrs=""):
        """The markup of one line of text, and its width in pixels."""
        f = FACES[face]
        scale = size / f.upem
        run, width = f.shape(text, track / scale)
        width *= scale
        x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
        uses = []
        for glyph, gx in run:
            path = f.outline(glyph)
            if not path:
                continue
            key = f"{face[0]}{f.order.index(glyph)}"
            self.defs[key] = path
            uses.append(f'<use href="#{key}" x="{gx:.0f}"/>')
        body = "".join(uses)
        return (f'<g transform="translate({x:.1f} {y:.1f}) scale({scale:.5f} {-scale:.5f})" fill="{fill}"{attrs}>{body}</g>', width)

    def text(self, *args, **kw):
        markup, width = self.glyphs(*args, **kw)
        self.add(markup)
        return width

    def lines(self, rows, x, y, size, fill, leading=1.32, **kw):
        for i, row in enumerate(rows):
            self.text(row, x, y + i * size * leading, size, fill, **kw)

    def svg(self):
        defs = "".join(f'<path id="{k}" d="{d}"/>' for k, d in sorted(self.defs.items()))
        css = ""
        if self.css:
            css = f'<style>{"".join(self.css)}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
        label = self.label.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")
        w, h, m = self.w + 2 * self.m, self.h + 2 * self.m, self.m
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{-m} {-m} {w} {h}" '
                f'role="img" aria-label="{label}"><title>{label}</title>{css}<defs>{defs}</defs>{"".join(self.body)}</svg>\n')


# ---------------------------------------------------------------- icons, each drawn in a box from -100 to 100

def place(markup, x, y, scale=1.0, turn=0):
    return f'<g transform="translate({x} {y}) rotate({turn}) scale({scale})">{markup}</g>'


def ring(card, bars=40):
    """Beatring: bars around a circle that move with the music."""
    card.style("@keyframes beat{0%,100%{transform:scaleY(1)}25%{transform:scaleY(.45)}60%{transform:scaleY(1.25)}80%{transform:scaleY(.7)}}"
               ".b{animation:beat 1.6s ease-in-out infinite}")
    out = []
    for i in range(bars):
        a = 360 * i / bars
        size = 12 + 26 * abs(math.sin(i * 0.55) * math.cos(i * 0.21 + 0.6)) + 5 * (i % 3 == 0)
        out.append(f'<g transform="rotate({a:.0f}) translate(0 -50)"><rect class="b" x="-2.6" y="{-size:.0f}" width="5.2" height="{size:.0f}" '
                   f'rx="2.6" style="animation-delay:-{(i * 0.37) % 1.6:.2f}s"/></g>')
    note = '<path d="M-8 17V-19L17-25V11" fill="none" stroke-width="6" stroke-linejoin="round"/><ellipse cx="-15" cy="18" rx="9" ry="7"/><ellipse cx="10" cy="12" rx="9" ry="7"/>'
    return f'<g fill="{INK}">{"".join(out)}</g><circle r="39" fill="{CREAM}"/><g fill="{INK}" stroke="{INK}">{note}</g>'


def sliders(card):
    """Glassdeck: an equalizer."""
    card.style("@keyframes slide{0%,100%{transform:translateY(0)}50%{transform:translateY(var(--d))}}.s{animation:slide 4s ease-in-out infinite}")
    out = []
    for i, (y, move, secs) in enumerate([(18, -22, 3.6), (-24, 20, 4.4), (-44, 26, 3.2), (-6, -24, 4.8), (30, -30, 4.0)]):
        x = -68 + i * 34
        out.append(f'<path d="M{x}-72V72" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>'
                   f'<rect class="s" x="{x - 14}" y="{y - 10}" width="28" height="20" rx="7" fill="{CREAM}" stroke="{INK}" stroke-width="6" '
                   f'style="--d:{move}px;animation-duration:{secs}s"/>')
    return "".join(out)


def reel(card, words=("word", "by", "word")):
    """Promptreel: a phone video with one word on screen at a time."""
    n = len(words)
    card.style(f"@keyframes w{n}{{0%,{100 / n:.1f}%{{opacity:1}}{100 / n + 0.1:.1f}%,100%{{opacity:0}}}}"
               f".w{{opacity:0;animation:w{n} {n * 0.75:.2f}s steps(1) infinite}}"
               "@keyframes go{from{transform:scaleX(0)}to{transform:scaleX(1)}}.g{animation:go 4.5s linear infinite}"
               "@media (prefers-reduced-motion:reduce){.w0{opacity:1}}")
    out = [f'<rect x="-52" y="-92" width="104" height="184" rx="20" fill="{INK}"/>']
    for i, word in enumerate(words):
        markup, _ = card.glyphs(word, 0, 10, 34, CREAM, face="display", anchor="middle",
                                attrs=f' class="w w{i}" style="animation-delay:{i * 0.75 - n * 0.75:.2f}s"')
        out.append(markup)
    out.append(f'<rect x="-34" y="66" width="68" height="6" rx="3" fill="#4A4E5A"/>'
               f'<g transform="translate(-34 66)"><rect class="g" width="68" height="6" rx="3" fill="{PINK}"/></g>')
    return "".join(out)


def terminal(card, command=">", width=176, size=40):
    """Colab CLI: a Windows terminal."""
    card.style("@keyframes blink{50%{opacity:0}}.c{animation:blink 1.1s steps(1) infinite}")
    x, h = -width / 2, 128
    markup, w = card.glyphs(command, x + 18, 34, size, CREAM, face="mono")
    signs = "".join(f'<g transform="translate({width / 2 - 20 - 24 * k} {-h / 2 + 16})">{p}</g>' for k, p in enumerate(
        ('<path d="M-5-5L5 5M5-5L-5 5"/>', '<rect x="-5" y="-5" width="10" height="10"/>', '<path d="M-5 0H5"/>')))
    return (f'<rect x="{x}" y="{-h / 2}" width="{width}" height="{h}" rx="14" fill="{INK}"/>'
            f'<path d="M{x + 14} {-h / 2 + 32}H{-x - 14}" stroke="#3A3E49" stroke-width="2"/>'
            f'<g fill="none" stroke="{CREAM}" stroke-width="2.6">{signs}</g>{markup}'
            f'<rect class="c" x="{x + 18 + w + size * 0.18:.1f}" y="{34 - size * 0.72:.1f}" width="{size * 0.56:.1f}" height="{size * 0.86:.1f}" fill="{YELLOW}"/>')


def ticket(card):
    """The zoo: a ticket with a paw."""
    shape = ("M-84-46H84A12 12 0 0 1 84-46V-18A18 18 0 0 0 84 18V46H-84V18A18 18 0 0 0-84-18Z")
    toes = "".join(f'<ellipse cx="{x}" cy="{y}" rx="7.5" ry="10.5" transform="rotate({r} {x} {y})"/>'
                   for x, y, r in ((-24, -8, -28), (-9, -21, -8), (9, -21, 8), (24, -8, 28)))
    pad = '<path d="M0-6C13-6 25 10 21 21C17 31 7 24 0 24C-7 24-17 31-21 21C-25 10-13-6 0-6Z"/>'
    return (f'<path d="{shape}" fill="{INK}" stroke="{INK}" stroke-width="12" stroke-linejoin="round"/>'
            f'<path d="M50-40V40" stroke="{GREEN}" stroke-width="4" stroke-dasharray="7 7"/>'
            f'<g fill="{CREAM}" transform="translate(-16 0) scale(1.18)">{toes}{pad}</g>')


def fly(card, stripe=LIME):
    """Wiredfly: the fly, seen from above, head up."""
    card.style("@keyframes flap{0%,88%,100%{transform:rotate(0)}91%,97%{transform:rotate(var(--f))}94%{transform:rotate(0)}}"
               ".f{transform-origin:0 -10px;animation:flap 3.4s linear infinite}")
    legs = "M16-26L46-46L54-80M24-10L70-20L98 6M18 10L70 44L92 100"
    wing = "M9-14C62-44 122 20 82 92C66 118 26 74 9-14Z"
    veins = "M18-4C50 10 74 42 76 78M16 4C34 28 46 52 50 76"
    side = (f'<path d="{legs}" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>')
    wings = "".join(f'<g transform="scale({s} 1)"><g class="f" style="--f:-5deg"><path d="{wing}" fill="{CREAM}" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/>'
                    f'<path d="{veins}" fill="none" stroke="{INK}" stroke-width="3" stroke-linecap="round"/></g></g>' for s in (1, -1))
    body = (f'<ellipse cy="52" rx="27" ry="45" fill="{INK}"/>'
            f'<path d="M-24 42Q0 53 24 42M-25 60Q0 71 25 60M-19 77Q0 87 19 77" fill="none" stroke="{stripe}" stroke-width="6"/>'
            f'<ellipse cy="-10" rx="27" ry="31" fill="{INK}"/><ellipse cy="-54" rx="24" ry="18" fill="{INK}"/>')
    eyes = "".join(f'<ellipse cx="{s * 20}" cy="-55" rx="13" ry="16" transform="rotate({s * 14} {s * 20} -55)" fill="{CORAL}" stroke="{INK}" stroke-width="5"/>' for s in (1, -1))
    return f'{side}<g transform="scale(-1 1)">{side}</g>{wings}{body}{eyes}'


def wire(card, path, length, name, width=8, pulse=CORAL, seconds=2.6):
    """A cable with a pulse that runs along it."""
    card.style(f"@keyframes {name}{{from{{stroke-dashoffset:26}}to{{stroke-dashoffset:-{length}}}}}.{name}{{animation:{name} {seconds}s linear infinite}}")
    return (f'<path d="{path}" fill="none" stroke="{INK}" stroke-width="{width}" stroke-linecap="round"/>'
            f'<path class="{name}" d="{path}" fill="none" stroke="{pulse}" stroke-width="{width}" stroke-linecap="round" stroke-dasharray="26 {length * 2}" stroke-dashoffset="26"/>')


# ---------------------------------------------------------------- cards

def stickers(card, x0, y0, size, gap):
    k = size / 200
    items = [
        (LIME, lambda c: place(wire(c, "M0-70C0-128 70-92 150-150", 230, "p1", width=7) + fly(c), -4, 12, 0.72, -14)),
        (TANGERINE, lambda c: place(ring(c, 32), 0, 0, 0.92)),
        (SKY, lambda c: place(sliders(c), 0, 0, 0.92)),
        (PINK, lambda c: place(reel(c), 0, 0, 0.88, 8)),
        (YELLOW, lambda c: place(terminal(c, ">", 164, 46), 0, 0, 0.92, -5)),
        (GREEN, lambda c: place(ticket(c), 0, 0, 0.84, -12)),
    ]
    for i, (color, draw) in enumerate(items):
        x, y = x0 + (i % 3) * (size + gap), y0 + (i // 3) * (size + gap)
        clip = f"k{i}"
        card.add(f'<clipPath id="{clip}"><rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{size * 0.17:.0f}"/></clipPath>'
                 f'<g clip-path="url(#{clip})"><rect x="{x}" y="{y}" width="{size}" height="{size}" fill="{color}"/>'
                 f'{place(draw(card), x + size / 2, y + size / 2, round(k, 4))}</g>')


HERO = "Tanmay. Making random stuff I like. AI is peak ngl."


def hero(theme):
    t = THEMES[theme]
    c = Card(1200, 440, t["bg"], HERO)
    c.text("Tanmay", 54, 224, 160, t["text"], face="display", track=-3)
    c.text("Making random stuff I like.", 62, 306, 38, t["text"])
    c.text("AI is peak ngl.", 62, 356, 28, t["soft"])
    stickers(c, 1200 - 56 - 3 * 154 - 2 * 16, 58, 154, 16)
    return c


def hero_phone():
    t = THEMES["dark"]
    c = Card(600, 716, t["bg"], HERO)
    c.text("Tanmay", 38, 164, 150, t["text"], face="display", track=-3)
    c.text("Making random stuff I like.", 44, 236, 38, t["text"])
    c.text("AI is peak ngl.", 44, 286, 29, t["soft"])
    stickers(c, 44, 336, 160, 16)
    return c


def merged_label(counts):
    return f"{sum(counts.values())} pull requests merged into {len(counts)} open-source AI projects"


def ranked(counts, top):
    rows = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))
    head, tail = rows[:top], rows[top:]
    return [(NAMES.get(k.split("/")[1], k.split("/")[1]), n) for k, n in head], [(NAMES.get(k.split("/")[1], k.split("/")[1]), n) for k, n in tail]


def tail_text(tail):
    if not tail:
        return ""
    names = [n for n, _ in tail]
    if len(names) <= 4 and all(n == tail[0][1] for _, n in tail):
        joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        return f"{joined}: {tail[0][1]}{' each' if len(names) > 1 else ''}"
    return f"{sum(n for _, n in tail)} more in {len(tail)} other projects"


def bars(c, t, rows, x, y, name_w, bar_w, pitch, size):
    top = max(n for _, n in rows)
    for i, (name, n) in enumerate(rows):
        cy = y + i * pitch
        c.text(name, x, cy + size * 0.35, size, t["text"])
        length = max(6.0, bar_w * n / top)
        r = 4
        c.add(f'<path d="M{x + name_w} {cy - 9}h{length - r:.1f}a{r} {r} 0 0 1 {r} {r}v{18 - 2 * r}a{r} {r} 0 0 1 -{r} {r}h-{length - r:.1f}z" fill="{t["bar"]}"/>')
        c.text(str(n), x + name_w + length + 12, cy + size * 0.35, size, t["text"])


def merged(theme, counts):
    t = THEMES[theme]
    c = Card(1200, 440, t["bg"], merged_label(counts))
    c.text(str(sum(counts.values())), 50, 234, 236, t["text"], face="display", track=-6)
    c.lines(["pull requests merged into", f"{len(counts)} open-source AI projects"], 62, 306, 36, t["text"], leading=1.3)
    head, tail = ranked(counts, 7)
    bars(c, t, head, 626, 66, 256, 204, 44, 25)
    c.text(tail_text(tail), 626, 66 + 7 * 44 + 10, 21, t["soft"])
    return c


def merged_phone(counts):
    t = THEMES["dark"]
    c = Card(600, 760, t["bg"], merged_label(counts))
    c.text(str(sum(counts.values())), 34, 206, 210, t["text"], face="display", track=-5)
    c.lines(["pull requests merged into", f"{len(counts)} open-source AI projects"], 44, 268, 35, t["text"], leading=1.3)
    head, tail = ranked(counts, 7)
    bars(c, t, head, 44, 372, 288, 166, 48, 28)
    c.text(tail_text(tail), 44, 372 + 7 * 48 + 10, 21.5, t["soft"])
    return c


WIREDFLY = "Wiredfly. A real fruit fly's brain wiring, running live in your browser. Opens the live demo."


def button(c, label, x, y, size=30, pad=30, height=68):
    markup, w = c.glyphs(label, x + pad, y + height / 2 + size * 0.34, size, LIME)
    c.add(f'<rect x="{x}" y="{y}" width="{w + 2 * pad:.0f}" height="{height}" rx="{height / 2}" fill="{INK}"/>{markup}')
    return x + w + 2 * pad


def wiredfly():
    c = Card(1200, 470, LIME, WIREDFLY)
    c.text("Wiredfly", 54, 142, 118, INK, face="display", track=-2)
    c.lines(["A real fruit fly's brain wiring,", "running live in your browser."], 60, 206, 36, INK, leading=1.3)
    c.text("166,700 neurons, 25.6 million connections", 60, 306, 25, "#3F4A1B")
    end = button(c, "Open the live demo", 60, 350)
    c.add(wire(c, f"M{end:.0f} 384H{end + 60:.0f}C640 384 650 300 684 210C716 124 800 46 895 126", 700, "p2", width=9))
    c.add(place(fly(c), 958, 232, 1.6, -31))
    return c


def wiredfly_phone():
    c = Card(600, 760, LIME, WIREDFLY)
    c.text("Wiredfly", 40, 128, 116, INK, face="display", track=-2)
    c.lines(["A real fruit fly's brain wiring,", "running live in your browser."], 44, 190, 35, INK, leading=1.3)
    end = button(c, "Open the live demo", 44, 268, 32, 30, 72)
    c.add(wire(c, f"M{end:.0f} 304H{end + 26:.0f}C560 304 566 394 480 408C420 418 350 404 330 462", 400, "p2", width=9))
    c.add(place(fly(c), 300, 566, 1.42, 16))
    return c


def tile(color, title, rows, foot, label, icon, soft):
    c = Card(600, 340, color, label, margin=7)
    c.text(title, 38, 92, 66, INK, face="display", track=-1)
    c.lines(rows, 42, 146, 29, INK, leading=1.28)
    c.text(foot, 42, 302, 24, soft)
    c.add(icon(c))
    return c


def tiles():
    return {
        "beatring": tile(TANGERINE, "Beatring", ["Turns a song into a", "video with a ring of", "bars that follows it."], "Python",
                         "Beatring. Turns a song into a video with a ring of bars that follows it. Python.",
                         lambda c: place(ring(c, 44), 462, 196, 1.22), "#5A2A08"),
        "glassdeck": tile(SKY, "Glassdeck", ["An offline music", "player for Android", "with an equalizer."], "Kotlin",
                          "Glassdeck. An offline music player for Android with an equalizer. Kotlin.",
                          lambda c: place(sliders(c), 462, 196, 1.12), "#16405F"),
        "promptreel": tile(PINK, "Promptreel", ["Turns a prompt into", "a short video with", "voice and subtitles."], "TypeScript",
                           "Promptreel. Turns a prompt into a short video with voice and subtitles. TypeScript.",
                           lambda c: place(reel(c), 484, 188, 1.18, 7), "#6B1F35"),
        "colab-cli-win": tile(YELLOW, "Colab CLI", ["Google's Colab CLI,", "ported to Windows.", "No WSL, no Docker."], "Python, unofficial",
                              "Colab CLI for Windows. An unofficial port of Google's Colab CLI. No WSL, no Docker. Python.",
                              lambda c: place(terminal(c, "colab", 196, 36), 474, 210, 1.0, -5), "#5B4700"),
    }


# ---------------------------------------------------------------- numbers

def fetch():
    """How many pull requests of this account were merged, by project (its own repositories left out)."""
    counts, page = Counter(), 1
    while True:
        url = f"https://api.github.com/search/issues?q=is:pr+is:merged+author:{USER}+-user:{USER}&per_page=100&page={page}"
        request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-cards"})
        if os.environ.get("GITHUB_TOKEN"):
            request.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
        with urllib.request.urlopen(request, timeout=30) as reply:
            data = json.load(reply)
        if data.get("incomplete_results"):
            raise SystemExit("GitHub returned incomplete results, try again later")
        counts.update(item["repository_url"].split("/repos/")[1] for item in data["items"])
        if page * 100 >= data["total_count"]:
            break
        page += 1
    if sum(counts.values()) != data["total_count"]:
        raise SystemExit(f"counted {sum(counts.values())}, GitHub says {data['total_count']}")
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower())))


def main():
    store = HERE / "counts.json"
    if "--refresh" in sys.argv:
        store.write_text(json.dumps(fetch(), indent=1) + "\n", encoding="utf-8", newline="\n")
    counts = json.loads(store.read_text(encoding="utf-8"))
    cards = {"hero-dark": hero("dark"), "hero-light": hero("light"), "hero-phone": hero_phone(),
             "merged-dark": merged("dark", counts), "merged-light": merged("light", counts), "merged-phone": merged_phone(counts),
             "wiredfly": wiredfly(), "wiredfly-phone": wiredfly_phone(), **tiles()}
    (ROOT / "assets").mkdir(exist_ok=True)
    for name, card in cards.items():
        (ROOT / "assets" / f"{name}.svg").write_text(card.svg(), encoding="utf-8", newline="\n")
    readme = ROOT / "README.md"
    if readme.exists():
        old = readme.read_text(encoding="utf-8")
        new = re.sub(r'alt="\d+ pull requests merged into \d+ open-source AI projects"', f'alt="{merged_label(counts)}"', old)
        if new != old:
            readme.write_text(new, encoding="utf-8", newline="\n")
    print(merged_label(counts))


if __name__ == "__main__":
    main()
