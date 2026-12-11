# semver-ref

`@semver:` references for Hermes: put `@semver:"^0.2.3"` or `@semver:"1.4.2 1.9.9-beta.1 ^1.2.0"`
in a message and Hermes replaces it with what the range allows, which of the versions match and
why, or how a list of versions sorts. Every answer is worked out on your machine the way npm's
`semver` package (version 7, default options) works it out.

Version ranges are easy to get almost right. `^0.2.3` does not allow 0.3.0, `^1.2.0` does not
match 1.9.9-beta.1, `1.2.3 - 2.3` allows 2.3.9, and 1.0.0-beta.11 sorts after 1.0.0-beta.2. A
model reasoning about a `package.json` or a lockfile by eye gets these wrong; with `@semver:` it
gets npm's own answer, with the reason.

## Install

```
hermes plugins install semver-ref --enable
```

Requires Hermes 0.21.5 or newer. No API key, no configuration, no dependencies.

## Use

```
@semver:1.4.0-beta.2+exp.sha.5114f85      one version: its parts, and what ^ and ~ on it allow
@semver:"^0.2.3"                          a range: what it means, in words, and the lowest version it allows
@semver:"1.1.9 1.4.2 2.0.0 ^1.2.0"        versions, then a range: which match and why, and the highest match
@semver:"1.0.0-rc.1 1.0.0 1.0.0-beta.11"  versions only: sorted, with the reason for each step
```

A value with a space, `<` or `>` goes in quotes. Write the versions first and the range last; a
version on its own is read as a version, so to test against an exact version write `=1.2.3`. Up
to 20 versions.

Example, from the end-to-end test (a one-shot `hermes chat` turn). The message
`Which of these will npm install? @semver:"1.1.9 1.4.2 1.9.9-beta.1 2.0.0 ^1.2.0" and is @semver:^0.2.3.`
reaches the model as the message followed by:

```
Range ^1.2.0 means >=1.2.0 <2.0.0-0
  (at least 1.2.0 and below 2.0.0)
  1.1.9         no   below 1.2.0
  1.4.2         yes
  1.9.9-beta.1  no   pre-release: no comparator here names a 1.9.9 pre-release, so npm leaves it out
  2.0.0         no   not below 2.0.0
Highest match: 1.4.2 (npm maxSatisfying)
Notes
  - <2.0.0-0 means below 2.0.0; the -0 also keeps 2.0.0's own pre-releases out
  - pre-releases match only when a comparator in the same set names a pre-release of the same major.minor.patch

Range ^0.2.3 (npm semver 7 rules)
  means: >=0.2.3 <0.3.0-0
  in words: at least 0.2.3 and below 0.3.0
  lowest version it allows: 0.2.3
Notes
  - with major 0, ^ stays within the minor (^0.2.3 allows 0.2.x only) and with 0.0 within the patch (^0.0.3 allows 0.0.3 only); ^1.2.3 would allow anything below 2.0.0
  - <0.3.0-0 means below 0.3.0; the -0 also keeps 0.3.0's own pre-releases out
  - pre-releases (1.2.3-beta) match only when a comparator in the same set names a pre-release of the same major.minor.patch; *, x and ^1.2.0 never match 1.3.0-beta
```

What it reads, all with npm's rules:

- **Ranges**: `^`, `~` and `~>`, x-ranges (`1.x`, `1.2.*`, `1`), hyphen ranges (`1.2.3 - 2.3`),
  comparators (`>=1.2.0 <2`), sets joined by `||`, and `*`. The `means:` line is the range as npm
  rewrites it (`new Range(...).range`).
- **Matching**: each version against the range, with the comparator that fails or the
  pre-release rule that keeps it out, and the highest match (`maxSatisfying`).
- **Ordering**: SemVer 2.0.0 precedence, with build metadata as npm's tie-break
  (`semver.sort`), and for two versions the kind of change between them (`semver.diff`).
- **Notes** for the usual surprises: caret ranges on 0.x, the `-0` in upper bounds, partial
  upper ends of hyphen ranges, and a leading `v`.

Errors say what npm refuses (`'01.2.3' is not a version or a range npm accepts ... (SemVer numbers
have no leading zeros)`) and reach the model under Hermes's context warnings.

### Suggestions

In the TUI and the desktop app, `@semver:` followed by a value previews it as a suggestion
(`^1.2 = >=1.2.0 <2.0.0-0`, `1.9.9-beta.1 in ^1.2.0: no`); with nothing typed it offers three
examples. The classic CLI does not show reference suggestions.

## How it is checked

The test suite holds semver-ref against npm's real `semver` package (7.8.6, run with Node): the
version and range strings in that package's range, comparison and validity test fixtures, and
over 30,000 generated cases of version parsing, comparison, sorting, `diff`, range rewriting,
`satisfies`, `maxSatisfying` and `minVersion`, must give the same answer. CI runs this on
Linux, macOS and Windows.

## What it does not do

semver-ref uses npm's rules only. Python (PEP 440), Cargo, Composer, Maven and Go modules read
versions and ranges differently, and npm's `loose` and `includePrerelease` options are not
offered. It does not look up which versions of a package exist.

## Security and footprint

- `register()` only registers one context reference provider (`@semver:`).
- It reads nothing but the text of the reference itself, and only when you write `@semver:` in a
  message.
- No network access, no subprocesses, no downloads, no credentials read, no files read or
  written. The plugin keeps no copy of what you give it, but the `@semver:` reference and the
  explanation become part of the message sent to your model provider and saved in the session
  history.
- Standard library only (`re`, `functools`).

## Development

```
python -m pytest tests                                            # unit tests, no Hermes needed
SEMVER_PACKAGE=<node-semver checkout> python -m pytest tests      # also compare with npm semver (needs node)
PYTHONPATH=<hermes checkout> python tests/e2e/semver_ref_e2e.py   # real hermes chat turns and TUI suggestions
hermes plugins validate semver-ref
```

## Changes

- **1.0.0**: first release.

MIT licensed.
