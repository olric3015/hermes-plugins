"""Find and repair mojibake: UTF-8 text that was read with the wrong code page.

``GÃ¼zel`` is ``Güzel`` whose UTF-8 bytes C3 BC were read as Windows-1252, where C3 is ``Ã`` and BC
is ``¼``. Repairing it means writing the characters back with that code page and reading the bytes
as UTF-8 again. A sequence is repaired only when its bytes form valid UTF-8 and the character they
give is a plausible one (a letter, a mark, punctuation, a symbol or a digit in a common block), so
correct text such as ``CAFÉ”`` or ``Fuß“`` is left alone. Text read wrongly twice is repaired one
layer at a time, up to three layers.

Standard library only; nothing is read from disk and nothing leaves the process.
"""

from __future__ import annotations

import unicodedata
from typing import Dict, List, Optional, Tuple

MAX_TARGET_CHARS = 5000
MAX_SHOWN_CHARS = 3000
MAX_LAYERS = 3
MAX_CHANGES = 8

NBSP = chr(0xA0)
BOM = chr(0xFEFF)
REPLACEMENT = chr(0xFFFD)

# (codec, how it is named in the output, usual causes). The order breaks ties: when two code pages
# repair the same number of sequences, the earlier one is named first.
CODECS: List[Tuple[str, str, Tuple[str, ...]]] = [
    ("cp1252", "Windows-1252 / ISO-8859-1 (Western European)", (
        "a UTF-8 file or CSV opened as Windows-1252, for example by Excel without a byte order mark or by an "
        "editor set to ANSI",
        "a database column, connection or API that uses latin1 while the data is UTF-8 (MySQL latin1 is the "
        "classic case)",
        "an email, web page or HTTP response with a wrong or missing charset",
        "Python's open() without encoding= on a Windows system whose ANSI code page is 1252",
    )),
    ("cp1254", "Windows-1254 (Turkish)", (
        "a UTF-8 file or CSV opened on a Turkish Windows system, whose ANSI code page is 1254, for example by "
        "Excel without a byte order mark",
        "Python's open() without encoding= on a Turkish Windows system",
        "a database column or connection set to latin5 or cp1254 while the data is UTF-8",
    )),
    ("cp1250", "Windows-1250 (Central European)", (
        "a UTF-8 file or CSV opened on a Central European Windows system (Polish, Czech, Hungarian ...), whose "
        "ANSI code page is 1250",
        "a database column or connection set to cp1250 or latin2 while the data is UTF-8",
    )),
    ("cp1251", "Windows-1251 (Cyrillic)", (
        "a UTF-8 file or CSV opened on a Russian, Ukrainian or Bulgarian Windows system, whose ANSI code page "
        "is 1251",
        "a database column or connection set to cp1251 while the data is UTF-8",
    )),
    ("mac_roman", "Mac OS Roman (classic Mac)", (
        "an old Mac program, or a tool that assumes Mac OS Roman, reading UTF-8",
    )),
    ("cp437", "code page 437 (the US Windows console)", (
        "UTF-8 output printed in a Windows console (cmd or PowerShell) that uses code page 437; chcp 65001 "
        "switches it to UTF-8, PYTHONIOENCODING=utf-8 sets Python's side",
    )),
    ("cp850", "code page 850 (the Western European Windows console)", (
        "UTF-8 output printed in a Windows console that uses code page 850; chcp 65001 switches it to UTF-8",
    )),
    ("cp857", "code page 857 (the Turkish Windows console)", (
        "UTF-8 output printed in a Turkish Windows console that uses code page 857; chcp 65001 switches it "
        "to UTF-8",
    )),
]
LABELS = {codec: label for codec, label, _ in CODECS}
CAUSES = {codec: causes for codec, _, causes in CODECS}
# Console and Mac code pages put a symbol into most mojibake (├╝, ≈ü, √º, ƒ± for ı). A reading with
# one of them is taken only when at least one sequence holds such a symbol, so ordinary accented text
# with quotes, such as “élan”, is not mistaken for it.
NEEDS_SYMBOL = {"mac_roman", "cp437", "cp850", "cp857"}
CONSOLES = {"cp437", "cp850", "cp857"}
_SYMBOL_LETTERS = {"\u0192"}  # ƒ, the Mac's lead for Latin Extended-A (ı, ğ, İ, ł, č ...)
# In Windows-1251 a capital and a Ukrainian or Serbian small letter (Ві, Пі, Дё) can form valid UTF-8,
# so correct Cyrillic would be changed one pair at a time. Real mojibake turns every Cyrillic letter
# into a pair, so there a run of non-ASCII characters counts only when it is pairs from end to end.
WHOLE_RUNS = {"cp1251"}
# Code pages where Ã is C3 and A0 is the no-break space that tools turn into a space.
SPACE_FOR_NBSP = {"cp1252", "cp1254"}


