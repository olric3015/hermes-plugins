"""Semantic versions for ``@semver:``: what a version, a list of versions or an npm range means.

Standard library only (``re``): nothing here imports Hermes, so it runs unchanged under the admission
probe and in unit tests. Parsing, ordering and range matching follow npm's ``semver`` package
(version 7, default options: not loose, pre-releases not included) step by step, so the tests can
hold every answer against the real package.
"""

from __future__ import annotations

import functools
import re
from typing import Dict, List, Optional, Sequence, Tuple, Union

MAX_TARGET_CHARS = 1_000
MAX_VERSIONS = 20
MAX_LENGTH = 256                    # npm refuses a longer version string
MAX_SAFE_INTEGER = 2 ** 53 - 1      # npm refuses a larger major, minor or patch

EXAMPLES = ("^1.2.3", "1.4.2 ^1.2.0", "1.0.0-alpha 1.0.0-beta 1.0.0")

# JavaScript's \s, which npm's regexes use (constants.js WHITESPACE_CHARACTERS).
_WS_CHARS = ("\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009"
             "\u200a\u2028\u2029\u202f\u205f\u3000\ufeff")
_S = "[" + "".join(f"\\u{ord(c):04x}" for c in _WS_CHARS) + "]"

# npm semver internal/re.js, with \d spelled [0-9] (Python's \d also takes other digits) and
# $ spelled \Z (Python's $ also matches before a final newline).
_NUM = r"0|[1-9][0-9]*"
_NUM_LOOSE = r"[0-9]+"
_NONNUM = r"[0-9]*[a-zA-Z-][a-zA-Z0-9-]*"
_MAIN = rf"({_NUM})\.({_NUM})\.({_NUM})"
_MAIN_LOOSE = rf"({_NUM_LOOSE})\.({_NUM_LOOSE})\.({_NUM_LOOSE})"
_PRE_ID = rf"(?:{_NONNUM}|{_NUM})"
_PRE_ID_LOOSE = rf"(?:{_NONNUM}|{_NUM_LOOSE})"
_PRE = rf"(?:-({_PRE_ID}(?:\.{_PRE_ID})*))"
_PRE_LOOSE = rf"(?:-?({_PRE_ID_LOOSE}(?:\.{_PRE_ID_LOOSE})*))"
_BUILD_ID = r"[a-zA-Z0-9-]+"
_BUILD = rf"(?:\+({_BUILD_ID}(?:\.{_BUILD_ID})*))"
_FULL_PLAIN = rf"v?{_MAIN}{_PRE}?{_BUILD}?"
_LOOSE_PLAIN = rf"[v={_S[1:-1]}]*{_MAIN_LOOSE}{_PRE_LOOSE}?{_BUILD}?"
_GTLT = r"((?:<|>)?=?)"
_XR_ID = rf"{_NUM}|x|X|\*"
_XRANGE_PLAIN = (rf"[v={_S[1:-1]}]*({_XR_ID})(?:\.({_XR_ID})(?:\.({_XR_ID})(?:{_PRE})?{_BUILD}?)?)?")



def _safe(pattern: str) -> str:
    r"""npm's ``makeSafeRegex``: every regex it uses caps \s, \d and identifier runs (re.js)."""
    for token, cap in ((_S, 1), ("[0-9]", MAX_LENGTH), ("[a-zA-Z0-9-]", MAX_LENGTH - 6)):
        pattern = pattern.replace(token + "*", f"{token}{{0,{cap}}}").replace(token + "+", f"{token}{{1,{cap}}}")
    return pattern


def _rx(pattern: str) -> "re.Pattern[str]":
    return re.compile(_safe(pattern))


