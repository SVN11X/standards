"""Draw every image of docs/images/ in one style.

The style (colors, sizes, icons) is docs/images/style.yml and the content of each image is docs/images/diagrams.yml.
The official icons of products are docs/images/brands/, unchanged, and docs/images/brands.yml says where each one comes from.
An image is never edited by hand: change one of those files and build again.

Another repository keeps only its own diagrams.yml and the images. The style and the official icons come from here.

Usage: python scripts/diagrams.py build
       python scripts/diagrams.py check
       python scripts/diagrams.py build --folder ../another-repository/docs/images
"""
import argparse
import base64
import hashlib
import struct
import sys
import unicodedata
from html import escape
from pathlib import Path

import yaml

IMAGES = Path(__file__).resolve().parents[1] / "docs" / "images"
LANGUAGES = ("es", "en")
# Widths of Helvetica in thousandths of the font size, from space to ~. They keep a text inside its card on any machine.
WIDTHS = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278] + [556] * 10 + [
    278, 278, 584, 584, 584, 556, 1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556, 333, 556, 556, 500, 556, 556,
    278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334,
    260, 334, 584]
CARD_TOP = 84
ICON = 92
CAPTURE = {"es": "Captura propia,", "en": "Our own screenshot,"}


class DiagramError(ValueError):
    """A diagram that does not follow the style."""


def text_width(text: str, size: int, bold: bool = False, mono: bool = False) -> float:
    if mono:
        return len(text) * size * 0.602
    letters = [c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)]
    total = sum(WIDTHS[ord(c) - 32] if 32 <= ord(c) < 127 else 611 for c in letters)
    return total * size / 1000 * (1.08 if bold else 1)


