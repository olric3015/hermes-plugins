"""float-ref: what an @float: reference expands to, and the suggestions it offers.

The numbers are held against other implementations: Python's own float (repr, hex, arithmetic,
round, math.nextafter), struct for float32 and float16, the C library's strtof, and Node.js for
everything the output says about JavaScript.
"""

import asyncio
import ctypes
import json
import math
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import types
from decimal import Decimal
from fractions import Fraction

import pytest

NODE = shutil.which("node")


def _row(out, label):
    for line in out.splitlines():
        if line.startswith(f"  {label} "):
            return line[2 + len(label):].strip()
    return None


def _notes(out):
    return [line[4:] for line in out.splitlines() if line.startswith("  - ")]


def _random_doubles(count, seed=7):
    rng = random.Random(seed)
    while count:
        value = struct.unpack("<d", rng.randbytes(8))[0]
        if math.isfinite(value):
            count -= 1
            yield value


def _num(fl, value):
    return fl.Num(math.copysign(1, value) < 0, None if math.isinf(value) else Fraction(abs(value)))


# --- one number ---------------------------------------------------------------------------------------


def test_a_tenth(fl):
    assert fl.expand("0.1").splitlines() == [
        "0.1 as a double (binary64: Python float, JavaScript number, C double)",
        "  stored    0.1000000000000000055511151231257827021181583404541015625",
        "  error     +5.55e-18 (0.4 of a step)",
        "  prints    0.1",
        "  bits      0x3FB999999999999A, which is 7205759403792794 * 2^-56",
        "  neighbors 0.09999999999999999 below, 0.10000000000000002 above; the step here is 1.39e-17",
        "  float32   0.100000001490116119384765625, off by +1.49e-09",
        "  float16   0.0999755859375, off by -2.44e-05",
        "  bfloat16  0.10009765625, off by +9.77e-05",
        "Notes",
        '  - no binary fraction equals this decimal; for money or exact decimals use a decimal type (Python: '
        'Decimal("...") with quotes) or whole cents, and compare floats with a tolerance (math.isclose)',
    ]


def test_an_exact_value_says_so(fl):
    out = fl.expand("0.75")
    assert _row(out, "error") == "none, it is stored exactly"
    assert [_row(out, name) for name in ("float32", "float16", "bfloat16")] == ["exact"] * 3
    assert "Notes" not in out


def test_a_negative_value_keeps_its_signs(fl):
    out = fl.expand("-0.1")
    assert _row(out, "stored") == "-0.1000000000000000055511151231257827021181583404541015625"
    assert _row(out, "error").startswith("-5.55e-18")
    assert _row(out, "bits") == "0xBFB999999999999A, which is -7205759403792794 * 2^-56"
    assert _row(out, "float32") == "-0.100000001490116119384765625, off by -1.49e-09"
    assert _row(out, "neighbors").startswith("-0.10000000000000002 below, -0.09999999999999999 above")


def test_an_id_past_2_53_changes(fl):
    out = fl.expand("9007199254740993")
    assert _row(out, "stored") == "9007199254740992"
    assert _row(out, "error") == "-1 (0.5 of a step)"
    assert _row(out, "prints") == "9007199254740992.0 in Python, 9007199254740992 in JavaScript"
    assert _row(out, "float16") == "inf: the largest float16 is 65504"
    note, = _notes(out)
    assert "only multiples of 2 do, so this one changes" in note and "send it as a string" in note


def test_integer_notes_at_and_past_the_limit(fl):
    assert _notes(fl.expand("9007199254740991")) == []
    assert _notes(fl.expand("9007199254740992")) == [
        "2^53 is where integers stop being safe: 9007199254740993 has no double and becomes 9007199254740992"]
    assert _notes(fl.expand("9007199254740994"))[0].startswith("this integer is stored exactly, but above 2^53")
    note, = _notes(fl.expand("1e23"))
    assert "only multiples of 16777216 do" in note and "JSON" not in note
    assert _row(fl.expand("1e23"), "error") == "-8388608 (0.5 of a step)"


def test_float32_prefix(fl):
    for name in ("float32", "f32", "F32", "single"):
        out = fl.expand(f"{name} 16777217")
        assert out.splitlines()[0] == "16777217 as a float32 (binary32: C float, numpy.float32)"
        assert _row(out, "stored") == "16777216" and _row(out, "double") == "exact"
        assert _row(out, "neighbors") == "16777215 below, 16777218 above; the step here is 2"
        assert _notes(out) == ["above 2^24 = 16777216 not every integer has a float32: here only multiples of 2 do, "
                               "so this one changes"]


