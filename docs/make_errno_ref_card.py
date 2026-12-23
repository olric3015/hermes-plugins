"""Render docs/errno-ref-card.png, the 1200x600 catalog card for errno-ref.

    uv run --no-project --with "pillow>=10,<12" python docs/make_errno_ref_card.py

The text on the card is the plugin's real ``@errno:ECONNREFUSED`` expansion, produced by importing
``errno-ref/errnos.py``: its heading, number, Python and meaning rows, wrapped at 72 characters with
continuation lines indented under the row's text. Nothing on it depends on the time or the machine.
Layout, colors, fonts and the safe band (ink rows 132..468) are the ones ``make_card.py`` uses for
aux-ledger.
"""

import importlib.util
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_card import ACCENT, BAND, BG, FG, H, MARGIN_X, MUTED, ROOT, RULE, W, _font  # noqa: E402

OUT = ROOT / "docs" / "errno-ref-card.png"
WIDTH = 72  # mono 23 pt characters that fit between the margins
SAMPLE = "ECONNREFUSED"
ROWS = ("number", "Python", "meaning")


def _errnos():
    spec = importlib.util.spec_from_file_location("errno_ref_card", ROOT / "errno-ref" / "errnos.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _lines() -> list:
    out = _errnos().expand(SAMPLE).splitlines()
    assert out[0] == "ECONNREFUSED: Connection refused", out
    lines = [out[0]]
    for label in ROWS:
        row = next(line for line in out if line.startswith(f"  {label} "))
        lines += textwrap.wrap(row, WIDTH, initial_indent="", subsequent_indent=" " * 12,
                               break_on_hyphens=False, drop_whitespace=True) if len(row) > WIDTH else [row]
    # textwrap drops the row's leading spaces on the first line; put them back.
    lines = [line if line.startswith(" ") or line == out[0] else "  " + line for line in lines]
    assert len(lines) <= 6, lines
    return lines


def main() -> None:
    title = _font("sans", 60, [14, 700])
    tagline = _font("sans", 27, [14, 400])
    mono = _font("mono", 23, [500])
    lines = _lines()
    reference = f"@errno:{SAMPLE}"

    ink = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ink)
    draw.text((MARGIN_X, 118), "errno-ref", font=title, fill=FG)
    draw.text((MARGIN_X, 196), "Tells the model what an error number means on Linux, macOS and Windows.",
              font=tagline, fill=MUTED)
    y = 258
    draw.text((MARGIN_X, y), reference, font=mono, fill=ACCENT)
    for i, line in enumerate(lines):
        y += 29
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