class Canvas:
    def __init__(self, style: dict, lang: str, alt: str, title: str):
        self.style, self.lang, self.alt = style, lang, alt
        self.c, self.t = style["canvas"], style["text"]
        self.parts: list[str] = []
        self.text(self.c["width"] / 2, 54, title, "title", bold=True, room=self.c["width"] - 2 * self.c["margin"])

    def pick(self, group: str, name: str) -> dict:
        if name not in self.style[group]:
            raise DiagramError(f"{group} has no '{name}'. Use one of: {', '.join(self.style[group])}")
        return self.style[group][name]

    def text(self, x, y, text, size, bold=False, color=None, anchor="middle", room=None, mono=False):
        px = self.t[size]
        needs = text_width(text, px, bold, mono)
        if room is not None and needs > room:
            raise DiagramError(f"'{text}' needs {needs:.0f} px and has {room:.0f}. Shorten it")
        self.parts.append(f'<text x="{x:g}" y="{y:g}" font-family="{self.t["mono" if mono else "font"]}" font-size="{px}" '
                          f'font-weight="{700 if bold else 400}" fill="{color or self.t["color"]}" text-anchor="{anchor}">'
                          f'{escape(text)}</text>')

    def box(self, x, y, w, h, fill, border=None):
        line = f' stroke="{border}" stroke-width="2"' if border else ""
        self.parts.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{self.c["radius"]}" fill="{fill}"{line}/>')

    def icon(self, x, y, name, color):
        self.lines(self.pick("icons", name)["draw"], color, f' transform="translate({x:g} {y:g})"')

    def brand(self, x, y, name):
        """The official icon of a product, byte by byte, so its shape and colors stay as its owner drew them."""
        data = base64.b64encode(self.pick("brands", name)["svg"]).decode()
        self.parts.append(f'<image x="{x - ICON / 2:g}" y="{y - ICON / 2:g}" width="{ICON}" height="{ICON}" '
                          f'href="data:image/svg+xml;base64,{data}"/>')

    def lines(self, drawing, color, extra=""):
        self.parts.append(f'<g{extra} fill="none" stroke="{color}" stroke-width="{self.style["stroke"]}" '
                          f'stroke-linecap="round" stroke-linejoin="round">{drawing}</g>')

    def arrow(self, x1, y1, x2, y2, role="neutral"):
        """A straight horizontal or vertical arrow with its point at the end."""
        dx, dy = (x2 > x1) - (x2 < x1), (y2 > y1) - (y2 < y1)
        head = (f"M{x2 - 10 * dx - 10 * dy:g} {y2 - 10 * dy - 10 * dx:g} L{x2:g} {y2:g} "
                f"L{x2 - 10 * dx + 10 * dy:g} {y2 - 10 * dy + 10 * dx:g}")
        self.lines(f'<path d="M{x1:g} {y1:g} L{x2:g} {y2:g} {head}"/>', self.pick("roles", role)["line"])

    def wrap(self, text, room):
        """The detail of a card in one line, or in two of similar length."""
        words, size = text.split(), self.t["detail"]
        if text_width(text, size) <= room:
            return [text]
        splits = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
        best = min(splits, key=lambda rows: max(text_width(row, size) for row in rows), default=(text,))
        if max(text_width(row, size) for row in best) > room:
            raise DiagramError(f"'{text}' does not fit in two lines. Shorten it")
        return list(best)

    def card_height(self, cards, width):
        return 176 + 30 * max(len(self.wrap(card[self.lang][1], width - 20)) for card in cards)

    def card(self, x, y, w, h, card, number=None):
        product = card.get("brand")
        role, middle = self.pick("roles", "neutral" if product else card["role"]), x + w / 2
        label, detail = card[self.lang]
        if product:
            name = self.pick("brands", product)["name"]
            if name not in (label, detail):
                raise DiagramError(f"The card of '{product}' must show its full name, '{name}'")
            self.box(x, y, w, h, self.c["surface"], self.c["border"])
            self.brand(middle, y + 70, product)
        else:
            self.box(x, y, w, h, role["fill"])
            self.icon(middle, y + 70, card["icon"], role["line"])
        self.text(middle, y + 152, label, "label", bold=True, room=w - 20)
        for i, row in enumerate(self.wrap(detail, w - 20)):
            self.text(middle, y + 186 + 30 * i, row, "detail", color=self.t["soft"], room=w - 20)
        if number:
            self.parts.append(f'<circle cx="{x + 30:g}" cy="{y + 32:g}" r="18" fill="{role["line"]}"/>')
            self.text(x + 30, y + 41, str(number), "detail", bold=True, color=self.c["surface"])

    def idea_row(self, x, y, w, text, fill=None, bold=False):
        """A row that is not a folder: a dot and plain letters."""
        if fill:
            self.box(x, y, w, 40, fill)
        self.parts.append(f'<circle cx="{x + 22:g}" cy="{y + 20:g}" r="6" fill="{self.t["soft"]}"/>')
        self.text(x + 42, y + 28, text, "detail", bold=bold, anchor="start", room=w - 50)

    def folder_row(self, x, y, w, name, fill=None, look=False):
        if fill:
            self.box(x, y, w, 42, fill)
        color = self.pick("roles", "highlight" if look else "neutral")["line"]
        self.parts.append(f'<path d="M{x + 8:g} {y + 9:g} h10 l5 5 h15 v19 h-30 z" fill="{color}"/>')
        self.text(x + 44, y + 30, name, "detail", bold=look, anchor="start", mono=True, room=w - 48)

    def finish(self, height):
        width = self.c["width"]
        return "\n".join([
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height:g}" role="img" aria-labelledby="t">',
            f'<title id="t">{escape(self.alt)}</title>',
            f'<rect width="{width}" height="{height:g}" rx="{self.c["radius"]}" fill="{self.c["background"]}"/>',
            *self.parts, "</svg>", ""])