def _symbol_like(seen: str) -> bool:
    return any(unicodedata.category(c)[0] == "S" or c in _SYMBOL_LETTERS for c in seen)

EXAMPLES = (
    ("GÃ¼zel bir gÃ¼n", "example"),
    ("Ä°stanbul ÅŸehri", "example"),
    ("itâ€™s Â£5", "example"),
)


def _table(codec: str) -> Dict[str, int]:
    """Character -> byte for the bytes 80..FF of a code page. A byte the code page leaves undefined is
    taken as its ISO-8859-1 character (a C1 control), the way latin-1 readers and most tools show it."""
    chars: Dict[int, str] = {}
    for byte in range(0x80, 0x100):
        try:
            chars[byte] = bytes([byte]).decode(codec)
        except UnicodeDecodeError:
            pass
    used = set(chars.values())
    for byte in range(0x80, 0x100):
        if byte not in chars and chr(byte) not in used:
            chars[byte] = chr(byte)
    return {char: byte for byte, char in chars.items()}


TABLES = {codec: _table(codec) for codec, _, _ in CODECS}

# Blocks a two-byte sequence may decode to. Others (IPA, spacing modifiers, archaic Cyrillic, N'Ko ...)
# are where correct text like CAFÉ” or Fuß“ would land, and real mojibake seldom does.
_TWO_BYTE_BLOCKS = ((0x00A0, 0x024F), (0x0300, 0x036F), (0x0370, 0x03FF), (0x0400, 0x045F),
                    (0x0490, 0x0491), (0x05D0, 0x05EA), (0x0600, 0x06FF))
_INVISIBLE_OK = {0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0x2060, 0xFEFF}
# Text garbled twice holds the first garbling in its middle layer: the accents the code pages above
# have as characters (ˆ ˜ ˇ ˘ ˙ ˚ ˛ ˝), the soft hyphen (byte AD), and the controls latin-1 readers
# show for the bytes a code page leaves undefined (81 8D 8F 90 9D in Windows-1252, 98 in 1251 ...).
_MIDDLE_LAYER = {0x02C6, 0x02C7, 0x02D8, 0x02D9, 0x02DA, 0x02DB, 0x02DC, 0x02DD, 0x00AD} | {
    ord(char) for table in TABLES.values() for char in table if 0x80 <= ord(char) < 0xA0}


def _plausible(char: str) -> bool:
    """Whether a decoded character is one that real text holds."""
    code = ord(char)
    if code in _MIDDLE_LAYER:
        return True
    if code < 0x800 and not any(lo <= code <= hi for lo, hi in _TWO_BYTE_BLOCKS):
        return False
    if code in _INVISIBLE_OK:
        return True
    category = unicodedata.category(char)
    if category == "Zs":
        return True
    return category[0] in "LMNPS" and category != "Co"


def _cyrillic_reading(char: str) -> bool:
    """What UTF-8 read as Windows-1251 is taken back to: Cyrillic, Latin-1 and Latin Extended-A, or a
    longer character. Two Cyrillic capitals such as ШІ, the Ukrainian for AI, would otherwise become an
    Arabic letter; the price is that Greek read as Windows-1251 is not repaired."""
    code = ord(char)
    return (code >= 0x800 or code in _MIDDLE_LAYER or 0x00A0 <= code <= 0x017F or 0x0400 <= code <= 0x045F
            or code in (0x0490, 0x0491))