_FULL = _rx(rf"\A{_FULL_PLAIN}\Z")
_BUILD_RE = _rx(_BUILD)
_BUILD_STRIP = re.compile(_BUILD)  # range.js BUILDSTRIPRE: built from src, so not capped
_XRANGE = _rx(rf"\A{_GTLT}{_S}*{_XRANGE_PLAIN}\Z")
_TILDE_TRIM = _rx(rf"({_S}*)(?:~>?){_S}+")
_TILDE = _rx(rf"\A(?:~>?){_XRANGE_PLAIN}\Z")
_CARET_TRIM = _rx(rf"({_S}*)\^{_S}+")
_CARET = _rx(rf"\A\^{_XRANGE_PLAIN}\Z")
_COMPARATOR = _rx(rf"\A{_GTLT}{_S}*({_FULL_PLAIN})\Z|\A\Z")
_COMPARATOR_TRIM = _rx(rf"({_S}*){_GTLT}{_S}*({_LOOSE_PLAIN}|{_XRANGE_PLAIN})")
_HYPHEN = _rx(rf"\A{_S}*({_XRANGE_PLAIN}){_S}+-{_S}+({_XRANGE_PLAIN}){_S}*\Z")
_STAR = _rx(rf"(<|>)?=?{_S}*\*")
_GTE0 = _rx(rf"\A{_S}*>={_S}*0\.0\.0{_S}*\Z")
_SPACES = re.compile(rf"{_S}+")
_DIGITS = re.compile(r"\A[0-9]+\Z")
_NEEDS_QUOTES = re.compile(r"""[\s()\[\]{}<>"'`]""")
_LEADING_ZERO = re.compile(r"(?:^|[^0-9a-zA-Z])0[0-9]")
_ZERO_CARET = re.compile(rf"\^{_S}*[v=]*0\.")


def _strip(text: str) -> str:
    return text.strip(_WS_CHARS)


class SemVerError(ValueError):
    """A version or range npm's semver package would refuse."""


Ident = Union[int, str]


class Version:
    """A parsed version, as npm's ``SemVer`` class holds it."""

    def __init__(self, text: str):
        if len(text) > MAX_LENGTH:
            raise SemVerError(f"a version is at most {MAX_LENGTH} characters")
        match = _FULL.match(_strip(text))
        if not match:
            raise SemVerError(f"{text!r} is not a valid SemVer version")
        self.raw = text
        self.major, self.minor, self.patch = (int(match.group(i)) for i in (1, 2, 3))
        for name, number in (("major", self.major), ("minor", self.minor), ("patch", self.patch)):
            if number > MAX_SAFE_INTEGER:
                raise SemVerError(f"the {name} number of {text!r} is larger than npm accepts "
                                  f"({MAX_SAFE_INTEGER})")
        self.prerelease: List[Ident] = []
        if match.group(4):
            for part in match.group(4).split("."):
                if _DIGITS.match(part) and int(part) < MAX_SAFE_INTEGER:
                    self.prerelease.append(int(part))
                else:
                    self.prerelease.append(part)
        self.build: List[str] = match.group(5).split(".") if match.group(5) else []
        self.version = f"{self.major}.{self.minor}.{self.patch}"
        if self.prerelease:
            self.version += "-" + ".".join(str(part) for part in self.prerelease)

    @classmethod
    def bumped(cls, base: "Version", *, patch: int = 0, extra_pre: Optional[int] = None) -> "Version":
        """A copy with patch raised or a pre-release field added, unchecked, as minVersion builds it."""
        copy = cls.__new__(cls)
        copy.raw, copy.build = base.version, []
        copy.major, copy.minor, copy.patch = base.major, base.minor, base.patch + patch
        copy.prerelease = list(base.prerelease) + ([] if extra_pre is None else [extra_pre])
        copy.version = f"{copy.major}.{copy.minor}.{copy.patch}"
        if copy.prerelease:
            copy.version += "-" + ".".join(str(part) for part in copy.prerelease)
        return copy

    @property
    def main(self) -> Tuple[int, int, int]:
        return self.major, self.minor, self.patch

    def __repr__(self) -> str:
        return f"Version({self.version!r})"


def compare_identifiers(a: Ident, b: Ident) -> int:
    """npm's ``compareIdentifiers``: numbers before words, numbers by value, words by ASCII."""
    a_num, b_num = bool(_DIGITS.match(str(a))), bool(_DIGITS.match(str(b)))
    if a_num and b_num:
        x, y = float(a), float(b)  # JavaScript compares them as doubles
        return 0 if x == y else (-1 if x < y else 1)
    if a_num and not b_num:
        return -1
    if b_num and not a_num:
        return 1
    return 0 if a == b else (-1 if str(a) < str(b) else 1)