def cards(canvas: Canvas, spec: dict, ordered: bool) -> float:
    items = spec["cards"]
    if len(items) not in ((2, 3) if ordered else (2, 3, 4, 6)):
        raise DiagramError(f"This format does not hold {len(items)} cards")
    c = canvas.c
    columns = 3 if len(items) in (3, 6) else 2
    width = (c["width"] - 2 * c["margin"] - (columns - 1) * c["gap"]) / columns
    height = canvas.card_height(items, width)
    for i, item in enumerate(items):
        x, y = c["margin"] + (i % columns) * (width + c["gap"]), CARD_TOP + (i // columns) * (height + c["margin"])
        canvas.card(x, y, width, height, item, i + 1 if ordered else None)
        if ordered and i:
            canvas.arrow(x - c["gap"] + 7, y + height / 2, x - 7, y + height / 2)
    rows = -(-len(items) // columns)
    return CARD_TOP + rows * height + (rows - 1) * c["margin"] + c["margin"]


def folders(canvas: Canvas, spec: dict) -> float:
    """Three places and the folders inside each one."""
    c, rule = canvas.c, canvas.pick("roles", "rule")
    if len(spec["cards"]) != 3:
        raise DiagramError("Folders shows three places")
    width = (c["width"] - 2 * c["margin"] - 2 * c["gap"]) / 3
    top = CARD_TOP + 104
    height = 208 + 48 * max(len(place["rows"]) for place in spec["cards"])
    for i, place in enumerate(spec["cards"]):
        x = c["margin"] + i * (width + c["gap"])
        canvas.box(x, CARD_TOP, width, height, rule["fill"])
        canvas.icon(x + width / 2, CARD_TOP + 66, place["icon"], rule["line"])
        canvas.text(x + width / 2, top + 42, place["name"], "label", bold=True, room=width - 20)
        canvas.text(x + width / 2, top + 74, place[canvas.lang], "detail", color=canvas.t["soft"], room=width - 20)
        for k, row in enumerate(place["rows"]):
            canvas.folder_row(x + 8, top + 94 + 48 * k, width - 16, row, c["surface"])
    return CARD_TOP + height + c["margin"]


def cycle(canvas: Canvas, spec: dict) -> float:
    """Three steps, and a check that lets the result out or sends it back to the third step."""
    c, steps, lang = canvas.c, spec["cards"], canvas.lang
    if len(steps) != 3:
        raise DiagramError("A cycle has three cards, a check and a result")
    width = (c["width"] - 2 * c["margin"] - 2 * c["gap"]) / 3
    height = canvas.card_height([*steps, spec["check"], spec["result"]], width)
    left, right = c["margin"], c["margin"] + 2 * (width + c["gap"])
    for i, step in enumerate(steps):
        x = c["margin"] + i * (width + c["gap"])
        canvas.card(x, CARD_TOP, width, height, step, i + 1)
        if i:
            canvas.arrow(x - c["gap"] + 7, CARD_TOP + height / 2, x - 7, CARD_TOP + height / 2)
    top, bottom = CARD_TOP + height, CARD_TOP + height + 100
    canvas.card(right, bottom, width, height, spec["check"], 4)
    canvas.card(left, bottom, width, height, spec["result"])
    canvas.arrow(right + width - 50, top + 10, right + width - 50, bottom - 10)
    canvas.arrow(right + 50, bottom - 10, right + 50, top + 10, "problem")
    canvas.text(right + 30, top + 58, spec["back"][lang], "detail", bold=True, color=canvas.pick("roles", "problem")["line"], anchor="end")
    canvas.arrow(right - 10, bottom + height / 2, left + width + 10, bottom + height / 2, "ok")
    canvas.text((left + width + right) / 2, bottom + height / 2 - 18, spec["pass"][lang], "detail", bold=True, color=canvas.pick("roles", "ok")["line"])
    return bottom + height + c["margin"]


def before_after(canvas: Canvas, spec: dict) -> float:
    """The same two places with the problem and without it. A row that starts with * is the one to look at."""
    c, y = canvas.c, CARD_TOP
    side, inner = 190, 290
    if spec.get("marker", "folder") not in ("folder", "dot"):
        raise DiagramError("The marker of before-after is folder or dot")
    dots = spec.get("marker") == "dot"
    for key, role, icon in (("before", "problem", "failed"), ("after", "ok", "approved")):
        part, colors = spec[key][canvas.lang], canvas.pick("roles", role)
        if len(part["places"]) != 2:
            raise DiagramError("Before and after show two places each")
        height = 100 + 48 * max(len(place["rows"]) for place in part["places"])
        canvas.box(c["margin"], y, c["width"] - 2 * c["margin"], height, colors["fill"])
        canvas.icon(c["margin"] + side / 2, y + height / 2 - 22, icon, colors["line"])
        canvas.text(c["margin"] + side / 2, y + height / 2 + 56, part["label"], "label", bold=True, color=colors["line"], room=side - 10)
        for i, place in enumerate(part["places"]):
            x = c["margin"] + side + i * (inner + 15)
            canvas.box(x, y + 15, inner, height - 30, c["surface"], c["border"])
            canvas.text(x + 18, y + 50, place["name"], "detail", bold=True, anchor="start", room=inner - 36)
            for k, row in enumerate(place["rows"]):
                look = row.startswith("*")
                fill = canvas.pick("roles", "highlight")["fill"] if look else None
                (canvas.idea_row if dots else canvas.folder_row)(x + 10, y + 68 + 48 * k, inner - 20, row.lstrip("*"), fill, look)
        y += height + c["margin"]
    return y


def palette(canvas: Canvas, spec: dict) -> float:
    """The style itself: what each color and each icon means. Only the style guide uses it."""
    style, lang, y = canvas.style, canvas.lang, CARD_TOP
    for i, role in enumerate(style["roles"].values()):
        x, top = 20 + 410 * (i % 2), y + 72 * (i // 2)
        canvas.box(x, top, 390, 60, role["fill"], role["line"])
        canvas.parts.append(f'<circle cx="{x + 34}" cy="{top + 30}" r="15" fill="{role["line"]}"/>')
        canvas.text(x + 66, top + 39, role[lang], "detail", anchor="start", room=310)
    y += 72 * -(-len(style["roles"]) // 2) + 16
    return grid(canvas, y, 4, [(name, icon[lang]) for name, icon in style["icons"].items() if icon.get("group") is None], canvas.icon)


def catalog(canvas: Canvas, spec: dict) -> float:
    """The icons of one group of style.yml, or the official ones of brands.yml."""
    if spec["group"] == "brands":
        found = [(name, brand["name"]) for name, brand in canvas.style["brands"].items()]
        return grid(canvas, CARD_TOP, 3, found, lambda x, y, name, _: canvas.brand(x, y, name))
    found = [(name, icon[canvas.lang]) for name, icon in canvas.style["icons"].items() if icon.get("group") == spec["group"]]
    if not found:
        raise DiagramError(f"No icon belongs to the group '{spec['group']}'")
    return grid(canvas, CARD_TOP, 4, found, canvas.icon)


def capture(canvas: Canvas, spec: dict) -> float:
    """A real screenshot of our own, in the frame of the other images, with a line that says what it is and its date."""
    if not spec.get("date"):
        raise DiagramError("A capture needs its date")
    c, png = canvas.c, canvas.style["captures"].get(spec["file"])
    if not png or png[:8] != b"\x89PNG\r\n\x1a\n":
        raise DiagramError(f"captures/{spec['file']}.png is missing or is not a PNG")
    wide, high = struct.unpack(">II", png[16:24])
    width = c["width"] - 2 * c["margin"]
    height = round(width * high / wide)
    canvas.parts.append(f'<image x="{c["margin"]}" y="{CARD_TOP}" width="{width}" height="{height}" '
                        f'href="data:image/png;base64,{base64.b64encode(png).decode()}"/>')
    canvas.parts.append(f'<rect x="{c["margin"]}" y="{CARD_TOP}" width="{width}" height="{height}" fill="none" stroke="{c["border"]}" stroke-width="2"/>')
    canvas.text(c["width"] / 2, CARD_TOP + height + 38, f"{CAPTURE[canvas.lang]} {spec['date']}", "detail", color=canvas.t["soft"], room=width)
    return CARD_TOP + height + 60


def grid(canvas: Canvas, y: float, columns: int, found: list, put) -> float:
    """Boxes with an icon and its name."""
    c, step = canvas.c, 820 / columns
    for i, (name, text) in enumerate(found):
        x, top, width = c["margin"] + step * (i % columns), y + 166 * (i // columns), step - 20
        canvas.box(x, top, width, 150, c["surface"], c["border"])
        put(x + width / 2, top + 60, name, canvas.pick("roles", "neutral")["line"])
        canvas.text(x + width / 2, top + 134, text, "detail", room=width - 10)
    return y + 166 * -(-len(found) // columns) + 4


FORMATS = {
    "steps": lambda canvas, spec: cards(canvas, spec, ordered=True),
    "compare": lambda canvas, spec: cards(canvas, spec, ordered=False),
    "folders": folders,
    "before-after": before_after,
    "cycle": cycle,
    "palette": palette,
    "catalog": catalog,
    "capture": capture,
}


def draw(style: dict, spec: dict, lang: str) -> str:
    if spec["format"] not in FORMATS:
        raise DiagramError(f"No format '{spec['format']}'. Use one of: {', '.join(FORMATS)}")
    canvas = Canvas(style, lang, spec["alt"][lang], spec["title"][lang])
    return canvas.finish(FORMATS[spec["format"]](canvas, spec))


def load(folder: Path) -> tuple[dict, dict]:
    if not (folder / "diagrams.yml").is_file():
        raise DiagramError(f"{folder} has no diagrams.yml. Write there the content of its images")
    home = folder if (folder / "style.yml").is_file() else IMAGES
    style, content, brands = (yaml.safe_load(path.read_text(encoding="utf-8")) for path in (home / "style.yml", folder / "diagrams.yml", home / "brands.yml"))
    style["brands"] = {name: {**brand, "svg": official(home, name, brand, brands["sources"])} for name, brand in brands["icons"].items()}
    style["captures"] = {path.stem: path.read_bytes() for path in sorted((folder / "captures").glob("*.png"))}
    return style, content


def official(folder: Path, name: str, brand: dict, sources: dict) -> bytes:
    """The file of an official icon. It stops when nobody wrote where it comes from or when it is not the original."""
    source = sources.get(brand.get("source"), {})
    missing = [key for key in ("owner", "page", "terms", "license", "checked") if not source.get(key)]
    if missing:
        raise DiagramError(f"The icon '{name}' has no {', '.join(missing)} in the sources of brands.yml")
    path = folder / "brands" / f"{name}.svg"
    if not path.is_file():
        raise DiagramError(f"brands/{name}.svg is missing")
    svg = path.read_bytes()
    if hashlib.sha256(svg).hexdigest() != brand.get("sha256"):
        raise DiagramError(f"brands/{name}.svg is not the original file of its owner. Download it again")
    return svg


def render(folder: Path) -> dict[str, str]:
    style, content = load(folder)
    out = {}
    for name, spec in content["diagrams"].items():
        for lang in LANGUAGES:
            try:
                out[f"{name}.{lang}.svg"] = draw(style, spec, lang)
            except DiagramError as error:
                raise DiagramError(f"{name} ({lang}): {error}") from error
    return out


def problems(folder: Path) -> list[str]:
    """Images that differ from what the program draws, and images nobody declared."""
    expected = render(folder)
    known = load(folder)[0]["brands"]
    pending = {f"{name}.{lang}.svg" for name in load(folder)[1].get("pending") or [] for lang in LANGUAGES}
    found = {path.name: path.read_text(encoding="utf-8") for path in folder.glob("*.svg")}
    out = [f"{name}: is missing. Run: python scripts/diagrams.py build" for name in expected if name not in found]
    out += [f"{name}: is not what style.yml and diagrams.yml give. Run: python scripts/diagrams.py build"
            for name, text in expected.items() if name in found and found[name] != text]
    out += [f"{name}: was not drawn by the program. Add it to diagrams.yml" for name in sorted(found) if name not in expected and name not in pending]
    out += [f"{name}: is in pending but is drawn already or does not exist" for name in sorted(pending) if name in expected or name not in found]
    used = {spec.get("file") for spec in load(folder)[1]["diagrams"].values()}
    out += [f"captures/{path.name}: no image uses it" for path in sorted((folder / "captures").glob("*.png")) if path.stem not in used]
    out += [f"brands/{path.name}: is not in brands.yml. Write where it comes from" for path in sorted((folder / "brands").glob("*.svg")) if path.stem not in known]
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("build", "check"))
    parser.add_argument("--folder", type=Path, default=IMAGES)
    args = parser.parse_args()
    try:
        if args.command == "build":
            images = render(args.folder)
            for name, text in images.items():
                (args.folder / name).write_text(text, encoding="utf-8", newline="\n")
            print(f"{len(images)} images drawn")
            return 0
        found = problems(args.folder)
    except DiagramError as error:
        found = [str(error)]
    print("\n".join(found) or "Every image follows the style")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
