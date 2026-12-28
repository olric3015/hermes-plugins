"""What a floating-point number really stores, and what a small calculation with such numbers gives.

Every value is an exact fraction and every rounding is done here (round half to even, the IEEE 754
default), so one set of functions covers double, float32, float16 and bfloat16. Standard library only.
"""

from __future__ import annotations

import re
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_EVEN, ROUND_HALF_UP, Context, Decimal
from fractions import Fraction
from typing import List, NamedTuple, Optional, Tuple

MAX_TARGET_CHARS = 400
MAX_VALUES = 10
MAX_EXPONENT = 1000
MAX_OPERATIONS = 30
MAX_DIGITS_SHOWN = 60


class Format(NamedTuple):
    name: str
    label: str
    precision: int  # significant bits, the hidden one included
    emax: int
    width: int


class Num(NamedTuple):
    """A number in some format: a sign and an exact magnitude (None is infinity)."""

    neg: bool
    mag: Optional[Fraction]


DOUBLE = Format("double", "a double (binary64: Python float, JavaScript number, C double)", 53, 1023, 64)
SINGLE = Format("float32", "a float32 (binary32: C float, numpy.float32)", 24, 127, 32)
HALF = Format("float16", "a float16 (binary16, half precision)", 11, 15, 16)
BRAIN = Format("bfloat16", "a bfloat16 (8 exponent bits, 8 significant bits)", 8, 127, 16)
FORMATS = (DOUBLE, SINGLE, HALF, BRAIN)
NAMES = {
    "double": DOUBLE, "float64": DOUBLE, "f64": DOUBLE, "binary64": DOUBLE,
    "float32": SINGLE, "f32": SINGLE, "single": SINGLE, "binary32": SINGLE,
    "float16": HALF, "f16": HALF, "half": HALF, "binary16": HALF,
    "bfloat16": BRAIN, "bf16": BRAIN,
}
EXAMPLES = (("0.1", "a decimal"), ("0.1 + 0.2", "a calculation"), ("9007199254740993", "a large ID"))

_CTX = Context(prec=5000, Emax=999999, Emin=-999999)
_DECIMAL = re.compile(r"(?:\d+(?:_\d+)*(?:\.(?:\d+(?:_\d+)*)?)?|\.\d+(?:_\d+)*)(?:[eE][+-]?\d+)?")
_HEX_FLOAT = re.compile(r"0[xX]([0-9a-fA-F]+)(?:\.([0-9a-fA-F]*))?[pP]([+-]?\d+)")
_BITS = re.compile(r"0[xX]([0-9a-fA-F_]+)")
_SPECIAL = re.compile(r"([+-]?)(inf|infinity|nan)", re.IGNORECASE)
_COMPARE = re.compile(r"(===|!==|==|!=|<=|>=|<|>)")
_SIGNS = str.maketrans({chr(0x2212): "-", chr(0xD7): "*", chr(0xF7): "/"})


# --- rounding and encoding ----------------------------------------------------------------------------


def _pow2(exponent: int) -> Fraction:
    return Fraction(2 ** exponent) if exponent >= 0 else Fraction(1, 2 ** -exponent)


def _log2(value: Fraction) -> int:
    """floor(log2(value)) for a positive fraction."""
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    return exponent if _pow2(exponent) <= value else exponent - 1


def _step(value: Fraction, fmt: Format) -> Fraction:
    """The distance between neighbouring numbers of ``fmt`` in the power-of-two range ``value`` is in."""
    exponent = max(_log2(value), 1 - fmt.emax) if value else 1 - fmt.emax
    return _pow2(exponent - fmt.precision + 1)


def largest(fmt: Format) -> Fraction:
    return _pow2(fmt.emax + 1) - _pow2(fmt.emax + 1 - fmt.precision)


def round_to(value: Fraction, fmt: Format) -> Optional[Fraction]:
    """A magnitude rounded to ``fmt``, half to even; None when it overflows to infinity."""
    step = _step(value, fmt)
    rounded = round(value / step) * step
    return rounded if rounded <= largest(fmt) else None