def _compare_lists(a: Sequence[Ident], b: Sequence[Ident]) -> int:
    i = 0
    while True:
        x = a[i] if i < len(a) else None
        y = b[i] if i < len(b) else None
        if x is None and y is None:
            return 0
        if y is None:
            return 1
        if x is None:
            return -1
        if x != y:
            return compare_identifiers(x, y)
        i += 1


def compare_main(a: Version, b: Version) -> int:
    return (a.main > b.main) - (a.main < b.main)


def compare_pre(a: Version, b: Version) -> int:
    if a.prerelease and not b.prerelease:
        return -1
    if b.prerelease and not a.prerelease:
        return 1
    if not a.prerelease:
        return 0
    return _compare_lists(a.prerelease, b.prerelease)


def compare(a: Version, b: Version) -> int:
    """SemVer precedence: -1, 0 or 1. Build metadata does not count."""
    if a.version == b.version:
        return 0
    return compare_main(a, b) or compare_pre(a, b)


def compare_build(a: Version, b: Version) -> int:
    """npm's ``compareBuild``, the order ``semver.sort`` uses: precedence, then build metadata."""
    return compare(a, b) or _compare_lists(a.build, b.build)


def sort_versions(versions: Sequence[Version]) -> List[Version]:
    return sorted(versions, key=functools.cmp_to_key(compare_build))


def diff(a: Version, b: Version) -> Optional[str]:
    """npm's ``semver.diff``: the kind of change between two versions, or None when equal."""
    comparison = compare(a, b)
    if comparison == 0:
        return None
    high, low = (a, b) if comparison > 0 else (b, a)
    if low.prerelease and not high.prerelease:
        if not low.patch and not low.minor:
            return "major"
        if compare_main(low, high) == 0:
            return "minor" if low.minor and not low.patch else "patch"
    prefix = "pre" if high.prerelease else ""
    if a.major != b.major:
        return prefix + "major"
    if a.minor != b.minor:
        return prefix + "minor"
    if a.patch != b.patch:
        return prefix + "patch"
    return "prerelease"


# --------------------------------------------------------------------------------------- ranges

class Comparator:
    """One ``<op><version>`` test; ``version`` is None for npm's ANY (matches every version)."""

    def __init__(self, text: str):
        text = " ".join(_SPACES.split(_strip(text)))
        match = _COMPARATOR.match(text)
        if not match:
            raise SemVerError(f"{text!r} is not a valid range part")
        operator = match.group(1) or ""
        self.operator = "" if operator == "=" else operator
        self.version: Optional[Version] = Version(match.group(2)) if match.group(2) else None
        self.value = "" if self.version is None else self.operator + self.version.version

    def test(self, version: Version) -> bool:
        if self.version is None:
            return True
        c = compare(version, self.version)
        return {"": c == 0, ">": c > 0, ">=": c >= 0, "<": c < 0, "<=": c <= 0}[self.operator]

    def __repr__(self) -> str:
        return f"Comparator({self.value!r})"


def _is_x(part: Optional[str]) -> bool:
    return not part or part.lower() == "x" or part == "*"


def _bad_x_order(major, minor, patch) -> bool:
    return (_is_x(major) and not _is_x(minor)) or (_is_x(minor) and bool(patch) and not _is_x(patch))


def _tilde(comp: str) -> str:
    def replace(m):
        major, minor, patch, pre = m.group(1), m.group(2), m.group(3), m.group(4)
        if _is_x(major):
            return ""
        if _is_x(minor):
            return f">={major}.0.0 <{int(major) + 1}.0.0-0"
        if _is_x(patch):
            return f">={major}.{minor}.0 <{major}.{int(minor) + 1}.0-0"
        if pre:
            return f">={major}.{minor}.{patch}-{pre} <{major}.{int(minor) + 1}.0-0"
        return f">={major}.{minor}.{patch} <{major}.{int(minor) + 1}.0-0"
    return _TILDE.sub(replace, comp, count=1)


