# mojibake-ref

`@mojibake:` references for Hermes: put garbled text such as `@mojibake:"GÃ¼zel bir gÃ¼n"` or
`@mojibake:itâ€™s` in a message and Hermes replaces it with the repaired text (`Güzel bir gün`,
`it’s`), the code page that garbled it, each sequence that changed and its bytes, and the usual
causes.

Mojibake is UTF-8 text read with the wrong code page: the two bytes of `ü` (C3 BC) shown in
Windows-1252 are `Ã¼`, and `’` (E2 80 99) becomes `â€™`. It turns up in CSV files opened in
Excel, in databases and connections set to latin1, in emails and web pages with a wrong charset,
and in Windows consoles (`├╝` is `ü` printed in code page 437 or 850). A model reading `Ã¼` may
guess the word, or may treat the garbage as the data; with `@mojibake:` it gets the repaired text
and the reason, worked out byte by byte.

## Install

```
hermes plugins install mojibake-ref --enable
```

Requires Hermes 0.21.5 or newer. No API key, no configuration, no dependencies.

## Use

```
@mojibake:GÃ¼zel                    one word
@mojibake:"GÃ¼zel bir gÃ¼n"          text with spaces, in quotes (" ' or `)
@mojibake:"ÃƒÂ¼ber"                  text garbled twice: each layer is undone in turn, up to three
@mojibake:"T├╝rk├ğe"                 text printed in a Windows console
```

Code pages it recognizes: Windows-1252 / ISO-8859-1 (Western European), Windows-1254 (Turkish),
Windows-1250 (Central European), Windows-1251 (Cyrillic), Mac OS Roman, and the Windows console
code pages 437, 850 and 857. When two of them read the text the same way (Windows-1252 and
Windows-1254 often do), both are named.

Example, `@mojibake:"GÃ¼zel bir gÃ¼n, Ä°stanbul ÅŸehri"`:

```
Mojibake repaired: 4 sequences in 1 layer.

Repaired text:
Güzel bir gün, İstanbul şehri

Cause: written as UTF-8, read as Windows-1252 / ISO-8859-1 (Western European). Also fits: Windows-1254 (Turkish).
  Ã¼ -> ü  (bytes C3 BC, U+00FC LATIN SMALL LETTER U WITH DIAERESIS), 2 times
  Ä° -> İ  (bytes C4 B0, U+0130 LATIN CAPITAL LETTER I WITH DOT ABOVE)
  ÅŸ -> ş  (bytes C5 9F, U+015F LATIN SMALL LETTER S WITH CEDILLA)
Usual causes:
  - a UTF-8 file or CSV opened as Windows-1252, for example by Excel without a byte order mark or by an editor set to ANSI
  - a database column, connection or API that uses latin1 while the data is UTF-8 (MySQL latin1 is the classic case)
  - an email, web page or HTTP response with a wrong or missing charset
  - Python's open() without encoding= on a Windows system whose ANSI code page is 1252
To stop it: read and write the data as UTF-8 at every step (in Python open(path, encoding="utf-8"); in Excel, Data > From Text/CSV with File Origin 65001: Unicode (UTF-8)).
```

Text with nothing to repair says so (`No mojibake found ...`). Notes point out what cannot be
repaired: replacement characters `�` (the bytes were already thrown away), a byte order mark
at the start (shown as `ï»¿`, left out of the repaired text), and a lone `â€` or `Ã` whose next
byte was lost.

### How it decides

A sequence is repaired only when its characters, written back in the code page, are valid UTF-8
and the character they give is one that real text holds: a letter, mark, digit, punctuation or
symbol in a common block. That keeps correct text unchanged, such as `CAFÉ”` or `Fuß“` (whose
bytes would decode to an IPA or N'Ko letter), `“élan”` read as Mac OS Roman, or Portuguese `IRMÃ`
before a space. Console and Mac readings need at least one sequence with a symbol in it (`├╝`,
`≈ü`, `ƒ±`). A Windows-1251 reading needs a whole run of non-ASCII characters to be pairs, since in
correct Ukrainian a capital and a small letter (`Ві`, `Пі`) can form valid UTF-8 too. Every
non-ASCII line of Hermes's own translation files (47,290 lines in 450 files, in seventeen
languages) comes back unchanged.

### Suggestions

In the TUI and the desktop app, `@mojibake:` followed by text previews the repair as a suggestion
(`itâ€™s -> it’s (Windows-1252 / ISO-8859-1)`); with nothing typed yet, it offers three examples.
The classic CLI does not show reference suggestions.

## What it does not do

mojibake-ref repairs the text you write in the reference; it never opens a file, a database or a
web page, and it does not change your data. It repairs UTF-8 read as one of the code pages above,
not the reverse (text in a legacy code page read as UTF-8 leaves `�` behind, which cannot be
undone). Greek, Hebrew and Arabic read as Windows-1251 are not repaired, so that Ukrainian
capitals such as `ШІ` are never taken for mojibake. A lone `Ã ` (à whose no-break space became a
space) is repaired only next to other mojibake.

## Security and footprint

- `register()` only registers one context reference provider (`@mojibake:`).
- It reads nothing but the text of the reference itself, and only when you write `@mojibake:` in
  a message.
- No network access, no subprocesses, no downloads, no credentials read, no files read or
  written. The plugin keeps no copy of what you write, but the `@mojibake:` reference and the
  repaired text become part of the message sent to your model provider and saved in the session
  history.
- Standard library only (`unicodedata` and Python's codecs).

## Development

```
python -m pytest tests                                                 # unit tests, no Hermes needed
PYTHONPATH=<hermes checkout> python tests/e2e/mojibake_ref_e2e.py      # real hermes chat turns and TUI suggestions
hermes plugins validate mojibake-ref
```

The unit tests garble sixteen pieces of real text (Turkish, German, French, Spanish, Portuguese,
Polish, Czech, Hungarian, Russian and Ukrainian, Greek, Hebrew, Arabic, Chinese, Japanese and
Korean, typographic punctuation, emoji, symbols) with Python's own codecs, once for each code
page, and check that the repair gives the original back; garbled twice and three times as well.
Where `ftfy` is installed (CI installs it), every Windows-1252 repair is checked against ftfy's,
and ftfy is asked to confirm that the correct-text cases need no repair.

## Changes

- **1.0.0**: first release.

MIT licensed.
