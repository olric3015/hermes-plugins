"""mojibake-ref: what a @mojibake: reference expands to, and the suggestions it offers."""

import asyncio
import sys
import types
import unicodedata

import pytest

# Real text in the scripts mojibake usually hits. Each is garbled with Python's own codecs below.
CORPUS = [
    "Güzel bir gün, İstanbul şehri, ışık çok ağır, Öğrenci Şükrü",
    "Größe, Übermaß, schön, Fußgänger „Zitat“",
    "à bientôt, déjà vu, Noël, garçon, « cœur »",
    "¿Qué tal? Año, niño, señor ¡olé!",
    "Ação, coração, irmã, Ônibus",
    "Zażółć gęślą jaźń, Łódź",
    "Příliš žluťoučký kůň úpěl ďábelské ódy",
    "Árvíztűrő tükörfúrógép",
    "Привет, как дела? Ёжик, Україна, ґанок",
    "Καλημέρα κόσμε",
    "שלום עולם",
    "مرحبا بالعالم",
    "中文 日本語 한국어",
    "it’s “quoted” — en–dash … 5€ ™ ©",
    "emoji 😀 👍 🇹🇷",
    "ﬁne ½ ¼ °C µs",
]

# Correct text that a careless repair would change: capitals before quotes, Mac-style quotes before
# accented letters, Portuguese Ã at the end of a word, Cyrillic capitals with Ё.
CORRECT = CORPUS + ["CAFÉ”", "Fuß“", "“élan”", "IRMÃ É", "ВСЁ хорошо", "Größe“ ok", "AÇÃO", "« À bientôt »",
                    "naïve café", "plain ascii", ""]
# Ukrainian and Russian where a capital and a small letter form valid UTF-8 in Windows-1251 (Ві is C2 B3,
# ³; Пі is CF B3; Дё is C4 B8), and ШІ, two capitals that would read as an Arabic letter. Each line is
# from Hermes's own translations, where a first version of the repair changed them.
CORRECT += ["Відкрити документацію в новій вкладці", "Рівень", "Дії", "Підключено", "Дёшево и быстро",
            "Чорнова ідея — ШІ її специфікує…"]

CODECS = ["cp1252", "cp1254", "cp1250", "cp1251", "mac_roman", "cp437", "cp850", "cp857"]


def garble(text, codec):
    """``text`` written as UTF-8 and read as ``codec``; bytes it leaves undefined show as latin-1 does."""
    return "".join(bytes([b]).decode(codec, errors="ignore") or chr(b) for b in text.encode("utf-8"))


def test_codec_list_matches(mj):
    assert [codec for codec, _, _ in mj.CODECS] == CODECS


@pytest.mark.parametrize("codec", CODECS)
@pytest.mark.parametrize("text", CORPUS)
def test_text_garbled_by_each_code_page_is_repaired(mj, text, codec):
    garbled = garble(text, codec)
    assert garbled != text
    if codec == "cp1251" and text in ("Καλημέρα κόσμε", "שלום עולם", "مرحبا بالعالم"):
        # Greek, Hebrew and Arabic read as Windows-1251 are given up, so ШІ stays Ukrainian (see below).
        assert mj.repair(garbled) == (garbled, [])
        return
    repaired, layers = mj.repair(garbled)
    assert repaired == text
    assert len(layers) == 1
    # The code page named is the one used, or one that reads the same bytes the same way.
    assert codec == layers[0].codec or codec in layers[0].also


@pytest.mark.parametrize("text", CORPUS)
def test_text_garbled_twice_and_three_times_is_repaired(mj, text):
    twice = garble(garble(text, "cp1252"), "cp1252")
    assert mj.repair(twice)[0] == text and len(mj.repair(twice)[1]) == 2
    mixed = garble(garble(text, "cp1254"), "cp1252")
    assert mj.repair(mixed)[0] == text
    thrice = garble(twice, "cp1252")
    assert mj.repair(thrice)[0] == text and len(mj.repair(thrice)[1]) == 3


def test_at_most_three_layers_are_undone(mj):
    four = "ü"
    for _ in range(4):
        four = garble(four, "cp1252")
    repaired, layers = mj.repair(four)
    assert len(layers) == mj.MAX_LAYERS == 3
    assert repaired == garble("ü", "cp1252")


@pytest.mark.parametrize("text", CORRECT)
def test_correct_text_is_left_alone(mj, text):
    assert mj.repair(text) == (text, [])