def _caret(comp: str) -> str:
    def replace(m):
        major, minor, patch, pre = m.group(1), m.group(2), m.group(3), m.group(4)
        if _is_x(major):
            return ""
        if _is_x(minor):
            return f">={major}.0.0 <{int(major) + 1}.0.0-0"
        if _is_x(patch):
            if major == "0":
                return f">={major}.{minor}.0 <{major}.{int(minor) + 1}.0-0"
            return f">={major}.{minor}.0 <{int(major) + 1}.0.0-0"
        low = f">={major}.{minor}.{patch}" + (f"-{pre}" if pre else "")
        if major == "0":
            if minor == "0":
                return f"{low} <{major}.{minor}.{int(patch) + 1}-0"
            return f"{low} <{major}.{int(minor) + 1}.0-0"
        return f"{low} <{int(major) + 1}.0.0-0"
    return _CARET.sub(replace, comp, count=1)


def _xrange(comp: str) -> str:
    comp = _strip(comp)

    def replace(m):
        whole = m.group(0)
        op, major, minor, patch = m.group(1), m.group(2), m.group(3), m.group(4)
        if _bad_x_order(major, minor, patch):
            return comp
        x_major = _is_x(major)
        x_minor = x_major or _is_x(minor)
        x_patch = x_minor or _is_x(patch)
        if op == "=" and x_patch:
            op = ""
        pre = ""
        if x_major:
            return "<0.0.0-0" if op in (">", "<") else "*"
        if op and x_patch:
            M = int(major)
            m_ = 0 if x_minor else int(minor)
            p = 0
            if op == ">":
                op = ">="
                if x_minor:
                    M, m_, p = M + 1, 0, 0
                else:
                    m_, p = m_ + 1, 0
            elif op == "<=":
                op = "<"
                if x_minor:
                    M += 1
                else:
                    m_ += 1
            if op == "<":
                pre = "-0"
            return f"{op}{M}.{m_}.{p}{pre}"
        if x_minor:
            return f">={major}.0.0 <{int(major) + 1}.0.0-0"
        if x_patch:
            return f">={major}.{minor}.0 <{major}.{int(minor) + 1}.0-0"
        return whole
    return _XRANGE.sub(replace, comp, count=1)


def _hyphen(m) -> str:
    start, fM, fm, fp = m.group(1), m.group(2), m.group(3), m.group(4)
    end, tM, tm, tp, tpre = m.group(7), m.group(8), m.group(9), m.group(10), m.group(11)
    if _is_x(fM):
        low = ""
    elif _is_x(fm):
        low = f">={fM}.0.0"
    elif _is_x(fp):
        low = f">={fM}.{fm}.0"
    else:
        low = f">={start}"
    if _is_x(tM):
        high = ""
    elif _is_x(tm):
        high = f"<{int(tM) + 1}.0.0-0"
    elif _is_x(tp):
        high = f"<{tM}.{int(tm) + 1}.0-0"
    elif tpre:
        high = f"<={tM}.{tm}.{tp}-{tpre}"
    else:
        high = f"<={end}"
    return _strip(f"{low} {high}")


def _each(comp: str, step, *, strip_first: bool = True) -> str:
    text = _strip(comp) if strip_first else comp
    return " ".join(step(part) for part in _SPACES.split(text))


def _parse_comparator(comp: str) -> str:
    comp = _BUILD_RE.sub("", comp, count=1)
    comp = _each(comp, _caret)
    comp = _each(comp, _tilde)
    comp = _each(comp, _xrange, strip_first=False)
    return _STAR.sub("", _strip(comp), count=1)


def _parse_set(text: str) -> List[Comparator]:
    text = _BUILD_STRIP.sub("", text)
    text = _HYPHEN.sub(_hyphen, text, count=1)
    text = _COMPARATOR_TRIM.sub(lambda m: m.group(1) + m.group(2) + m.group(3), text)
    text = _TILDE_TRIM.sub(lambda m: m.group(1) + "~", text)
    text = _CARET_TRIM.sub(lambda m: m.group(1) + "^", text)
    joined = " ".join(_parse_comparator(part) for part in text.split(" "))
    parts = [_GTE0.sub("", _strip(part), count=1) for part in _SPACES.split(joined)]
    seen: Dict[str, Comparator] = {}
    for comp in [Comparator(part) for part in parts]:  # npm builds them all first: any bad one fails
        if comp.value == "<0.0.0-0":
            return [comp]
        seen[comp.value] = comp
    if len(seen) > 1 and "" in seen:
        del seen[""]
    return list(seen.values())


