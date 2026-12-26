"""Draw the profile banner and project cards from content.json.

    pip install -r scripts/requirements.txt
    python scripts/build_assets.py

GitHub does not load web fonts inside images, so all text is converted to
outlines. Fonts are downloaded from Google Fonts on the first run and cached in
scripts/.fonts.
"""

import json
import math
import urllib.request
from html import escape
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

SCRIPTS = Path(__file__).resolve().parent
ASSETS = SCRIPTS.parent / "assets"
FONT_CACHE = SCRIPTS / ".fonts"
FONT_BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/"

# Fraunces and Outfit are the website's fonts. Neither has Cyrillic letters, so
# the Russian images use the closest matches that do.
FONTS = {
    "en": {
        "display": ("fraunces/Fraunces%5BSOFT%2CWONK%2Copsz%2Cwght%5D.ttf", {"wght": 500, "opsz": 100}),
        "title": ("fraunces/Fraunces%5BSOFT%2CWONK%2Copsz%2Cwght%5D.ttf", {"wght": 500, "opsz": 30}),
        "text": ("outfit/Outfit%5Bwght%5D.ttf", {"wght": 400}),
    },
    "ru": {
        "display": ("playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf", {"wght": 500}),
        "title": ("playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf", {"wght": 500}),
        "text": ("onest/Onest%5Bwght%5D.ttf", {"wght": 400}),
    },
}

BG = "#141210"
SURFACE = "#211e1a"
LINE = "#3a352e"
INK = "#f4efe6"
MUTED = "#c3b7a6"
ACCENT = "#e6c79a"