def test_rounding_half_notes(fl):
    assert _notes(fl.expand("2.675"))[0] == (
        "round(2.675, 2) in Python and (2.675).toFixed(2) in JavaScript give 2.67, not 2.68: what is stored is "
        "just short of the halfway point")
    assert _notes(fl.expand("2.5")) == [
        "round(2.5) in Python gives 2: 2.5 is stored exactly, and a tie goes to the even digit; (2.5).toFixed(0) in "
        "JavaScript gives 3"]
    assert "round(-2.675, 2)" in _notes(fl.expand("-2.675"))[0]
    for quiet in ("1.5", "0.15e1", "2.674", "0.375", "0.45"):
        assert not any("round(" in note for note in _notes(fl.expand(quiet))), quiet


def test_overflow_underflow_and_subnormals(fl):
    out = fl.expand("1e400")
    assert _row(out, "stored") == "inf"
    assert _notes(out) == ["it overflows: the largest double is 1.7976931348623157e+308"]
    out = fl.expand("-1e-400")
    assert _row(out, "stored") == "-0" and _row(out, "error").startswith("+1e-400")
    assert _notes(out) == ["it underflows to zero: the smallest double above zero is 5e-324",
                           "negative zero: it equals 0.0, but keeps its sign (math.copysign, 1/x in JavaScript)"]
    out = fl.expand("5e-324")
    assert _row(out, "bits").endswith("which is 1 * 2^-1074 (subnormal: fewer significant bits than usual)")
    assert _row(out, "stored") == "4.94065645841246544176568792868...e-324 (751 significant digits)"
    assert _row(out, "neighbors") == "0.0 below, 1e-323 above; the step here is 4.94e-324"
    assert _row(out, "float32") == "0: too small, the smallest float32 above zero is 1e-45"
    assert "money" not in out
    assert "subnormal" not in fl.expand("2.2250738585072014e-308")
    assert "inf above" in _row(fl.expand("1.7976931348623157e308"), "neighbors")


def test_special_values(fl):
    out = fl.expand("nan")
    assert out.splitlines()[0].startswith("NaN as a double") and "math.isnan(x)" in out
    assert _row(fl.expand("-Infinity"), "bits") == "0xFFF0000000000000"
    assert _row(fl.expand("f16 inf"), "bits") == "0x7C00"
    assert _row(fl.expand("-0.0"), "prints") == "-0.0 in Python, 0 in JavaScript"
    assert _row(fl.expand("0"), "stored") == "0"
    assert "negative zero" not in fl.expand("0")


def test_double_rounding_is_noted(fl):
    # Just above the middle of two float32 values, by less than a double can hold.
    out = fl.expand("1.000000059604644775390626")
    assert _row(out, "float32").startswith("1.00000011920928955078125, off by")
    assert any(note.startswith("rounded to a double first and then to float32") and "becomes 1 instead" in note
               for note in _notes(out))
    assert "rounded to a double first" not in fl.expand("0.1")


def test_bit_patterns(fl):
    out = fl.expand("0x3FB999999999999A")
    assert out.splitlines()[0].startswith("The bits 0x3FB999999999999A as a double")
    assert _row(out, "prints") == "0.1" and _row(out, "error") is None
    assert "float32" in fl.expand("0x3dcccccd").splitlines()[0]
    assert _row(fl.expand("0x3C00"), "stored") == "1"
    assert _row(fl.expand("bf16 0x4049"), "stored") == "3.140625"
    assert _row(fl.expand("0x7FC00000"), "stored") == "NaN (quiet)"
    assert _row(fl.expand("0x7F800001"), "stored") == "NaN (signaling)"
    assert _row(fl.expand("0xFF800000"), "stored") == "-inf"


def test_hex_floats(fl):
    assert _row(fl.expand("0x1.999999999999ap-4"), "prints") == "0.1"
    assert _row(fl.expand("0x1.8p1"), "stored") == "3"


def test_several_values(fl):
    out = fl.expand('"0.1, 0.5; f32 0.1"')
    heads = [block.splitlines()[0].split(" as ")[0] for block in out.split("\n\n")]
    assert heads == ["0.1", "0.5", "0.1"] and "0.1 as a float32" in out


# --- calculations -------------------------------------------------------------------------------------


def test_a_tenth_plus_two_tenths(fl):
    assert fl.expand('"0.1 + 0.2"').splitlines() == [
        "0.1 + 0.2, worked out in double arithmetic (each step rounded)",
        "  result    0.30000000000000004",
        "  stored    0.3000000000000000444089209850062616169452667236328125",
        "  exactly   0.3",
        "  error     +4.44e-17",
        "  nearest   0.3 is the closest double to the exact answer; the result is 1 step above it",
    ]


