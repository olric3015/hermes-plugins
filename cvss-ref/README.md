# cvss-ref

`@cvss:` references for Hermes: put `@cvss:CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H` in a message
and Hermes replaces it with the score, the severity and what each part of the vector means. It reads
CVSS 2.0, 3.0, 3.1 and 4.0.

A CVSS score comes out of a formula with rounding rules (3.x) or a table of 270 classes (4.0). A model
that answers from memory can be a few tenths off, which is enough to turn a High into a Critical. With
`@cvss:` it starts from the score that the formula gives.

## Install

```
hermes plugins install cvss-ref --enable
```

Requires Hermes 0.21.5 or newer. No API key, no configuration, no dependencies.

## Use

```
@cvss:CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H     a vector: score, severity, each metric in words
@cvss:(AV:N/AC:L/Au:N/C:P/I:P/A:P)                     a CVSS 2.0 vector, with or without parentheses
@cvss:9.8/CVSS:3.1/AV:N/...                            checks the score written in front of the vector
@cvss:"CVSS:3.1/AV:N/... AV:L"                         what a change does to the score (several are fine)
@cvss:"CVSS:3.1/AV:N/..., CVSS:3.1/AV:L/..."           up to 5 vectors, compared with the first one
@cvss:7.5                                              a bare score: its severity rating
```

A value with spaces in it needs quotes. Temporal, threat, environmental and supplemental metrics are
read as well.

Example, from the end-to-end test (a one-shot `hermes chat` turn). The message
`Is the advisory right: @cvss:"9.8 CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H AV:L"?`
reaches the model as the message followed by:

```
CVSS 3.1 score 8.8, High (base score)
  vector  CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H
  AV:N    Attack Vector: network, remote, possibly across the internet
  AC:L    Attack Complexity: low, works repeatably
  PR:L    Privileges Required: low, an ordinary user account
  UI:N    User Interaction: none
  S:U     Scope: unchanged, the damage stays within the same security authority
  C:H     Confidentiality: high, all or critical data is disclosed
  I:H     Integrity: high, all or critical data can be changed
  A:H     Availability: high, service can be denied completely or seriously
  parts   exploitability 2.8, impact 5.9 (of the base score)
With AV:L: 7.8 High (was 8.8 High, -1.0)
  vector  CVSS:3.1/AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H
Notes
  - the score written with it, 9.8, does not match: this vector gives base 8.8
  - a score without environmental metrics rates the flaw in general, not the risk to one system
```

What it points out when it applies:

- **Which score this is**: base, temporal or environmental in 2.0 and 3.x; CVSS-B, BT, BE or BTE in 4.0.
- **CVSS 4.0's threat default**: without Exploit Maturity (`E`) it assumes attacks are happening. The
  note gives the score with a proof of concept only and with no known exploit.
- **CVSS 3.0 and 3.1**: when the same metrics score differently under 3.1.
- **How the vector was read**: a missing `CVSS:` prefix, metrics in an order that CVSS 4.0 does not
  allow, metrics set to "not defined".
- **The 2.0 ratings**: they are NVD's, not part of CVSS 2.0, and have no Critical.

Errors say what is wrong (`UI:P is not a CVSS 3.1 value; User Interaction takes N, R`, or which metrics
a vector lacks) and reach the model under Hermes's context warnings.

### Suggestions

In the TUI and the desktop app, `@cvss:` followed by a vector previews its score as a suggestion
(`CVSS 3.1: 9.8 Critical`); with nothing typed yet, it offers three examples. The classic CLI does not
show reference suggestions.

## What it does not do

cvss-ref scores the vector you write. It does not look up a CVE, and it does not judge whether the
vector describes the flaw correctly. A CVSS score is a severity, not a risk: whether your system is
exposed, or whether the flaw is being exploited, is only in it as far as the metrics say so.

## Security and footprint

- `register()` only registers one context reference provider (`@cvss:`).
- It reads nothing but the text of the reference itself, and only when you write `@cvss:` in a message.
- No network access, no subprocesses, no downloads, no credentials read, no files read or written. The
  plugin keeps no copy of what you write, but the `@cvss:` reference and the explanation become part of
  the message sent to your model provider and saved in the session history.
- Standard library only (`re`, `fractions`).

## Development

```
python -m pytest tests                                          # unit tests, no Hermes needed
PYTHONPATH=<hermes checkout> python tests/e2e/cvss_ref_e2e.py   # real hermes chat turns and TUI suggestions
hermes plugins validate cvss-ref
```

Scores are computed on exact fractions. The tests hold them against published scores and against Red
Hat's [`cvss`](https://pypi.org/project/cvss/) package (test-only): every 2.0, 3.0 and 3.1 base vector,
a sample of the 4.0 ones, and random vectors with optional metrics in all four versions.

## Changes

- **1.0.0**: first release.

MIT licensed. The CVSS 4.0 score table in `v4scores.py` comes from FIRST's
[reference calculator](https://github.com/FIRSTdotorg/cvss-v4-calculator) (BSD 2-Clause; its notice is
in that file). CVSS is owned by FIRST.Org, Inc.; this plugin is not affiliated with FIRST.