def _seq_len(byte: Optional[int]) -> int:
    if byte is None:
        return 0
    if 0xC2 <= byte <= 0xDF:
        return 2
    if 0xE0 <= byte <= 0xEF:
        return 3
    if 0xF0 <= byte <= 0xF4:
        return 4
    return 0


class Change:
    """One repaired sequence: the characters seen, their bytes and the character they were."""

    def __init__(self, seen: str, data: bytes, char: str, space: bool = False):
        self.seen, self.data, self.char, self.space = seen, data, char, space

    def key(self) -> Tuple[str, str]:
        return self.seen, self.char


def _candidates(text: str, codec: str) -> List[Tuple[int, int, Change]]:
    """(start, end, change) for every sequence of ``text`` that reads as UTF-8 bytes shown in ``codec``."""
    table = TABLES[codec]
    found: List[Tuple[int, int, Change]] = []
    i, n = 0, len(text)
    while i < n:
        lead = text[i]
        length = _seq_len(table.get(lead)) if ord(lead) >= 0x80 else 0
        if length and i + length <= n:
            seen = text[i:i + length]
            data = [table.get(c) for c in seen]
            if None not in data:
                raw = bytes(data)  # type: ignore[arg-type]
                try:
                    char = raw.decode("utf-8")
                except UnicodeDecodeError:
                    char = ""
                if char and _plausible(char) and (codec != "cp1251" or _cyrillic_reading(char)):
                    found.append((i, i + length, Change(seen, raw, char)))
                    i += length
                    continue
        if codec in SPACE_FOR_NBSP and table.get(lead) == 0xC3 and text[i + 1:i + 2] == " ":
            # "Ã " is à whose second byte, a no-break space, became an ordinary space on the way. When a
            # second space follows, the first one was that byte; otherwise the word's space was lost.
            end = i + 2 if text[i + 2:i + 3] == " " else i + 1
            found.append((i, end, Change(lead + " ", b"\xc3\xa0", "\u00e0", space=True)))
            i = end
            continue
        i += 1
    return found


def _whole_runs(text: str, found: List[Tuple[int, int, Change]]) -> List[Tuple[int, int, Change]]:
    """Keep only the sequences in runs of non-ASCII characters that are mojibake from end to end."""
    kept: List[Tuple[int, int, Change]] = []
    i, n, k = 0, len(text), 0
    while i < n:
        if ord(text[i]) < 0x80:
            i += 1
            continue
        start = i
        while i < n and ord(text[i]) >= 0x80:
            i += 1
        inside = []
        while k < len(found) and found[k][0] < i:
            inside.append(found[k])
            k += 1
        if sum(end - begin for begin, end, _ in inside) == i - start:
            kept.extend(inside)
    return kept


def repair_layer(text: str, codec: str) -> Tuple[str, List[Change]]:
    """Repair every sequence of ``text`` that reads as UTF-8 bytes shown in ``codec``."""
    found = _candidates(text, codec)
    if codec in WHOLE_RUNS:
        found = _whole_runs(text, found)
    changes = [change for _, _, change in found if not change.space]
    if not changes or (codec in NEEDS_SYMBOL and not any(_symbol_like(change.seen) for change in changes)):
        # "Ã " alone is not enough: IRMÃ in Portuguese capitals is correct. It counts only next to
        # sequences that are mojibake beyond doubt. Likewise a console or Mac reading needs one sequence
        # with a symbol in it before any is taken.
        return text, []
    out: List[str] = []
    at = 0
    for begin, end, change in found:
        out.append(text[at:begin])
        out.append(change.char)
        at = end
    out.append(text[at:])
    return "".join(out), changes + [change for _, _, change in found if change.space]


class Layer:
    def __init__(self, codec: str, text: str, changes: List[Change], also: List[str]):
        self.codec, self.text, self.changes, self.also = codec, text, changes, also


