"""Render docs/mojibake-ref-card.png, the 1200x600 catalog card for mojibake-ref.

    uv run --no-project --with "pillow>=10,<12" python docs/make_mojibake_ref_card.py

The text on the card is the plugin's real expansion of ``@mojibake:"GÃ¼zel bir gÃ¼n, Ä°stanbul ÅŸehri"``,
produced by importing ``mojibake-ref/repair.py``: its heading, the repaired text, the cause (wrapped at
72 characters) and two of the changed sequences. Nothing on it depends on the time or the machine.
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

OUT = ROOT / "docs" / "mojibake-ref-card.png"
WIDTH = 72  # mono 23 pt characters that fit between the margins
SAMPLE = "Güzel bir gün, İstanbul şehri".encode("utf-8").decode("cp1252")


def _repair():
    spec = importlib.util.spec_from_file_location("mojibake_ref_card", ROOT / "mojibake-ref" / "repair.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _lines() -> list:
    out = _repair().expand(f'"{SAMPLE}"').splitlines()
    assert out[0] == "Mojibake repaired: 4 sequences in 1 layer.", out
    assert out[2] == "Repaired text:" and out[3] == "Güzel bir gün, İstanbul şehri", out
    cause = next(line for line in out if line.startswith("Cause: "))
    changes = [line for line in out if line.startswith("  ") and ("(bytes C4 B0" in line or "(bytes C5 9F" in line)]
    lines = [out[0], out[3]] + textwrap.wrap(cause, WIDTH, break_on_hyphens=False) + changes
    assert len(lines) == 6, lines
    return lines


def main() -> None:
    title = _font("sans", 60, [14, 700])
    tagline = _font("sans", 27, [14, 400])
    mono = _font("mono", 23, [500])
    lines = _lines()
    reference = f'@mojibake:"{SAMPLE}"'

    ink = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ink)
    draw.text((MARGIN_X, 118), "mojibake-ref", font=title, fill=FG)
    draw.text((MARGIN_X, 196), "Repairs garbled text like GÃ¼zel and names the code page that garbled it.",
              font=tagline, fill=MUTED)
    y = 258
    assert len(reference) <= WIDTH, reference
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
