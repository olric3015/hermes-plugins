# float-ref

`@float:` references for Hermes: put `@float:0.1`, `@float:9007199254740993` or
`@float:"0.1 + 0.2 == 0.3"` in a message and Hermes replaces it with what the computer really
stores: the exact value and its rounding error, how Python and JavaScript print it, its bits, the
numbers next to it, what float32, float16 and bfloat16 make of it, and how a small calculation
comes out.

These answers are digits, and digits are easy to get wrong from memory: which double is nearest to
0.1, whether a 17-digit ID survives `JSON.parse`, why `round(2.675, 2)` gives 2.67. With `@float:`
the model starts from numbers that were worked out, not recalled.

## Install

```
hermes plugins install float-ref --enable
```

Requires Hermes 0.21.5 or newer. No API key, no configuration, no dependencies.

## Use

```
@float:0.1                     a decimal number (1e-7 and 1_000.5 work too), read as a double
@float:0.1+0.2                 a calculation with + - * / and parentheses
@float:0.1+0.2==0.3            a comparison: == != < <= > >=
@float:"f32 16777217"          the same in another format: float32 (f32), float16 (f16), bfloat16 (bf16)
@float:0x3FB999999999999A      a bit pattern: 16 hex digits for a double, 8 for a float32, 4 for a float16
@float:0x1.8p1                 a C or Python hex float; inf and nan are read as well
@float:"0.1, 2.675"            several values at once (up to 10)
```

Write decimals with a dot; a value with spaces in it needs quotes.

Example, from the end-to-end test (a one-shot `hermes chat` turn). The message
`Why does @float:0.1+0.2==0.3 fail, and what is @float:0.1.`
reaches the model as the message followed by:

```
0.1+0.2==0.3 is False in double arithmetic
  left      0.30000000000000004, stored 0.3000000000000000444089209850062616169452667236328125
  right     0.3, stored 0.299999999999999988897769753748434595763683319091796875
  exactly   True, so rounding changed the answer
  apart     5.55e-17 (1 step of double)
  tolerance math.isclose(left, right) is True

0.1 as a double (binary64: Python float, JavaScript number, C double)
  stored    0.1000000000000000055511151231257827021181583404541015625
  error     +5.55e-18 (0.4 of a step)
  prints    0.1
  bits      0x3FB999999999999A, which is 7205759403792794 * 2^-56
  neighbors 0.09999999999999999 below, 0.10000000000000002 above; the step here is 1.39e-17
  float32   0.100000001490116119384765625, off by +1.49e-09
  float16   0.0999755859375, off by -2.44e-05
  bfloat16  0.10009765625, off by +9.77e-05
Notes
  - no binary fraction equals this decimal; for money or exact decimals use a decimal type (Python: Decimal("...") with quotes) or whole cents, and compare floats with a tolerance (math.isclose)
```

What it points out when it applies:

- **Large integers**: past 2^53 a double cannot hold every integer, so an ID like
  9007199254740993 silently becomes 9007199254740992 in JavaScript and in any JSON reader that uses
  doubles.
- **Rounding a 5**: when `round(2.675, 2)` or `toFixed(2)` gives less than school rounding, and why;
  and when Python and JavaScript differ on an exact tie (`round(2.5)` is 2, `(2.5).toFixed(0)` is 3).
- **Calculations**: the result after rounding every step, the exact answer, and how many steps apart
  they are. For `==`, whether `math.isclose` would accept the pair.
- **Narrow formats**: what the value becomes as a float32, float16 or bfloat16, or that it overflows
  or vanishes there; and the rare value that changes when it goes through a double on its way to
  float32.
- **The edges**: overflow to infinity, underflow to zero, subnormal numbers, negative zero, NaN.

Errors say what is wrong (`'1,5' has a comma inside a number: write decimals with a dot (1.5)`,
a calculation that divides by zero or overflows) and reach the model under Hermes's context warnings.

### Suggestions

In the TUI and the desktop app, `@float:` followed by a number previews it as a suggestion
(`0.1+0.2 = 0.30000000000000004`); with nothing typed yet, it offers three examples. The classic CLI
does not show reference suggestions.

## What it does not do

float-ref works out the number you write; it does not run your program. Real programs can differ
where a compiler reorders or fuses operations (fused multiply-add) or keeps extra precision between
steps. Calculations have the four basic operations only: no powers, functions or variables.

## Security and footprint

- `register()` only registers one context reference provider (`@float:`).
- It reads nothing but the text of the reference itself, and only when you write `@float:` in a
  message. Calculations are read by a small parser of its own; nothing you write is run as code.
- No network access, no subprocesses, no downloads, no credentials read, no files read or
  written. The plugin keeps no copy of what you write, but the `@float:` reference and the
  explanation become part of the message sent to your model provider and saved in the session
  history.
- Standard library only (`re`, `decimal`, `fractions`). Length, exponent and the number of operations
  are capped, so a reference cannot start an endless calculation.

## Development

```
python -m pytest tests                                           # unit tests, no Hermes needed
PYTHONPATH=<hermes checkout> python tests/e2e/float_ref_e2e.py   # real hermes chat turns and TUI suggestions
hermes plugins validate float-ref
```

The plugin does its own rounding on exact fractions, and the tests hold it against other
implementations: Python's float for reading, printing, neighbors and thousands of random
calculations, `struct` for float32 and float16, the C library's `strtof` for decimals read as
float32, and Node.js for how JavaScript prints numbers and what `toFixed` gives.

## Changes

- **1.0.0**: first release.

MIT licensed.