def find_layer(text: str) -> Optional[Layer]:
    """The code page that explains the most sequences of ``text``, or None if none explains any."""
    results = []
    for order, (codec, _, _) in enumerate(CODECS):
        repaired, changes = repair_layer(text, codec)
        if changes:
            results.append((-len(changes), order, codec, repaired, changes))
    if not results:
        return None
    results.sort(key=lambda r: r[:2])
    best = results[0]
    also = [r[2] for r in results[1:] if r[3] == best[3]]
    return Layer(best[2], best[3], best[4], also)


def repair(text: str) -> Tuple[str, List[Layer]]:
    """Repair ``text`` layer by layer; returns the repaired text and the layers undone, outermost first."""
    layers: List[Layer] = []
    while len(layers) < MAX_LAYERS:
        layer = find_layer(text)
        if layer is None:
            break
        layers.append(layer)
        text = layer.text
    return text, layers


def _show(text: str, nbsp: bool = False) -> str:
    """Text with controls and invisible characters written as escapes."""
    out = []
    for char in text:
        category = unicodedata.category(char)
        if category in ("Cc", "Cf") or (nbsp and char == NBSP):
            out.append(f"\\x{ord(char):02x}" if ord(char) < 0x100 else f"\\u{ord(char):04x}")
        else:
            out.append(char)
    return "".join(out)


def _name(char: str) -> str:
    return unicodedata.name(char, "unnamed")


def _change_lines(changes: List[Change]) -> List[str]:
    seen: Dict[Tuple[str, str], int] = {}
    order: List[Change] = []
    for change in changes:
        if change.key() not in seen:
            seen[change.key()] = 0
            order.append(change)
        seen[change.key()] += 1
    lines = []
    for change in order[:MAX_CHANGES]:
        times = seen[change.key()]
        shown = _show(change.char, nbsp=True)
        line = (f"  {_show(change.seen, nbsp=True)} -> {shown}  (bytes {change.data.hex(' ').upper()}, "
                f"U+{ord(change.char):04X} {_name(change.char)})")
        if times > 1:
            line += f", {times} times"
        if change.space:
            line += "; its second byte, a no-break space, had become a normal space"
        lines.append(line)
    if len(order) > MAX_CHANGES:
        lines.append(f"  ... and {len(order) - MAX_CHANGES} more kinds of sequence")
    return lines


def _unquote(text: str) -> str:
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'`":
        text = text[1:-1].strip()
    return text