@pytest.mark.parametrize("text", CORPUS)
def test_agrees_with_ftfy_on_windows_1252(mj, text):
    ftfy = pytest.importorskip("ftfy")
    garbled = garble(text, "cp1252")
    nfc = lambda s: unicodedata.normalize("NFC", s)  # noqa: E731
    assert nfc(mj.repair(garbled)[0]) == nfc(ftfy.fix_encoding(garbled)) == nfc(text)
    twice = garble(garbled, "cp1252")
    assert nfc(mj.repair(twice)[0]) == nfc(ftfy.fix_encoding(twice))


@pytest.mark.parametrize("text", CORRECT)
def test_ftfy_also_leaves_the_correct_text_alone(text):
    ftfy = pytest.importorskip("ftfy")
    assert ftfy.fix_encoding(text) == text


def test_only_the_garbled_part_of_mixed_text_changes(mj):
    text = "Türkçe ama " + garble("Güzel", "cp1252") + " ve çok " + garble("güzel", "cp1254")
    assert mj.repair(text)[0] == "Türkçe ama Güzel ve çok güzel"


def test_a_sequence_cut_short_is_kept(mj):
    text = garble("über", "cp1252") + "\u00c3"
    assert mj.repair(text)[0] == "über\u00c3"


def test_combining_marks_from_mac_file_names(mj):
    decomposed = unicodedata.normalize("NFD", "café")
    assert mj.repair(garble(decomposed, "cp1252"))[0] == decomposed


def test_a_with_grave_whose_no_break_space_became_a_space(mj):
    cafe = garble("café", "cp1252")
    assert mj.repair("\u00c3  la carte " + cafe)[0] == "à la carte café"
    assert mj.repair("\u00c3 la carte " + cafe)[0] == "à la carte café"
    # Alone, "Ã " could be correct Portuguese, so it is not enough.
    assert mj.repair("\u00c3 la carte") == ("\u00c3 la carte", [])
    # With the no-break space kept, it is an ordinary sequence.
    assert mj.repair(garble("à la carte", "cp1252"))[0] == "à la carte"


def test_undefined_bytes_shown_as_controls_are_read(mj):
    # ” is E2 80 9D; Windows-1252 has no 9D, so latin-1 readers show U+009D.
    assert mj.repair("\u00e2\u20ac\u0153quoted\u00e2\u20ac" + chr(0x9D))[0] == "“quoted”"


def test_console_and_mac_readings_need_a_symbol(mj):
    # “é read on a Mac would be valid UTF-8 (Ҏ), but nothing in it is a symbol.
    assert mj.repair("“élan”") == ("“élan”", [])
    assert mj.repair(garble("ğ", "mac_roman"))[0] == "ğ"  # ƒü: ƒ counts as the Mac's symbol
    assert mj.repair(garble("über", "cp437"))[0] == "über"


def test_plausible_rejects_rare_blocks_and_controls(mj):
    assert not mj._plausible(chr(0x85))
    assert mj._plausible(chr(0x9D)) and mj._plausible(chr(0x2DC))  # middle layers of double garbling
    assert not mj._plausible(chr(0x2C0))
    assert not mj._plausible(chr(0x254))  # ɔ, what CAFÉ” would give
    assert not mj._plausible(chr(0x7D3))  # N'Ko, what Fuß“ would give
    assert not mj._plausible(chr(0x468))  # archaic Cyrillic, what ВСЁ would give
    assert not mj._plausible(chr(0xE000))
    assert mj._plausible(chr(0xFEFF)) and mj._plausible(chr(0xA0)) and mj._plausible("ı")


def test_windows_1251_needs_whole_runs(mj):
    garbled = garble("привет", "cp1251")
    assert mj.repair(garbled)[0] == "привет"
    # The same pairs next to correct Cyrillic in one word are not taken.
    assert mj.repair("Ві" + "дкрити") == ("Відкрити", [])
    assert mj.repair("дом " + garbled)[0] == "дом привет"
    assert mj._cyrillic_reading("п") and mj._cyrillic_reading("©") and mj._cyrillic_reading("中")
    assert not mj._cyrillic_reading(chr(0x632)) and not mj._cyrillic_reading("λ")
    assert mj._cyrillic_reading(chr(0x17F)) and not mj._cyrillic_reading(chr(0x1F2))
    assert mj._cyrillic_reading(chr(0x491)) and not mj._cyrillic_reading(chr(0x462))


def test_ties_name_the_first_code_page_and_list_the_others(mj):
    layer = mj.find_layer(garble("Güzel", "cp1254"))
    assert layer.codec == "cp1252"
    assert "cp1254" in layer.also


def test_turkish_windows_reading_of_cyrillic_is_told_apart(mj):
    garbled = garble("привет", "cp1254")
    assert garbled != garble("привет", "cp1252")
    layer = mj.find_layer(garbled)
    assert layer.text == "привет" and layer.codec == "cp1254"