def encode(num: Num, fmt: Format) -> int:
    """The bit pattern of a number that is already in ``fmt``."""
    field = fmt.precision - 1
    if num.mag is None:
        bits = (2 * fmt.emax + 1) << field
    elif num.mag < _pow2(1 - fmt.emax):
        bits = int(num.mag / _step(Fraction(0), fmt))
    else:
        bits = ((_log2(num.mag) + fmt.emax - 1) << field) + int(num.mag / _step(num.mag, fmt))
    return bits | (int(num.neg) << (fmt.width - 1))


def decode(bits: int, fmt: Format) -> Optional[Num]:
    """The number behind a bit pattern; None for a NaN."""
    field = fmt.precision - 1
    neg = bool(bits >> (fmt.width - 1))
    exponent = (bits >> field) & (2 * fmt.emax + 1)
    fraction = bits & ((1 << field) - 1)
    if exponent == 2 * fmt.emax + 1:
        return None if fraction else Num(neg, None)
    if exponent:
        fraction |= 1 << field
    return Num(neg, fraction * _pow2(max(exponent, 1) - fmt.emax - field))


def _index(num: Num, fmt: Format) -> int:
    """Consecutive integers for consecutive numbers, 0 for both zeros."""
    magnitude = encode(Num(False, num.mag), fmt)
    return -magnitude if num.neg else magnitude


def _at(index: int, fmt: Format) -> Num:
    num = decode(abs(index), fmt)
    assert num is not None
    return Num(index < 0, num.mag)


# --- text ---------------------------------------------------------------------------------------------


def _signed(num: Num) -> Fraction:
    assert num.mag is not None
    return -num.mag if num.neg else num.mag


def _decimal(value: Fraction) -> Decimal:
    return _CTX.divide(Decimal(value.numerator), Decimal(value.denominator))


def _terminates(value: Fraction) -> bool:
    rest = value.denominator
    for prime in (2, 5):
        while rest % prime == 0:
            rest //= prime
    return rest == 1


def _digits(value: Decimal) -> Tuple[str, int]:
    """(digits, n) with value = 0.digits * 10**n, no trailing zeros."""
    _, digits, exponent = value.as_tuple()
    text = "".join(map(str, digits)).lstrip("0")
    point = len(text) + int(exponent)
    return text.rstrip("0"), point


def _layout(digits: str, point: int, low: int, high: int) -> str:
    """Digits with a decimal point, or an exponent when the point lies outside low..high."""
    if not digits:
        return "0"
    if point <= low or point > high:
        exponent = point - 1
        mantissa = digits[0] + ("." + digits[1:] if len(digits) > 1 else "")
        return f"{mantissa}e{'-' if exponent < 0 else '+'}{abs(exponent):02d}"
    if point <= 0:
        return "0." + "0" * -point + digits
    if len(digits) <= point:
        return digits + "0" * (point - len(digits))
    return digits[:point] + "." + digits[point:]