def explain(text: str) -> str:
    """The report ``@mojibake:<text>`` puts into the message."""
    repaired, layers = repair(text)
    notes: List[str] = []
    if repaired.startswith(BOM) and layers:
        repaired = repaired[1:]
        notes.append("The text began with a UTF-8 byte order mark (BOM), shown as \u00ef\u00bb\u00bf; it is "
                     "left out of the repaired text.")
    if REPLACEMENT in text:
        notes.append(f"It holds {text.count(REPLACEMENT)} replacement character(s) {REPLACEMENT}: whatever was "
                     "there was thrown away when the text was read, so it cannot be repaired from this text; "
                     "read the original bytes again as UTF-8.")
    if "\u00e2\u20ac" in repaired:
        notes.append("\u00e2\u20ac is still there: it is usually \u201d, a right double quote whose last byte "
                     "(9D) has no Windows-1252 character and was dropped, or another punctuation mark whose last "
                     "byte was lost.")
    elif any(mark in repaired for mark in ("\u00c3", "\u00c2")) and any(ord(c) >= 0x80 for c in repaired):
        notes.append("\u00c3 or \u00c2 still appear: they usually start a mojibake sequence, but here the next "
                     "byte is missing or was changed, so that part cannot be repaired exactly.")
    if not layers:
        lines = ["No mojibake found: no part of the text reads as UTF-8 shown in another code page.",
                 f"Text ({len(text)} characters): {_show(text)}"]
        if notes:
            lines += ["Notes:"] + [f"  - {note}" for note in notes]
        return "\n".join(lines)

    count = sum(len(layer.changes) for layer in layers)
    head = (f"Mojibake repaired: {count} sequence{'s' if count != 1 else ''} in "
            f"{len(layers)} layer{'s' if len(layers) != 1 else ''}.")
    shown = _show(repaired)
    if len(shown) > MAX_SHOWN_CHARS:
        shown = shown[:MAX_SHOWN_CHARS] + f" ... ({len(repaired)} characters in all)"
    lines = [head, "", "Repaired text:", shown, ""]
    for number, layer in enumerate(layers, 1):
        if len(layers) == 1:
            title = f"Cause: written as UTF-8, read as {LABELS[layer.codec]}."
        elif number == len(layers):
            title = f"Layer {number}, the first wrong reading: written as UTF-8, read as {LABELS[layer.codec]}."
        elif number == 1:
            title = f"Layer 1, the last wrong reading (undone first): read as {LABELS[layer.codec]}."
        else:
            title = f"Layer {number}: read as {LABELS[layer.codec]}."
        if layer.also:
            title += " Also fits: " + ", ".join(LABELS[c] for c in layer.also) + "."
        lines.append(title)
        lines += _change_lines(layer.changes)
    causes: List[str] = []
    for layer in layers:
        for cause in CAUSES[layer.codec]:
            if cause not in causes:
                causes.append(cause)
    lines += ["Usual causes:"] + [f"  - {cause}" for cause in causes]
    if any(layer.codec in CONSOLES for layer in layers):
        lines.append("To stop it: switch the console to UTF-8 (chcp 65001, or the Windows setting \"Beta: Use "
                     "Unicode UTF-8 for worldwide language support\"), or write the output to a UTF-8 file "
                     "instead of reading it off the console.")
    if any(layer.codec not in CONSOLES for layer in layers):
        lines.append("To stop it: read and write the data as UTF-8 at every step (in Python "
                     "open(path, encoding=\"utf-8\"); in Excel, Data > From Text/CSV with File Origin 65001: "
                     "Unicode (UTF-8)).")
    if len(layers) > 1:
        notes.append("Each layer is one more wrong reading: the text was read with the wrong code page, saved "
                     "as UTF-8, and read wrongly again.")
    if notes:
        lines += ["Notes:"] + [f"  - {note}" for note in notes]
    return "\n".join(lines)


def expand(target: str) -> str:
    """What ``@mojibake:<target>`` puts into the message."""
    text = _unquote(target)
    if not text:
        raise ValueError('no text given; try @mojibake:"G\u00c3\u00bczel bir g\u00c3\u00bcn"')
    if len(text) > MAX_TARGET_CHARS:
        raise ValueError(f"the text is {len(text)} characters; up to {MAX_TARGET_CHARS} are read")
    return explain(text)


def _insert(text: str) -> Optional[str]:
    """The value to insert after ``@mojibake:`` so Hermes reads it whole."""
    if not any(c.isspace() or c in "\"'`" for c in text) and text[-1] not in ",.;!?)]}":
        return text
    for quote in ('"', "'", "`"):
        if quote not in text:
            return f"{quote}{text}{quote}"
    return None


def _short(text: str, limit: int = 40) -> str:
    text = _show(text)
    return text if len(text) <= limit else text[:limit - 3] + "..."


def summary(text: str) -> Optional[str]:
    """A one-line preview, or None when nothing is repaired: ``GÃ¼zel -> Güzel (Windows-1252 ...)``."""
    repaired, layers = repair(text)
    if not layers:
        return None
    if repaired.startswith(BOM):
        repaired = repaired[1:]
    where = LABELS[layers[0].codec].split(" (")[0]
    extra = f", {len(layers)} layers" if len(layers) > 1 else ""
    return f"{_short(text)} -> {_short(repaired)} ({where}{extra})"


def preview(query: str) -> List[Tuple[str, str, str]]:
    """Suggestions for the TUI and desktop app: (inserted text, display, meta)."""
    text = _unquote(query)
    if not text:
        out = []
        for example, meta in EXAMPLES:
            inserted, shown = _insert(example), summary(example)
            if inserted and shown:
                out.append((inserted, shown, meta))
        return out
    if len(text) > MAX_TARGET_CHARS:
        return []
    shown = summary(text)
    inserted = _insert(text)
    if not shown or not inserted:
        return []
    return [(inserted, shown, "mojibake")]