def test_expand_one_layer(mj):
    out = mj.expand('"' + garble("Güzel bir gün, İstanbul", "cp1252") + '"')
    lines = out.splitlines()
    assert lines[:4] == ["Mojibake repaired: 3 sequences in 1 layer.", "", "Repaired text:",
                         "Güzel bir gün, İstanbul"]
    assert ("Cause: written as UTF-8, read as Windows-1252 / ISO-8859-1 (Western European). Also fits: "
            "Windows-1254 (Turkish)") in out
    assert "  \u00c3\u00bc -> ü  (bytes C3 BC, U+00FC LATIN SMALL LETTER U WITH DIAERESIS), 2 times" in lines
    assert "  \u00c4\u00b0 -> İ  (bytes C4 B0, U+0130 LATIN CAPITAL LETTER I WITH DOT ABOVE)" in lines
    assert "Usual causes:" in lines
    assert any("Excel without a byte order mark" in line for line in lines)
    assert lines[-1].startswith("To stop it: read and write the data as UTF-8")


def test_expand_two_layers(mj):
    out = mj.expand(garble(garble("über", "cp1252"), "cp1252"))
    assert out.startswith("Mojibake repaired: 3 sequences in 2 layers.\n\nRepaired text:\nüber\n")
    assert "Layer 1, the last wrong reading (undone first): read as Windows-1252" in out
    assert "Layer 2, the first wrong reading: written as UTF-8, read as Windows-1252" in out
    assert "  - Each layer is one more wrong reading" in out


def test_expand_console(mj):
    out = mj.expand(garble("Türkçe", "cp857"))
    assert "Repaired text:\nTürkçe\n" in out
    assert "read as code page 857 (the Turkish Windows console)" in out
    assert out.splitlines()[-1].startswith("To stop it: switch the console to UTF-8 (chcp 65001")
    assert "Excel" not in out
    # A console reading over a file reading names both ways out.
    both = mj.expand(garble(garble("ü", "cp1252"), "cp437"))
    assert "To stop it: switch the console" in both and "To stop it: read and write the data" in both


def test_expand_middle_layer_title(mj):
    out = mj.expand(garble(garble(garble("ü", "cp1252"), "cp1252"), "cp1252"))
    assert "\nLayer 2: read as Windows-1252" in out


def test_expand_escapes_invisible_characters_in_changes(mj):
    out = mj.expand(garble("a" + chr(0xA0) + "b é", "cp1252"))
    assert "  \u00c2\\u00a0 ->" not in out
    assert "  \u00c2\\xa0 -> \\xa0  (bytes C2 A0, U+00A0 NO-BREAK SPACE)" in out


def test_expand_escapes_invisible_characters_in_the_repaired_text(mj):
    out = mj.expand(garble("zero" + chr(0x200B) + "width é", "cp1252"))
    assert "Repaired text:\nzero\\u200bwidth é\n" in out


def test_expand_space_note(mj):
    out = mj.expand("\u00c3 la carte " + garble("café", "cp1252"))
    assert "its second byte, a no-break space, had become a normal space" in out


def test_expand_drops_a_byte_order_mark(mj):
    out = mj.expand(garble(chr(0xFEFF) + "name,ağe", "cp1252"))
    assert "Repaired text:\nname,ağe\n" in out
    assert "began with a UTF-8 byte order mark (BOM), shown as \u00ef\u00bb\u00bf" in out


def test_expand_nothing_to_repair(mj):
    out = mj.expand("naïve café")
    assert out == ("No mojibake found: no part of the text reads as UTF-8 shown in another code page.\n"
                   "Text (10 characters): naïve café")


def test_expand_replacement_characters(mj):
    out = mj.expand("G" + chr(0xFFFD) + "zel")
    assert out.startswith("No mojibake found")
    assert "It holds 1 replacement character(s)" in out


def test_expand_leftover_quote_and_lead_notes(mj):
    out = mj.expand(garble("über", "cp1252") + " \u00e2\u20ac ok")
    assert "\u00e2\u20ac is still there: it is usually \u201d" in out
    out = mj.expand(garble("über", "cp1252") + " \u00c3")
    assert "\u00c3 or \u00c2 still appear" in out
    assert "\u00c3 or \u00c2 still appear" not in mj.expand(garble("über", "cp1252"))


def test_expand_lists_at_most_eight_kinds(mj):
    out = mj.expand(garble("äöüßéèêëîï", "cp1252"))
    assert "  ... and 2 more kinds of sequence" in out
    assert sum(1 for line in out.splitlines() if " -> " in line and "(bytes" in line) == mj.MAX_CHANGES