class Range:
    """An npm range: sets joined by ``||``, each set a list of comparators that must all pass."""

    def __init__(self, text: str):
        self.raw = " ".join(_SPACES.split(_strip(text)))
        sets = [_parse_set(_strip(part)) for part in self.raw.split("||")]
        sets = [s for s in sets if s]
        if not sets:
            raise SemVerError(f"{text!r} is not a valid range")
        if len(sets) > 1:
            first = sets[0]
            sets = [s for s in sets if s[0].value != "<0.0.0-0"]
            if not sets:
                sets = [first]
            elif len(sets) > 1:
                for s in sets:
                    if len(s) == 1 and s[0].value == "":
                        sets = [s]
                        break
        self.sets = sets

    @property
    def range(self) -> str:
        return "||".join(" ".join(c.value for c in s) for s in self.sets)

    def test(self, version: Version) -> bool:
        return any(set_allows(s, version) for s in self.sets)


def _prerelease_allowed_by(comparators: Sequence[Comparator], version: Version) -> Optional[Comparator]:
    for comp in comparators:
        if comp.version is not None and comp.version.prerelease and comp.version.main == version.main:
            return comp
    return None


def set_allows(comparators: Sequence[Comparator], version: Version) -> bool:
    """npm's ``testSet``: every comparator passes, and a pre-release needs a comparator that names a
    pre-release on the same major.minor.patch."""
    if not all(comp.test(version) for comp in comparators):
        return False
    if version.prerelease:
        return _prerelease_allowed_by(comparators, version) is not None
    return True


def max_satisfying(versions: Sequence[Version], rng: Range) -> Optional[Version]:
    best = None
    for version in versions:
        if rng.test(version) and (best is None or compare(best, version) == -1):
            best = version
    return best


def min_version(rng: Range) -> Optional[Version]:
    """npm's ``minVersion``: the lowest version the range allows, or None."""
    for text in ("0.0.0", "0.0.0-0"):
        candidate = Version(text)
        if rng.test(candidate):
            return candidate
    lowest = None
    for comparators in rng.sets:
        set_min = None
        for comp in comparators:
            if comp.version is None or comp.operator in ("<", "<="):
                continue
            candidate = Version(comp.version.version)
            if comp.operator == ">":
                if candidate.prerelease:
                    candidate = Version.bumped(candidate, extra_pre=0)
                else:
                    candidate = Version.bumped(candidate, patch=1)
            if set_min is None or compare(candidate, set_min) > 0:
                set_min = candidate
        if set_min is not None and (lowest is None or compare(lowest, set_min) > 0):
            lowest = set_min
    if lowest is not None and rng.test(lowest):
        return lowest
    return None


# --------------------------------------------------------------------------------------- words

def _bound(comp: Comparator) -> str:
    """The comparator's version, with npm's ``<X-0`` upper bound shown as X."""
    v = comp.version
    if comp.operator == "<" and v.prerelease == [0]:
        return f"{v.major}.{v.minor}.{v.patch}"
    return v.version


def _plain(comp: Comparator) -> str:
    if comp.version is None:
        return "any release"
    words = {">=": "at least", ">": "above", "<": "below", "<=": "at most", "": "exactly"}
    return f"{words[comp.operator]} {_bound(comp)}"


def _set_words(comparators: Sequence[Comparator]) -> str:
    if len(comparators) == 1 and comparators[0].value == "<0.0.0-0":
        return "nothing (no version is below 0.0.0-0)"
    return " and ".join(_plain(c) for c in comparators)


def _failure(comp: Comparator) -> str:
    v = _bound(comp)
    return {">=": f"below {v}", ">": f"not above {v}", "<": f"not below {v}",
            "<=": f"above {v}", "": f"not exactly {v}"}[comp.operator]