def test_comparison(fl):
    out = fl.expand("0.1+0.2==0.3")
    assert out.splitlines()[0] == "0.1+0.2==0.3 is False in double arithmetic"
    assert _row(out, "exactly") == "True, so rounding changed the answer"
    assert _row(out, "apart") == "5.55e-17 (1 step of double)"
    assert _row(out, "tolerance") == "math.isclose(left, right) is True"
    assert _row(fl.expand("1 == 2"), "tolerance") == "math.isclose(left, right) is False"
    out = fl.expand("0.5 + 0.25 === 0.75")
    assert " is True in " in out and _row(out, "exactly") == "True" and _row(out, "apart") is None
    out = fl.expand("f32 0.1 + 0.2 == 0.3")
    assert "in float32 arithmetic" in out and _row(out, "tolerance") is None


def test_exact_side_of_a_calculation(fl):
    assert _row(fl.expand("1/3"), "exactly") == "0.333333333333333333333333333333... (never ends) = 1/3"
    assert _row(fl.expand("-0.1 - 0.2"), "exactly") == "-0.3"
    assert _row(fl.expand("-0.1 - 0.2"), "nearest").endswith("the result is 1 step below it")
    assert _row(fl.expand("1/4 + 0.5"), "exactly") == "the same: no rounding error is left in the result"
    assert _row(fl.expand("1/(0.1+0.2-0.3)"), "exactly") == "undefined: without rounding this divides by zero"
    assert "the result is the closest double" in fl.expand("0.1*3-0.1*3+0.1")


def test_typographic_operators(fl):
    text = f"3 {chr(0xD7)} 2 {chr(0x2212)} 1 {chr(0xF7)} 4"
    assert _row(fl.expand(text), "result") == "5.75"


@pytest.mark.parametrize("target, message", [
    ("", "no number given"),
    ('" "', "no number given"),
    (";", "no number given"),
    ("banana", "cannot read 'banana'"),
    ("1,5", "comma inside a number: write decimals with a dot"),
    ('"0.1 0.2"', "two numbers in a row"),
    ("0.1+", "ends where a number should follow"),
    ("(0.1+0.2", "a parenthesis is not closed"),
    ("0.1)", "cannot read '\\)'"),
    ("0xFF", "is not a bit pattern of a double: write all 16 hex digits \\(8 for a float32"),
    ("f32 0x3FB999999999999A", "is not a bit pattern of a float32: write all 8 hex digits$"),
    ("1e1001", "the exponent of '1e1001' is out of range"),
    ("1e99999999999", "out of range"),
    ("0x1p99999", "out of range"),
    ("1/0", "divides by zero"),
    ("1e308*10", "overflows to infinity: the largest double is 1.7976931348623157e\\+308"),
    ("1e400-1", "overflows to infinity"),
    ("1e400 == 1", "overflows to infinity"),
    ("f16 65504+100", "the largest float16 is 65504"),
    ("1 < 2 < 3", "compare two sides at a time"),
    ("+".join(["1"] * 32), "up to 30 operations"),
    ("(" * 40 + "1", "too many signs or parentheses"),
    ("1" * 401, "up to 400 are read"),
    (", ".join(["1"] * 11), "up to 10 are explained"),
])
def test_errors(fl, target, message):
    with pytest.raises(ValueError, match=message):
        fl.expand(target)


def test_limits_are_inclusive(fl):
    fl.expand("+".join(["1"] * 31))
    fl.expand("+".join(["(1)"] * 31))
    fl.expand(", ".join(["1"] * 10))
    fl.expand("1" * 300)
    assert _row(fl.expand("1e1000"), "stored") == "inf"


# --- against Python's own floats ----------------------------------------------------------------------


def test_repr_bits_and_neighbours_match_python(fl):
    values = list(_random_doubles(1500)) + [math.ldexp(1, e) for e in range(-1074, 1024, 7)]
    for value in values:
        num = _num(fl, value)
        assert fl.python_repr(num) == repr(value)
        bits = struct.unpack("<Q", struct.pack("<d", value))[0]
        assert fl.encode(num, fl.DOUBLE) == bits and fl.decode(bits, fl.DOUBLE) == num
        if abs(value) < sys.float_info.max:
            assert fl._step(num.mag, fl.DOUBLE) == Fraction(math.ulp(value))
            below, above = math.nextafter(value, -math.inf), math.nextafter(value, math.inf)
            index = fl._index(num, fl.DOUBLE)
            assert fl._signed(fl._at(index - 1, fl.DOUBLE)) == Fraction(below)
            assert fl._signed(fl._at(index + 1, fl.DOUBLE)) == Fraction(above)