def test_expand_shortens_long_text(mj):
    long = garble("ü", "cp1252") + "x" * 3200
    out = mj.expand(long)
    assert f"... ({1 + 3200} characters in all)" in out


def test_expand_errors(mj):
    with pytest.raises(ValueError, match="no text given"):
        mj.expand('""')
    with pytest.raises(ValueError, match="5001 characters; up to 5000"):
        mj.expand("x" * 5001)
    assert mj.expand("x" * 5000).startswith("No mojibake found")


@pytest.mark.parametrize("text,inserted", [
    ("G\u00c3\u00bczel", "G\u00c3\u00bczel"),
    ("G\u00c3\u00bczel bir", '"G\u00c3\u00bczel bir"'),
    ("G\u00c3\u00bczel.", '"G\u00c3\u00bczel."'),
    ('say "G\u00c3\u00bczel"', "'say \"G\u00c3\u00bczel\"'"),
    ("a\"b'c G\u00c3\u00bczel", "`a\"b'c G\u00c3\u00bczel`"),
    ("a\"b'c`d G\u00c3\u00bczel", None),
])
def test_insert_quotes_when_needed(mj, text, inserted):
    assert mj._insert(text) == inserted


def test_preview(mj):
    examples = mj.preview("")
    assert [meta for _, _, meta in examples] == ["example"] * 3
    assert examples[0] == ('"G\u00c3\u00bczel bir g\u00c3\u00bcn"',
                           "G\u00c3\u00bczel bir g\u00c3\u00bcn -> Güzel bir gün (Windows-1252 / ISO-8859-1)",
                           "example")
    assert mj.preview("G\u00c3\u00bczel") == [("G\u00c3\u00bczel", "G\u00c3\u00bczel -> Güzel (Windows-1252 / ISO-8859-1)",
                                               "mojibake")]
    assert mj.preview(garble(garble("ü", "cp1252"), "cp1252"))[0][1].endswith("(Windows-1252 / ISO-8859-1, 2 layers)")
    assert mj.preview("plain") == []
    assert mj.preview("x" * 5001) == []
    assert mj.preview(garble("ü", "cp1252") + "x" * 4998) != []
    assert mj.preview(garble("ü", "cp1252") + "x" * 4999) == []
    long = mj.preview(garble("ü", "cp1252") + "y" * 60)
    assert long[0][1].startswith(garble("ü", "cp1252") + "y" * 35 + "... -> ü" + "y" * 36 + "...")


def test_preview_drops_a_byte_order_mark(mj):
    assert mj.preview(garble(chr(0xFEFF) + "id", "cp1252"))[0][1] == "\u00ef\u00bb\u00bfid -> id (Windows-1252 / ISO-8859-1)"


@pytest.fixture
def hermes_api(monkeypatch):
    """Stand-ins for the two classes the plugin takes from agent.context_references."""
    module = types.ModuleType("agent.context_references")

    class ContextCompletionItem:
        def __init__(self, text, display="", meta=""):
            self.text, self.display, self.meta = text, display or text, meta

    class ContextReferenceProvider:
        prefix = ""
        description = ""

    module.ContextCompletionItem = ContextCompletionItem
    module.ContextReferenceProvider = ContextReferenceProvider
    monkeypatch.setitem(sys.modules, "agent", types.ModuleType("agent"))
    monkeypatch.setitem(sys.modules, "agent.context_references", module)
    return module


def test_provider_expands_and_suggests(mojibake_plugin, hermes_api):
    provider = mojibake_plugin.make_provider()
    assert isinstance(provider, hermes_api.ContextReferenceProvider)
    assert provider.prefix == "mojibake" and provider.description
    assert asyncio.run(provider.expand("G\u00c3\u00bczel")).startswith("Mojibake repaired: 1 sequence in 1 layer.")
    items = asyncio.run(provider.autocomplete("G\u00c3\u00bczel", limit=5))
    assert [(i.text, i.meta) for i in items] == [("G\u00c3\u00bczel", "mojibake")]
    assert len(asyncio.run(provider.autocomplete("", limit=2))) == 2
    with pytest.raises(ValueError, match="no text given"):
        asyncio.run(provider.expand(""))


def test_register_registers_one_context_reference(mojibake_plugin, hermes_api):
    calls = []

    class Ctx:
        def register_context_reference(self, provider):
            calls.append(provider)

    mojibake_plugin.register(Ctx())
    assert len(calls) == 1 and calls[0].prefix == "mojibake"
