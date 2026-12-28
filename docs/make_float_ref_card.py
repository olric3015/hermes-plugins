"""Render docs/float-ref-card.png, the 1200x600 catalog card for float-ref.

    uv run --no-project --with "pillow>=10,<12" python docs/make_float_ref_card.py

The text on the card is the plugin's real ``@float:"0.1 + 0.2"`` expansion, produced by importing
``float-ref/floats.py``; its last row is wrapped at 72 characters with the continuation indented under
the row's text. Nothing on it depends on the time or the machine. Layout, colors, fonts and the safe
band (ink rows 132..468) are the ones ``make_card.py`` uses for aux-ledger.
"""

import importlib.util
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_card import ACCENT, BAND, BG, FG, H, MARGIN_X, MUTED, ROOT, RULE, W, _font  # noqa: E402

OUT = ROOT / "docs" / "float-ref-card.png"
WIDTH = 72  # mono 23 pt characters that fit between the margins
SAMPLE = "0.1 + 0.2"


def _floats():
    spec = importlib.util.spec_from_file_location("float_ref_card", ROOT / "float-ref" / "floats.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _lines() -> list:
    lines = []
    for row in _floats().expand(SAMPLE).splitlines():
        wrapped = textwrap.wrap(row.strip(), WIDTH - 2, subsequent_indent=" " * 10)
        lines += wrapped if not lines else ["  " + line for line in wrapped]
    assert len(lines) <= 7, lines
    return lines


def main() -> None:
    title = _font("sans", 60, [14, 700])
    tagline = _font("sans", 27, [14, 400])
    mono = _font("mono", 23, [500])
    lines = _lines()
    reference = f'@float:"{SAMPLE}"'

    ink = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ink)
    draw.text((MARGIN_X, 118), "float-ref", font=title, fill=FG)
    draw.text((MARGIN_X, 196), "Shows the model what a floating-point number really stores.",
              font=tagline, fill=MUTED)
    y = 256
    draw.text((MARGIN_X, y), reference, font=mono, fill=ACCENT)
    for i, line in enumerate(lines):
        y += 26
        assert len(line) <= WIDTH, line
        draw.text((MARGIN_X, y), line, font=mono, fill=MUTED if i == 0 else FG)

    left, top, right, bottom = ink.getbbox()
    assert BAND[0] <= top and bottom <= BAND[1], f"ink rows {top}..{bottom} leave the safe band {BAND}"
    assert MARGIN_X - 4 <= left and right <= W - MARGIN_X, f"ink columns {left}..{right} leave the margins"

    card = Image.new("RGBA", (W, H), BG)
    ImageDraw.Draw(card).rectangle((MARGIN_X, 244, W - MARGIN_X, 245), fill=RULE)
    card.alpha_composite(ink)
    card.convert("RGB").save(OUT, optimize=True)
    print(f"wrote {OUT} ink rows {top}..{bottom} columns {left}..{right}")
    print(reference)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
