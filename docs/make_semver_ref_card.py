"""Render docs/semver-ref-card.png, the 1200x600 catalog card for semver-ref.

    uv run --no-project --with "pillow>=10,<12" python docs/make_semver_ref_card.py

The text on the card is the plugin's real ``@semver:`` expansion of ``"0.2.9 0.3.0 1.0.0 ^0.2.3"``,
produced by importing ``semver-ref/versions.py``: its first six lines (the range as npm rewrites it,
the range in words, one verdict per version and the highest match). Nothing on it depends on the
time or the machine. Layout, colors, fonts and the safe band (ink rows 132..468) are the ones
``make_card.py`` uses for aux-ledger.
"""

import importlib.util
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_card import ACCENT, BAND, BG, FG, H, MARGIN_X, MUTED, ROOT, RULE, W, _font  # noqa: E402

OUT = ROOT / "docs" / "semver-ref-card.png"
WIDTH = 72  # mono 23 pt characters that fit between the margins
SAMPLE = '"0.2.9 0.3.0 1.0.0 ^0.2.3"'


def _versions():
    spec = importlib.util.spec_from_file_location("semver_ref_card", ROOT / "semver-ref" / "versions.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _lines() -> list:
    out = _versions().expand(SAMPLE).splitlines()
    lines = out[:6]
    assert lines[0] == "Range ^0.2.3 means >=0.2.3 <0.3.0-0" and lines[5].startswith("Highest match: "), out
    return lines


def main() -> None:
    title = _font("sans", 60, [14, 700])
    tagline = _font("sans", 27, [14, 400])
    mono = _font("mono", 23, [500])
    lines = _lines()
    reference = f"@semver:{SAMPLE}"

    ink = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ink)
    draw.text((MARGIN_X, 118), "semver-ref", font=title, fill=FG)
    draw.text((MARGIN_X, 196), "Lets the model read versions and npm ranges the way npm does.",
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