def show(value: Fraction) -> str:
    """The value in decimal, in full up to MAX_DIGITS_SHOWN digits."""
    sign = "-" if value < 0 else ""
    digits, point = _digits(_decimal(abs(value)))
    if len(digits) <= MAX_DIGITS_SHOWN and _terminates(value):
        return sign + _layout(digits, point, -10, 40)
    kept = digits[:MAX_DIGITS_SHOWN // 2]
    text = _layout(kept, point, -10, len(kept))
    mantissa, _, exponent = text.partition("e")
    count = f"{len(digits)} significant digits" if _terminates(value) else "never ends"
    return f"{sign}{mantissa}...{'e' + exponent if exponent else ''} ({count})"


def _brief(value: Fraction, plus: bool = True) -> str:
    """An error or a spacing: a whole number in full, anything else to three significant digits."""
    if value.denominator == 1 and abs(value) < 10 ** 15:
        return f"{int(value):+}" if plus else str(value)
    rounded = Context(prec=3, rounding=ROUND_HALF_EVEN).create_decimal(_decimal(abs(value)))
    digits, point = _digits(rounded)
    sign = "-" if value < 0 else "+" if plus else ""
    return sign + _layout(digits, point, -3, 7)


def shortest(num: Num, fmt: Format) -> Tuple[str, int]:
    """The fewest digits that still read back as this number, as (digits, n) of _digits()."""
    assert num.mag is not None
    if not num.mag:
        return "", 0
    exact = _decimal(num.mag)
    for places in range(1, 20):
        found = []
        for rounding in (ROUND_FLOOR, ROUND_CEILING):
            candidate = Context(prec=places, rounding=rounding).create_decimal(exact)
            if round_to(Fraction(candidate), fmt) == num.mag:
                # The closest one; when two are equally close, the one that ends in an even digit.
                distance = abs(Fraction(candidate) - num.mag)
                found.append((distance, candidate.as_tuple().digits[-1] % 2, candidate))
        if found:
            return _digits(min(found)[2])
    raise AssertionError("no short form")


def python_repr(num: Num, fmt: Format = DOUBLE) -> str:
    sign = "-" if num.neg else ""
    if num.mag is None:
        return sign + "inf"
    text = _layout(*shortest(num, fmt), -4, 16)
    return sign + (text if "e" in text or "." in text else text + ".0")


def _near(num: Num, fmt: Format) -> str:
    """A bound or a neighbour: whole numbers in full (float16's largest is 65504, not 65500)."""
    if num.mag is not None and num.mag.denominator == 1 and 0 < num.mag < 10 ** 15:
        return str(_signed(num))
    return python_repr(num, fmt)


def js_string(num: Num) -> str:
    if num.mag is None:
        return ("-" if num.neg else "") + "Infinity"
    text = _layout(*shortest(num, DOUBLE), -6, 21)
    text = re.sub(r"e([+-])0(\d)$", r"e\1\2", text)
    return ("-" if num.neg and num.mag else "") + text


# --- reading ------------------------------------------------------------------------------------------


class Literal(NamedTuple):
    text: str
    value: Fraction  # what was written, exactly and without its sign


def _read_decimal(text: str) -> Fraction:
    mantissa, _, exponent = text.replace("_", "").lower().partition("e")
    if exponent and (len(exponent.lstrip("+-0")) > 4 or abs(int(exponent)) > MAX_EXPONENT):
        raise ValueError(f"the exponent of {text!r} is out of range: up to {MAX_EXPONENT} either way is read "
                         "(a double reaches from 5e-324 to 1.8e308)")
    return Fraction(Decimal(mantissa)) * Fraction(10) ** int(exponent or 0)


def _read_hex_float(match: "re.Match[str]") -> Fraction:
    whole, fraction, exponent = match.group(1), match.group(2) or "", match.group(3)
    if len(exponent.lstrip("+-0")) > 4 or abs(int(exponent)) > 4 * MAX_EXPONENT:
        raise ValueError(f"the exponent of {match.group()!r} is out of range")
    return int(whole + fraction, 16) * _pow2(int(exponent) - 4 * len(fraction))


class _Calculation:
    """A calculation worked out twice: rounded to ``fmt`` after every step, and exactly."""

    def __init__(self, text: str, fmt: Format):
        self.text, self.fmt, self.pos, self.operations, self.depth = text, fmt, 0, 0, 0
        self.literals: List[Literal] = []
        self.value, self.exact = self._sum()
        self._space()
        if self.pos < len(text):
            raise self._unexpected()

    def _space(self) -> str:
        while self.pos < len(self.text) and self.text[self.pos].isspace():
            self.pos += 1
        return self.text[self.pos:self.pos + 1]

    def _unexpected(self) -> ValueError:
        rest = self.text[self.pos:].strip()
        if not rest:
            return ValueError(f"{self.text.strip()!r} ends where a number should follow")
        if re.match(r",\d", rest) and self.literals:
            return ValueError(f"{self.text.strip()!r} has a comma inside a number: write decimals with a dot (1.5) "
                              "and put a space after a comma that separates two values")
        if self.literals and re.match(r"[\d.]", rest):
            return ValueError(f"two numbers in a row in {self.text.strip()!r}: separate values with ', ' or put "
                              "+ - * / between them")
        return ValueError(f"cannot read {rest[:30]!r}: write a number (0.1, 1e-7, 0x3FB999999999999A) or a "
                          "calculation with + - * / and parentheses")

    def _sum(self) -> Tuple[Num, Optional[Fraction]]:
        left = self._product()
        while self._space() in ("+", "-"):
            operator = self.text[self.pos]
            self.pos += 1
            left = self._apply(operator, left, self._product())
        return left

    def _product(self) -> Tuple[Num, Optional[Fraction]]:
        left = self._factor()
        while self._space() in ("*", "/"):
            operator = self.text[self.pos]
            self.pos += 1
            left = self._apply(operator, left, self._factor())
        return left

    def _factor(self) -> Tuple[Num, Optional[Fraction]]:
        char = self._space()
        if char in ("+", "-", "("):
            self.pos += 1
            self.depth += 1
            if self.depth > MAX_OPERATIONS:
                raise ValueError("too many signs or parentheses inside each other")
            num, exact = self._sum() if char == "(" else self._factor()
            self.depth -= 1
            if char == "(":
                if self._space() != ")":
                    raise ValueError(f"a parenthesis is not closed in {self.text.strip()!r}")
                self.pos += 1
            elif char == "-":
                num, exact = Num(not num.neg, num.mag), None if exact is None else -exact
            return num, exact
        match = _HEX_FLOAT.match(self.text, self.pos)
        if match:
            value = _read_hex_float(match)
        else:
            match = _DECIMAL.match(self.text, self.pos)
            if not match or re.match(r"[xX]", self.text[match.end():]):
                raise self._unexpected()
            value = _read_decimal(match.group())
        self.pos = match.end()
        self.literals.append(Literal(match.group(), value))
        return Num(False, round_to(value, self.fmt)), value

    def _apply(self, operator: str, left, right):
        self.operations += 1
        if self.operations > MAX_OPERATIONS:
            raise ValueError(f"up to {MAX_OPERATIONS} operations are worked out in one calculation")
        (a, exact_a), (b, exact_b) = left, right
        if a.mag is None or b.mag is None:
            raise self._overflow()
        if operator == "/" and not b.mag:
            raise ValueError("this divides by zero: Python raises ZeroDivisionError; JavaScript and C give an "
                             "infinity, or NaN for 0/0")
        value = _operate(operator, _signed(a), _signed(b))
        if value or operator in "+-":
            # Two zeros of the same sign keep it; anything else that adds up to zero gives +0.
            neg = value < 0 or (not value and not a.mag and not b.mag and a.neg and b.neg == (operator == "+"))
        else:
            neg = a.neg != b.neg
        num = Num(neg, round_to(abs(value), self.fmt))
        if num.mag is None:
            raise self._overflow()
        exact = None
        if exact_a is not None and exact_b is not None and not (operator == "/" and not exact_b):
            exact = _operate(operator, exact_a, exact_b)
        return num, exact

    def _overflow(self) -> ValueError:
        return ValueError(f"a step of this calculation overflows to infinity: the largest {self.fmt.name} is "
                          f"{_near(Num(False, largest(self.fmt)), self.fmt)}")


def _operate(operator: str, a: Fraction, b: Fraction) -> Fraction:
    if operator == "+":
        return a + b
    if operator == "-":
        return a - b
    return a * b if operator == "*" else a / b


# --- explaining ---------------------------------------------------------------------------------------


def _row(label: str, text: str) -> str:
    return f"  {label:<9} {text}"


def _printed(num: Num, fmt: Format) -> str:
    shown = python_repr(num, fmt)
    if fmt is not DOUBLE:
        return f"{shown} (the shortest decimal that reads back as this {fmt.name})"
    script = js_string(num)
    return shown if shown == script else f"{shown} in Python, {script} in JavaScript"


def _bits(num: Num, fmt: Format) -> str:
    text = f"0x{encode(num, fmt):0{fmt.width // 4}X}"
    if num.mag:
        exponent = max(_log2(num.mag), 1 - fmt.emax)
        text += f", which is {'-' if num.neg else ''}{int(num.mag / _step(num.mag, fmt))} * 2^{exponent - fmt.precision + 1}"
        if num.mag < _pow2(1 - fmt.emax):
            text += " (subnormal: fewer significant bits than usual)"
    return text


def _neighbours(num: Num, fmt: Format) -> str:
    index = _index(num, fmt)
    return (f"{_near(_at(index - 1, fmt), fmt)} below, {_near(_at(index + 1, fmt), fmt)} above; "
            f"the step here is {_brief(_step(num.mag, fmt), plus=False)}")


def _off_by(error: Fraction, num: Num, fmt: Format) -> str:
    return f"{_brief(error)} ({float(abs(error) / _step(num.mag, fmt)):.2g} of a step)"


def _narrow(value: Fraction, neg: bool, fmt: Format) -> str:
    """One row for a value put into another format."""
    num = Num(neg, round_to(value, fmt))
    if num.mag is None:
        return f"{python_repr(num, fmt)}: the largest {fmt.name} is {_near(Num(False, largest(fmt)), fmt)}"
    if value and not num.mag:
        tiny = python_repr(_at(1, fmt), fmt)
        return f"{'-' if neg else ''}0: too small, the smallest {fmt.name} above zero is {tiny}"
    if num.mag == value:
        return "exact"
    signed = _signed(num)
    return f"{show(signed)}, off by {_brief(signed - (-value if neg else value))}"


def _rounding_note(literal: Literal, num: Num, fmt: Format) -> Optional[str]:
    """What round(2.675, 2) gives, when the written number ends in a 5 and the answer surprises."""
    match = re.fullmatch(r"(\d*)\.(\d*5)", literal.text)
    if not match or fmt is not DOUBLE or not num.mag or len(match.group(2)) > 100:
        return None
    places = len(match.group(2)) - 1
    unit = Decimal(1).scaleb(-places)
    school = _decimal(literal.value).quantize(unit, rounding=ROUND_HALF_UP, context=_CTX)
    machine = _decimal(num.mag).quantize(unit, rounding=ROUND_HALF_EVEN, context=_CTX)
    if machine == school or len(_digits(_decimal(literal.value))[0]) > 17:
        return None
    sign = "-" if num.neg else ""
    text = sign + literal.text
    call = f"round({text}, {places})" if places else f"round({text})"
    if num.mag == literal.value:
        return (f"{call} in Python gives {sign}{machine:f}: {text} is stored exactly, and a tie goes to the even "
                f"digit; ({text}).toFixed({places}) in JavaScript gives {sign}{school:f}")
    return (f"{call} in Python and ({text}).toFixed({places}) in JavaScript give {sign}{machine:f}, not "
            f"{sign}{school:f}: what is stored is just short of the halfway point")


def _integer_note(written: Fraction, literal: Optional[Literal], num: Num, fmt: Format) -> Optional[str]:
    limit = 2 ** fmt.precision
    if written.denominator != 1 or written < limit or num.mag is None:
        return None
    step = int(_step(num.mag, fmt))
    if num.mag != written:
        text = (f"above 2^{fmt.precision} = {limit} not every integer has a {fmt.name}: here only multiples of "
                f"{step if step < 10 ** 21 else '2^' + str(_log2(Fraction(step)))} do, so this one changes")
        if fmt is DOUBLE and literal is not None and literal.text.isdigit():
            text += ("; JavaScript's JSON.parse, and any JSON reader that uses doubles, changes such an ID "
                     "silently, so send it as a string")
        return text
    if written == limit:
        return (f"2^{fmt.precision} is where integers stop being safe: {limit + 1} has no {fmt.name} and "
                f"becomes {limit}")
    return (f"this integer is stored exactly, but above 2^{fmt.precision} = {limit} most are not: another integer "
            "close to it can end up as this same number")


def _value_lines(heading: str, num: Num, written: Optional[Fraction], literal: Optional[Literal],
                 fmt: Format) -> List[str]:
    lines = [f"{heading} as {fmt.label}"]
    notes = []
    if num.mag is None:
        lines.append(_row("stored", python_repr(num, fmt)))
        lines.append(_row("bits", _bits(num, fmt)))
        if written is not None:
            notes.append(f"it overflows: the largest {fmt.name} is "
                         f"{_near(Num(False, largest(fmt)), fmt)}")
        else:
            notes.append("infinity equals itself; inf - inf and inf * 0 give NaN; JSON has no way to write it")
    else:
        signed = _signed(num)
        error = signed - (-written if num.neg else written) if written is not None else None
        lines.append(_row("stored", ("-" if num.neg and not num.mag else "") + show(signed)))
        if error is not None:
            lines.append(_row("error", _off_by(error, num, fmt) if error else "none, it is stored exactly"))
        lines.append(_row("prints", _printed(num, fmt)))
        lines.append(_row("bits", _bits(num, fmt)))
        lines.append(_row("neighbors", _neighbours(num, fmt)))
        source = num.mag if written is None else written
        for other in FORMATS:
            if other is not fmt:
                lines.append(_row(other.name, _narrow(source, num.neg, other)))
        if written is not None:
            through = round_to(num.mag, SINGLE)
            if fmt is DOUBLE and through is not None and through != round_to(written, SINGLE):
                notes.append(f"rounded to a double first and then to float32, as numpy.float32(x) does, it becomes "
                             f"{show(-through if num.neg else through)} instead")
            if written and not num.mag:
                notes.append(f"it underflows to zero: the smallest {fmt.name} above zero is "
                             f"{python_repr(_at(1, fmt), fmt)}")
            if literal is not None:
                notes.append(_rounding_note(literal, num, fmt))
            notes.append(_integer_note(written, literal, num, fmt))
            if error and written.denominator != 1 and written > Fraction(1, 10 ** 6):
                notes.append("no binary fraction equals this decimal; for money or exact decimals use a decimal "
                             "type (Python: Decimal(\"...\") with quotes) or whole cents, and compare floats with a "
                             "tolerance (math.isclose)")
        if num.neg and not num.mag:
            notes.append("negative zero: it equals 0.0, but keeps its sign (math.copysign, 1/x in JavaScript)")
    notes = [note for note in notes if note]
    if notes:
        lines += ["Notes"] + [f"  - {note}" for note in notes]
    return lines


def _calculation_lines(text: str, calc: _Calculation) -> List[str]:
    fmt, num, exact = calc.fmt, calc.value, calc.exact
    signed = _signed(num)
    lines = [f"{text}, worked out in {fmt.name} arithmetic (each step rounded)",
             _row("result", _printed(num, fmt)),
             _row("stored", ("-" if num.neg and not num.mag else "") + show(signed))]
    if exact is None:
        lines.append(_row("exactly", "undefined: without rounding this divides by zero"))
        return lines
    if exact == signed:
        lines.append(_row("exactly", "the same: no rounding error is left in the result"))
        return lines
    fraction = f" = {exact}" if not _terminates(exact) and len(show(Fraction(exact.denominator))) < 12 \
        and len(show(Fraction(exact.numerator))) < 12 else ""
    lines.append(_row("exactly", show(exact) + fraction))
    lines.append(_row("error", _brief(signed - exact)))
    nearest = Num(exact < 0, round_to(abs(exact), fmt))
    if nearest.mag is not None:
        steps = _index(num, fmt) - _index(nearest, fmt)
        if steps:
            count = f"{abs(steps)} step{'' if abs(steps) == 1 else 's'}" if abs(steps) < 10 ** 6 else "many steps"
            lines.append(_row("nearest", f"{python_repr(nearest, fmt)} is the closest {fmt.name} to the exact answer; "
                                         f"the result is {count} {'above' if steps > 0 else 'below'} it"))
        else:
            lines.append(_row("nearest", f"the result is the closest {fmt.name} to the exact answer"))
    return lines


def _holds(operator: str, a: Fraction, b: Fraction) -> bool:
    return {"==": a == b, "!=": a != b, "<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[operator]


def _side(text: str, fmt: Format) -> _Calculation:
    calc = _Calculation(text, fmt)
    if calc.value.mag is None:
        raise calc._overflow()
    return calc


def _comparison_lines(text: str, left: str, operator: str, right: str, fmt: Format) -> List[str]:
    a, b = _side(left, fmt), _side(right, fmt)
    x, y = _signed(a.value), _signed(b.value)
    answer = _holds(operator, x, y)
    lines = [f"{text} is {answer} in {fmt.name} arithmetic",
             _row("left", f"{python_repr(a.value, fmt)}, stored {show(x)}"),
             _row("right", f"{python_repr(b.value, fmt)}, stored {show(y)}")]
    if a.exact is not None and b.exact is not None:
        exact = _holds(operator, a.exact, b.exact)
        lines.append(_row("exactly", f"{exact}{', so rounding changed the answer' if exact != answer else ''}"))
    if x != y:
        steps = abs(_index(a.value, fmt) - _index(b.value, fmt))
        count = f" ({steps} step{'' if steps == 1 else 's'} of {fmt.name})" if steps < 10 ** 6 else ""
        lines.append(_row("apart", _brief(abs(x - y), plus=False) + count))
        if fmt is DOUBLE and operator in ("==", "!="):
            # math.isclose's own rule with its default rel_tol of 1e-9.
            close = abs(x - y) <= Fraction(1e-9) * max(abs(x), abs(y))
            lines.append(_row("tolerance", f"math.isclose(left, right) is {close}"))
    return lines


def _split_format(text: str) -> Tuple[Format, str, bool]:
    head, _, rest = text.partition(" ")
    fmt = NAMES.get(head.lower())
    return (fmt, rest.strip(), True) if fmt and rest.strip() else (DOUBLE, text, False)


def _explain(text: str) -> List[str]:
    fmt, body, named = _split_format(text)
    special = _SPECIAL.fullmatch(body)
    if special:
        if special.group(2).lower() == "nan":
            return [f"NaN as {fmt.label}", "Notes",
                    "  - not a number: the result of 0/0, inf - inf or a failed parse in JavaScript",
                    "  - every comparison with it is false, NaN == NaN included; test with math.isnan(x) or "
                    "Number.isNaN(x)",
                    "  - it spreads: any sum or product with a NaN is NaN; JSON has no way to write it"]
        return _value_lines(body, Num(special.group(1) == "-", None), None, None, fmt)
    bits = _BITS.fullmatch(body)
    if bits:
        digits = bits.group(1).replace("_", "")
        if not named:
            fmt = {16: DOUBLE, 8: SINGLE, 4: HALF}.get(len(digits), DOUBLE)
        if len(digits) != fmt.width // 4:
            raise ValueError(f"{body!r} is not a bit pattern of a {fmt.name}: write all {fmt.width // 4} hex digits"
                             + ("" if named else " (8 for a float32, 4 for a float16)"))
        num = decode(int(digits, 16), fmt)
        if num is None:
            quiet = int(digits, 16) >> (fmt.precision - 2) & 1
            return [f"The bits {body} as {fmt.label}", _row("stored", f"NaN ({'quiet' if quiet else 'signaling'})"),
                    "Notes", "  - every comparison with a NaN is false, NaN == NaN included"]
        return _value_lines(f"The bits {body}", num, None, None, fmt)
    parts = _COMPARE.split(body)
    if len(parts) == 3:
        operator = {"===": "==", "!==": "!="}.get(parts[1], parts[1])
        return _comparison_lines(body, parts[0], operator, parts[2], fmt)
    if len(parts) > 3:
        raise ValueError("compare two sides at a time, like 0.1 + 0.2 == 0.3")
    calc = _Calculation(body, fmt)
    if calc.operations:
        return _calculation_lines(body, calc)
    literal = calc.literals[0]
    return _value_lines(body, calc.value, literal.value, literal, fmt)


def _unquote(text: str) -> str:
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'`":
        text = text[1:-1].strip()
    return text.translate(_SIGNS)


def _values(target: str) -> List[str]:
    text = _unquote(target)
    if not text:
        raise ValueError('no number given; try @float:0.1 or @float:"0.1 + 0.2"')
    if len(text) > MAX_TARGET_CHARS:
        raise ValueError(f"the value is {len(text)} characters; up to {MAX_TARGET_CHARS} are read")
    values = [part.strip() for part in re.split(r";|,\s+", text) if part.strip()]
    if not values:
        raise ValueError('no number given; try @float:0.1 or @float:"0.1 + 0.2"')
    if len(values) > MAX_VALUES:
        raise ValueError(f"{len(values)} values given; up to {MAX_VALUES} are explained at once")
    return values


def expand(target: str) -> str:
    """What ``@float:<target>`` puts into the message."""
    return "\n\n".join("\n".join(_explain(value)) for value in _values(target))


# --- suggestions --------------------------------------------------------------------------------------


def _summary(value: str) -> str:
    lines = _explain(value)
    first = lines[1].split(None, 1)
    if first[0] == "result":
        return f"{value} = {first[1]}"
    if first[0] == "left":
        return lines[0]
    if first[0] == "stored":
        if any(line.split(None, 1)[0] == "error" and "exactly" in line for line in lines):
            return f"{value} is stored exactly"
        return f"{value} is stored as {first[1]}"
    return lines[0]


def preview(query: str) -> List[Tuple[str, str, str]]:
    """Suggestions for the TUI and desktop app: (inserted text, display, meta)."""
    text = _unquote(query)
    wanted = [(text, "float")] if text else list(EXAMPLES)
    out = []
    for value, meta in wanted:
        try:
            values = _values(value)
            shown = "; ".join(_summary(one) for one in values)
        except ValueError:
            continue
        plain = not re.search(r"\s", value) and value[-1] not in ",.;!?)"
        out.append((value if plain else f'"{value}"', shown, meta))
    return out