def _set_verdict(comparators: Sequence[Comparator], version: Version) -> Tuple[bool, str]:
    for comp in comparators:
        if not comp.test(version):
            return False, _failure(comp)
    if version.prerelease:
        allowed = _prerelease_allowed_by(comparators, version)
        if allowed is None:
            core = f"{version.major}.{version.minor}.{version.patch}"
            return False, (f"pre-release: no comparator here names a {core} pre-release, "
                           f"so npm leaves it out")
        return True, f"pre-release allowed: {allowed.value} names {version.major}.{version.minor}.{version.patch}"
    return True, ""


def verdict(rng: Range, version: Version) -> Tuple[bool, str]:
    results = [_set_verdict(s, version) for s in rng.sets]
    for ok, why in results:
        if ok:
            return True, why
    if len(results) == 1:
        return False, results[0][1]
    return False, "; ".join(f"set {i}: {why}" for i, (_ok, why) in enumerate(results, start=1))


def _why_higher(low: Version, high: Version) -> str:
    """Why ``high`` sorts after ``low`` (or why they tie)."""
    for name, a, b in (("major", low.major, high.major), ("minor", low.minor, high.minor),
                       ("patch", low.patch, high.patch)):
        if a != b:
            return f"{name} {b} > {a}"
    if compare_pre(low, high) == 0:
        if low.build == high.build:
            return "the same version"
        return "same precedence: only build metadata differs (npm's sort breaks the tie on it)"
    if not high.prerelease:
        return "a release sorts after its pre-releases"
    for i in range(max(len(low.prerelease), len(high.prerelease))):
        if i >= len(low.prerelease):
            return "more pre-release fields, the rest equal"
        a, b = low.prerelease[i], high.prerelease[i]
        if a == b or compare_identifiers(a, b) == 0:
            continue
        a_num, b_num = isinstance(a, int) or bool(_DIGITS.match(str(a))), isinstance(b, int) or bool(_DIGITS.match(str(b)))
        field = f"pre-release field {i + 1}"
        if a_num and b_num:
            return f"{field}: {b} > {a} (numbers compare as numbers)"
        if a_num:
            return f"{field}: {b!s} > {a} (a word sorts after a number)"
        return f"{field}: {b!s} > {a!s} (ASCII order)"
    return "the same precedence"


def _version_notes(version: Version, written: str) -> List[str]:
    notes = []
    stripped = _strip(written)
    if stripped.startswith("v"):
        notes.append(f"the leading v is not part of SemVer; npm reads it as {version.version}")
    if version.major == 0:
        notes.append("major 0 is for initial development (SemVer item 4): anything may change, and a "
                     "caret range on 0.x stays within that minor")
    return notes


def describe_version(version: Version, written: str) -> List[str]:
    core = f"{version.major}.{version.minor}.{version.patch}"
    shown = version.version + (f"+{'.'.join(version.build)}" if version.build else "")
    lines = [f"SemVer {shown} (read with npm semver 7 rules)",
             f"  major {version.major}, minor {version.minor}, patch {version.patch}"]
    if version.prerelease:
        lines.append(f"  pre-release {'.'.join(str(p) for p in version.prerelease)}: a pre-release of {core}, "
                     f"so it sorts below {core}")
    if version.build:
        lines.append(f"  build {'.'.join(version.build)}: metadata only; ignored when comparing and matching")
    for op in ("^", "~"):
        rng = Range(op + version.version)
        lines.append(f"  {op}{version.version} means {rng.range} ({_set_words(rng.sets[0])})")
    notes = _version_notes(version, written)
    if version.prerelease:
        notes.append(f"ranges leave pre-releases out unless a comparator in the same set names a {core} "
                     f"pre-release: >={version.major}.{version.minor}.0 does not match {version.version}, "
                     f">={core}-0 does")
    return _with_notes(lines, notes)


def _with_notes(lines: List[str], notes: List[str]) -> List[str]:
    if notes:
        lines.append("Notes")
        lines.extend(f"  - {note}" for note in notes)
    return lines