def test_reading_decimals_matches_python(fl):
    rng = random.Random(11)
    for _ in range(2500):
        digits = str(rng.randrange(10 ** rng.randint(1, 40)))
        point = rng.randint(0, len(digits))
        text = f"{digits[:point] or '0'}.{digits[point:]}e{rng.randint(-345, 310)}"
        rounded = fl.round_to(fl._read_decimal(text), fl.DOUBLE)
        assert (math.inf if rounded is None else rounded) == float(text), text


def test_full_decimal_value_matches_decimal(fl):
    for value in (0.1, 2.675, 1e23, 1 / 1024, 123456.789, 2.0 ** -20):
        shown = fl.show(Fraction(value))
        assert Decimal(shown) == Decimal(value), shown


def test_calculations_match_python(fl):
    rng = random.Random(3)

    def number():
        return rng.choice([f"{rng.randrange(1000)}.{rng.randrange(1000)}", f"{rng.randrange(1, 50)}.0",
                           f"{rng.randrange(1, 99)}e{rng.randint(-20, 20)}", "0.1", "0.0", "-0.7"])

    checked = 0
    for _ in range(3000):
        text = number()
        for _ in range(rng.randint(1, 5)):
            text = f"{text} {rng.choice('+-*/')} {number()}"
            if rng.random() < 0.3:
                text = f"-({text})" if rng.random() < 0.3 else f"({text})"
        try:
            expected = eval(text)  # noqa: S307 (built above from digits and operators)
        except ZeroDivisionError:
            with pytest.raises(ValueError, match="divides by zero"):
                fl._Calculation(text, fl.DOUBLE)
            continue
        assert fl.python_repr(fl._Calculation(text, fl.DOUBLE).value) == repr(expected), text
        checked += 1
    assert checked > 2000


def test_comparisons_and_isclose_match_python(fl):
    for left, right in (("0.1+0.2", "0.3"), ("1", "1.000000001"), ("1", "1.0000000011"), ("0", "1e-12"), ("-1", "1")):
        a, b = eval(left), eval(right)  # noqa: S307
        for operator in ("==", "!=", "<", "<=", ">", ">="):
            out = fl.expand(f"{left} {operator} {right}")
            assert out.splitlines()[0].endswith(f"is {eval(f'{a!r} {operator} {b!r}')} in double arithmetic")
        assert _row(fl.expand(f"{left} == {right}"), "tolerance").endswith(f"is {math.isclose(a, b)}")


def test_round_notes_match_python(fl):
    seen = 0
    for whole in (0, 1, 2, 10, 1234):
        for cents in range(5, 1000, 10):
            text = f"{whole}.{cents:03d}"
            note = next((n for n in _notes(fl.expand(text)) if n.startswith("round(")), None)
            got = round(float(text), 2)
            school = float(Decimal(text).quantize(Decimal("0.01"), rounding="ROUND_HALF_UP"))
            assert (note is not None) == (got != school), text
            if note:
                seen += 1
                assert float(re.search(r"gives? ([\d.]+)", note).group(1)) == got, note
    assert seen > 100


# --- against struct and the C library -----------------------------------------------------------------


@pytest.mark.parametrize("name, code, width", [("SINGLE", "f", 4), ("HALF", "e", 2)])
def test_narrow_formats_match_struct(fl, name, code, width):
    fmt = getattr(fl, name)
    rng = random.Random(5)
    for _ in range(3000):
        raw = rng.randbytes(width)
        value = struct.unpack("<" + code, raw)[0]
        bits = int.from_bytes(raw, "little")
        num = fl.decode(bits, fmt)
        if math.isnan(value):
            assert num is None
            continue
        assert num == _num(fl, value) and fl.encode(num, fmt) == bits
        if math.isfinite(value):
            # A nearby double, rounded by struct and by the plugin.
            near = value * (1 + rng.uniform(-1, 1) * 2.0 ** -fmt.precision)
            try:
                expected = Fraction(abs(struct.unpack("<" + code, struct.pack("<" + code, near))[0]))
            except OverflowError:
                expected = None
            assert fl.round_to(Fraction(abs(near)), fmt) == expected
            digits = fl.python_repr(num, fmt)
            assert struct.pack("<" + code, float(digits)) == raw, digits