class Font:
    def __init__(self, source, variations):
        path = FONT_CACHE / source.split("/")[0]
        if not path.exists():
            FONT_CACHE.mkdir(exist_ok=True)
            with urllib.request.urlopen(FONT_BASE + source) as response:
                path.write_bytes(response.read())
        face = hb.Face(hb.Blob.from_file_path(str(path)))
        self.upem = face.upem
        self.font = hb.Font(face)
        self.font.set_variations(variations)

    def _shape(self, text):
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(self.font, buffer)
        if any(info.codepoint == 0 for info in buffer.glyph_infos):
            raise ValueError(f"The font has no glyph for part of: {text!r}")
        return buffer

    def width(self, text, size):
        advance = sum(p.x_advance for p in self._shape(text).glyph_positions)
        return advance * size / self.upem

    def draw(self, text, x, y, size, fill):
        scale = size / self.upem
        buffer = self._shape(text)
        pen = SVGPathPen(None, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        for info, pos in zip(buffer.glyph_infos, buffer.glyph_positions):
            origin = (x + pos.x_offset * scale, y - pos.y_offset * scale)
            self.font.draw_glyph_with_pen(
                info.codepoint, TransformPen(pen, (scale, 0, 0, -scale, *origin))
            )
            x += pos.x_advance * scale
        return f'<path fill="{fill}" d="{pen.getCommands()}"/>'

    def wrap(self, text, size, max_width, max_lines):
        lines = [""]
        for word in text.split():
            candidate = f"{lines[-1]} {word}".strip()
            if self.width(candidate, size) <= max_width:
                lines[-1] = candidate
            else:
                lines.append(word)
        if len(lines) > max_lines:
            raise ValueError(f"Needs {len(lines)} lines, only {max_lines} fit: {text!r}")
        return lines


def rect(x, y, w, h, fill, r=3, opacity=1, stroke=None):
    extra = f' opacity="{opacity}"' if opacity != 1 else ""
    extra += f' stroke="{stroke}"' if stroke else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"{extra}/>'


def circle(x, y, r, fill, opacity=1):
    extra = f' opacity="{opacity}"' if opacity != 1 else ""
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"{extra}/>'


def svg(width, height, title, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">\n<title>{escape(title)}</title>\n'
        + "\n".join(body)
        + "\n</svg>\n"
    )


def pluck_keyframes(ring=1.8, period=10.0, half_wave=0.075):
    """A plucked string: the wave flips sign and fades, then rests until the next loop.

    It never reaches scaleY(0), because browsers stop drawing the string there.
    """
    frames = ["0%{transform:scaleY(.01)}"]
    for i in range(1, int(ring / half_wave)):
        t = i * half_wave
        amplitude = (1 if i % 2 else -1) * math.exp(-2.4 * t)
        frames.append(f"{t / period * 100:.2f}%{{transform:scaleY({amplitude:.3f})}}")
    frames.append(f"{ring / period * 100:.2f}%,100%{{transform:scaleY(.01)}}")
    return "".join(frames), period


def banner(copy, fonts, animated=True):
    """Four bass strings that double as a Gantt chart.

    The still version is for visitors who turn motion off. The README picks it
    with <picture>, because browsers ignore that setting inside an image.
    """
    width, height = 880, 330
    top, gap = 206, 29
    keyframes, period = pluck_keyframes()
    motion = f"animation:pluck {period:g}s linear infinite" if animated else ""
    body = [
        f"<style>.s{{transform:scaleY(.01);{motion}}}"
        + (f"@keyframes pluck{{{keyframes}}}" if animated else "")
        + "</style>",
        f'<clipPath id="c"><rect width="{width}" height="{height}" rx="18"/></clipPath>',
        '<g clip-path="url(#c)">',
        rect(0, 0, width, height, BG, r=0),
    ]
    for x in range(110, width, 110):
        body.append(f'<path d="M{x} {top - 16}V{top + 3 * gap + 16}" stroke="{LINE}"/>')
    for i, thickness in enumerate((1.4, 2, 2.8, 3.8)):
        body.append(
            f'<g transform="translate(0 {top + i * gap})">'
            f'<path class="s" style="animation-delay:{1 + i * 0.4:.1f}s" d="M0 0Q{width // 2} 16 {width} 0" '
            f'fill="none" stroke="{MUTED}" stroke-opacity=".7" stroke-width="{thickness}" '
            'vector-effect="non-scaling-stroke"/></g>'
        )
    bars = [
        (0, 56, 150, "#f0a07c"),
        (1, 172, 142, "#e7b4c8"),
        (2, 276, 164, "#e6c79a"),
        (0, 386, 120, "#d6c86a"),
        (3, 442, 154, "#a8d48a"),
        (1, 552, 132, "#8eb6e8"),
        (2, 662, 162, "#7dcec4"),
    ]
    for string, x, w, color in bars:
        body.append(rect(x, top + string * gap - 8, w, 16, color, r=8))
    body += [
        fonts["display"].draw(copy["name"], 54, 100, 76, INK),
        fonts["text"].draw(copy["tagline"], 56, 148, 27, ACCENT),
        "</g>",
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="17.5" fill="none" stroke="{LINE}"/>',
    ]
    return svg(width, height, f"{copy['name']}. {copy['tagline']}", body)


def art_course(c):
    shapes = []
    for i, done in enumerate((1, 1, 0.45)):
        y = i * 23
        shapes += [circle(8, y + 8, 8, c, 1 if done == 1 else 0.35), rect(24, y + 4, 64, 8, c, 4, 0.25)]
        shapes.append(rect(24, y + 4, round(64 * done), 8, c, 4))
    return shapes


def art_kanban(c):
    columns = [(3, 0.35), (2, 0.65), (1, 1)]
    shapes = []
    for i, (cards, opacity) in enumerate(columns):
        shapes.append(rect(i * 31, 0, 26, 62, c, 5, 0.14))
        shapes += [rect(i * 31 + 4, 4 + n * 18, 18, 14, c, 3, opacity) for n in range(cards)]
    return shapes


def art_indexes(c):
    shapes = []
    for i, level in enumerate((40, 54, 30, 48)):
        shapes += [rect(i * 23, 0, 16, 62, c, 5, 0.18), rect(i * 23, 62 - level, 16, level, c, 5)]
    return shapes


def art_tasks(c):
    check = f'<path d="M7 13l5 5 9-10" fill="none" stroke="{BG}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
    return [
        rect(0, 0, 88, 27, c, 7),
        check,
        rect(30, 10, 46, 7, BG, 3.5, 0.55),
        rect(0, 35, 88, 27, c, 7, 0.22),
        rect(7, 41, 15, 15, "none", 4, stroke=c),
        rect(30, 45, 34, 7, c, 3.5, 0.7),
    ]


def art_gantt(c):
    rows = [(0, 38, 1), (20, 44, 0.75), (38, 30, 0.5), (52, 36, 0.3)]
    return [rect(x, i * 17, w, 11, c, 5.5, o) for i, (x, w, o) in enumerate(rows)]


def art_club(c):
    seats = [circle(round(44 + 25 * math.cos(a), 1), round(31 + 25 * math.sin(a), 1), 6.5, c, 0.45 + 0.09 * i)
             for i, a in enumerate(math.tau * n / 7 - math.pi / 2 for n in range(7))]
    return [*seats, circle(44, 31, 9, c)]


ART = {
    "leanforge-lms": art_course,
    "kangame": art_kanban,
    "lean-project-simulator": art_indexes,
    "boardly": art_tasks,
    "horizon": art_gantt,
    "pmi-moscow-club": art_club,
}


def card(item, copy, fonts):
    width, height, pad = 410, 196, 26
    body = [
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="16" fill="{SURFACE}" stroke="{LINE}"/>',
        f'<g transform="translate({width - pad - 88} {pad})">',
        *ART[item["id"]](item["accent"]),
        "</g>",
    ]
    title_size = 26
    while fonts["title"].width(copy["title"], title_size) > width - 2 * pad - 88 - 24:
        title_size -= 0.5
    body.append(fonts["title"].draw(copy["title"], pad, 66, title_size, INK))
    for i, line in enumerate(fonts["text"].wrap(copy["text"], 15.5, width - 2 * pad, 2)):
        body.append(fonts["text"].draw(line, pad, 118 + i * 22, 15.5, MUTED))
    body.append(fonts["text"].draw("  ·  ".join(item["tech"]), pad, 172, 13.5, item["accent"]))
    return svg(width, height, f"{copy['title']}. {copy['text']}", body)


def main():
    content = json.loads((SCRIPTS / "content.json").read_text(encoding="utf-8"))
    for lang, sources in FONTS.items():
        fonts = {role: Font(*source) for role, source in sources.items()}
        out = ASSETS / lang
        out.mkdir(parents=True, exist_ok=True)
        (out / "banner.svg").write_text(banner(content["banner"][lang], fonts), encoding="utf-8")
        still = banner(content["banner"][lang], fonts, animated=False)
        (out / "banner-still.svg").write_text(still, encoding="utf-8")
        for item in content["cards"]:
            (out / f"{item['id']}.svg").write_text(card(item, item[lang], fonts), encoding="utf-8")
        print(f"{lang}: {len(content['cards']) + 2} images")


if __name__ == "__main__":
    main()