def describe_list(versions: List[Tuple[Version, str]]) -> List[str]:
    ordered = sort_versions([v for v, _w in versions])
    lines = [f"{len(ordered)} versions, lowest to highest (SemVer precedence, ordered as npm's semver.sort)"]
    width = max(len(v.version + (f"+{'.'.join(v.build)}" if v.build else "")) for v in ordered)
    for i, version in enumerate(ordered, start=1):
        shown = version.version + (f"+{'.'.join(version.build)}" if version.build else "")
        why = "" if i == 1 else f"   > {i - 1}: {_why_higher(ordered[i - 2], version)}"
        if i > 1 and compare(ordered[i - 2], version) == 0:
            why = f"   = {i - 1}: {_why_higher(ordered[i - 2], version)}"
        lines.append(f"  {i:>2}. {shown.ljust(width)}{why}".rstrip())
    top = ordered[-1]
    releases = [v for v in ordered if not v.prerelease]
    lines.append(f"Highest: {top.version}")
    if top.prerelease and releases:
        lines.append(f"Highest release (no pre-release): {releases[-1].version}")
    if len(versions) == 2:
        change = diff(versions[0][0], versions[1][0])
        if change:
            lines.append(f"Change from {versions[0][0].version} to {versions[1][0].version}: {change} "
                         f"(npm semver.diff)")
    notes = []
    for version, written in versions:
        if _strip(written).startswith("v"):
            notes.append("a leading v is not part of SemVer; npm reads it without the v")
            break
    return _with_notes(lines, notes)


def _range_notes(rng: Range, text: str) -> List[str]:
    notes = []
    if _ZERO_CARET.search(text):
        notes.append("with major 0, ^ stays within the minor (^0.2.3 allows 0.2.x only) and with 0.0 within "
                     "the patch (^0.0.3 allows 0.0.3 only); ^1.2.3 would allow anything below 2.0.0")
    if "~" in text:
        notes.append("~ allows patch updates within the minor (~1.2.3 is below 1.3.0); ~1 allows the whole 1.x")
    for part in text.split("||"):
        hyphen = _HYPHEN.match(_strip(part))
        if hyphen and not _is_x(hyphen.group(8)) and (_is_x(hyphen.group(9)) or _is_x(hyphen.group(10))):
            notes.append(f"a partial upper end covers all of it: in {_strip(part)}, {hyphen.group(7)} means "
                         f"every {hyphen.group(7)}.x")
            break
    zero_bounds = [c for s in rng.sets for c in s
                   if c.operator == "<" and c.version is not None and c.version.prerelease == [0]]
    if zero_bounds:
        bound = zero_bounds[0]
        notes.append(f"{bound.value} means below {_bound(bound)}; the -0 also keeps {_bound(bound)}'s own "
                     f"pre-releases out")
    notes.append("pre-releases (1.2.3-beta) match only when a comparator in the same set names a pre-release "
                 "of the same major.minor.patch; *, x and ^1.2.0 never match 1.3.0-beta")
    return notes


def describe_range(rng: Range, text: str) -> List[str]:
    lines = [f"Range {text} (npm semver 7 rules)", f"  means: {rng.range or '*'}"]
    if len(rng.sets) == 1:
        lines.append(f"  in words: {_set_words(rng.sets[0])}")
    else:
        lines.append(f"  in words: any one of {len(rng.sets)} sets")
        for i, comparators in enumerate(rng.sets, start=1):
            lines.append(f"    set {i}: {_set_words(comparators)}")
    lowest = min_version(rng)
    lines.append(f"  lowest version it allows: {lowest.version if lowest else 'none (no version matches)'}")
    return _with_notes(lines, _range_notes(rng, text))


def describe_matches(versions: List[Tuple[Version, str]], rng: Range, text: str) -> List[str]:
    lines = [f"Range {text} means {rng.range or '*'}",
             f"  ({_set_words(rng.sets[0]) if len(rng.sets) == 1 else f'any one of {len(rng.sets)} sets'})"]
    width = max(len(v.version) for v, _w in versions)
    for version, _written in versions:
        ok, why = verdict(rng, version)
        lines.append(f"  {version.version.ljust(width)}  {'yes' if ok else 'no '}  {why}".rstrip())
    if len(versions) > 1:
        best = max_satisfying([v for v, _w in versions], rng)
        lines.append(f"Highest match: {best.version if best else 'none'} (npm maxSatisfying)")
    notes = [n for n in _range_notes(rng, text) if not n.startswith("pre-releases")]
    if any(v.prerelease for v, _w in versions):
        notes.append("pre-releases match only when a comparator in the same set names a pre-release of the "
                     "same major.minor.patch")
    return _with_notes(lines, notes)