def test_every_bfloat16_is_the_top_half_of_a_float32(fl):
    for bits in range(1 << 16):
        num = fl.decode(bits, fl.BRAIN)
        assert num == fl.decode(bits << 16, fl.SINGLE)
        if num is not None:
            assert fl.encode(num, fl.BRAIN) == bits


def test_float32_from_decimal_matches_strtof(fl):
    libc = ctypes.CDLL("ucrtbase" if os.name == "nt" else None)
    libc.strtof.argtypes, libc.strtof.restype = [ctypes.c_char_p, ctypes.c_void_p], ctypes.c_float
    rng = random.Random(9)
    for _ in range(2000):
        text = f"{rng.randrange(10)}.{rng.randrange(10 ** 25):025d}e{rng.randint(-46, 39)}"
        rounded = fl.round_to(fl._read_decimal(text), fl.SINGLE)
        assert (math.inf if rounded is None else rounded) == libc.strtof(text.encode(), None), text
    assert libc.strtof(b"1.000000059604644775390626", None) == 1.00000011920928955078125


# --- against JavaScript -------------------------------------------------------------------------------


@pytest.mark.skipif(not NODE, reason="needs node")
def test_javascript_statements_match_node(fl):
    texts = [repr(v) for v in _random_doubles(400, seed=21)]
    texts += [repr(s * m * 10.0 ** e) for e in range(-9, 24) for m in (1, 1.5, 9.007199254740993) for s in (1, -1)]
    texts += ["9007199254740993", "-0.0", "123456789012345678901", "0.000001", "0.0000001"]
    halves = [f"{w}.{c:03d}" for w in (0, 1, 2, 1234) for c in range(5, 1000, 10)] + ["2.5", "-2.5", "0.5", "-0.5", "-2.675", "0.35"]
    code = ("const d = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
            "console.log(JSON.stringify({s: d.t.map(x => String(JSON.parse(x))),"
            " f: d.h.map(x => Number(x).toFixed(x.split('.')[1].length - 1))}))")
    run = subprocess.run([NODE, "-e", code], input=json.dumps({"t": texts, "h": halves}), encoding="utf-8",
                         capture_output=True, timeout=60)
    assert run.returncode == 0, run.stderr
    node = json.loads(run.stdout)
    for text, expected in zip(texts, node["s"]):
        assert fl.js_string(fl._Calculation(text, fl.DOUBLE).value) == expected, text
    for text, expected in zip(halves, node["f"]):
        note = next((n for n in _notes(fl.expand(text)) if n.startswith("round(")), None)
        if note:
            shown = re.search(r"in JavaScript gives? (-?[\d.]+\d|-?\d)", note)
            assert shown and shown.group(1) == expected, (note, expected)


# --- suggestions and the plugin entry point -----------------------------------------------------------


def test_preview(fl):
    assert fl.preview("0.1") == [
        ("0.1", "0.1 is stored as 0.1000000000000000055511151231257827021181583404541015625", "float")]
    assert fl.preview('"0.1 + 0.2"') == [('"0.1 + 0.2"', "0.1 + 0.2 = 0.30000000000000004", "float")]
    assert fl.preview("0.5")[0][1] == "0.5 is stored exactly"
    assert fl.preview("0.1+0.2==0.3")[0][1] == "0.1+0.2==0.3 is False in double arithmetic"
    assert fl.preview("(1+2)")[0][0] == '"(1+2)"'
    assert fl.preview("nan")[0][1].startswith("NaN as a double")
    assert [text for text, _, _ in fl.preview("")] == ["0.1", '"0.1 + 0.2"', "9007199254740993"]
    assert fl.preview("banana") == [] and fl.preview("0.1 +") == []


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


def test_provider_expands_and_suggests(float_plugin, hermes_api):
    provider = float_plugin.make_provider()
    assert isinstance(provider, hermes_api.ContextReferenceProvider)
    assert provider.prefix == "float" and provider.description
    assert "  float32   exact" in asyncio.run(provider.expand("0.25"))
    items = asyncio.run(provider.autocomplete("0.25", limit=5))
    assert [(i.text, i.display, i.meta) for i in items] == [("0.25", "0.25 is stored exactly", "float")]
    assert len(asyncio.run(provider.autocomplete("", limit=2))) == 2
    with pytest.raises(ValueError, match="no number given"):
        asyncio.run(provider.expand(""))


def test_register_registers_one_context_reference(float_plugin, hermes_api):
    calls = []

    class Ctx:
        def register_context_reference(self, provider):
            calls.append(provider)

    float_plugin.register(Ctx())
    assert len(calls) == 1 and calls[0].prefix == "float"