# --------------------------------------------------------------------------------------- input

def _unquote(text: str) -> str:
    text = _strip(text)
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'`":
        text = _strip(text[1:-1])
    return text


def _try_version(token: str) -> Optional[Version]:
    try:
        return Version(token)
    except SemVerError:
        return None


def parse(target: str):
    """Split the reference value into versions and a range: ("version" | "list" | "range" | "match", ...)."""
    text = _unquote(target)
    if not text:
        raise ValueError('nothing given; try @semver:1.2.3, @semver:"^1.2.3" or @semver:"1.4.2 ^1.2.0"')
    if len(text) > MAX_TARGET_CHARS:
        raise ValueError(f"the value is {len(text)} characters; up to {MAX_TARGET_CHARS} are read")
    tokens = [t for t in _SPACES.split(text) if t]
    versions: List[Tuple[Version, str]] = []
    rest = 0
    for token in tokens:
        bare = token.rstrip(",")
        version = _try_version(bare)
        if version is None:
            break
        versions.append((version, bare))
        rest += 1
    if rest < len(tokens) and tokens[rest] == "-" and versions:
        versions.pop()  # 1.2.3 - 2.0.0 is a hyphen range
        rest -= 1
    if len(versions) > MAX_VERSIONS:
        raise ValueError(f"{len(versions)} versions given; up to {MAX_VERSIONS} are read")
    if rest == len(tokens):
        return ("version", versions) if len(versions) == 1 else ("list", versions)
    range_text = " ".join(tokens[rest:])
    try:
        rng = Range(range_text)
    except SemVerError as exc:
        hint = " (SemVer numbers have no leading zeros)" if _LEADING_ZERO.search(range_text) else ""
        raise ValueError(f"{range_text!r} is not a version or a range npm accepts: {exc}{hint}") from None
    return ("match", versions, rng, range_text) if versions else ("range", rng, range_text)


def expand(target: str) -> str:
    """What ``@semver:<target>`` puts into the message."""
    parsed = parse(target)
    kind = parsed[0]
    if kind == "version":
        version, written = parsed[1][0]
        return "\n".join(describe_version(version, written))
    if kind == "list":
        return "\n".join(describe_list(parsed[1]))
    if kind == "range":
        return "\n".join(describe_range(parsed[1], parsed[2]))
    return "\n".join(describe_matches(parsed[1], parsed[2], parsed[3]))


def summary(target: str) -> str:
    parsed = parse(target)
    kind = parsed[0]
    if kind == "version":
        version = parsed[1][0][0]
        if version.prerelease:
            return f"{version.version}: pre-release of {version.major}.{version.minor}.{version.patch}"
        return f"{version.version}: release"
    if kind == "list":
        return f"highest of {len(parsed[1])}: {sort_versions([v for v, _w in parsed[1]])[-1].version}"
    if kind == "range":
        return f"{parsed[2]} = {parsed[1].range or '*'}"
    versions, rng = parsed[1], parsed[2]
    if len(versions) == 1:
        return f"{versions[0][0].version} in {parsed[3]}: {'yes' if rng.test(versions[0][0]) else 'no'}"
    best = max_satisfying([v for v, _w in versions], rng)
    return f"highest in {parsed[3]}: {best.version if best else 'none'}"


def _insert(text: str) -> str:
    return f'"{text}"' if _NEEDS_QUOTES.search(text) else text


def preview(query: str) -> List[Tuple[str, str, str]]:
    """Suggestions for the TUI and desktop app: (inserted text, display, meta)."""
    text = _unquote(query)
    if not text:
        return [(_insert(example), summary(example), "example") for example in EXAMPLES]
    try:
        shown = summary(text)
    except ValueError:
        return []
    return [(_insert(text), shown, "semver")]
