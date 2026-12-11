"""semver-ref: what an @semver: reference expands to, and the suggestions it offers."""

import asyncio
import json
import os
import random
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import semver_cases  # noqa: E402

HERE = Path(__file__).resolve().parent


# The range table in npm semver's README (7.8.6), lines "X := Y". Where the README writes a
# lower bound of >=0.0.0, the package drops it (replaceGTE0), so those rows show what it prints.
README_RANGES = [
    ("1.2.3 - 2.3.4", ">=1.2.3 <=2.3.4"),
    ("1.2 - 2.3.4", ">=1.2.0 <=2.3.4"),
    ("1.2.3 - 2.3", ">=1.2.3 <2.4.0-0"),
    ("1.2.3 - 2", ">=1.2.3 <3.0.0-0"),
    ("1.x", ">=1.0.0 <2.0.0-0"),
    ("1.2.x", ">=1.2.0 <1.3.0-0"),
    ("1", ">=1.0.0 <2.0.0-0"),
    ("1.2", ">=1.2.0 <1.3.0-0"),
    ("~1.2.3", ">=1.2.3 <1.3.0-0"),
    ("~1.2", ">=1.2.0 <1.3.0-0"),
    ("~1", ">=1.0.0 <2.0.0-0"),
    ("~0.2.3", ">=0.2.3 <0.3.0-0"),
    ("~0.2", ">=0.2.0 <0.3.0-0"),
    ("~0", "<1.0.0-0"),
    ("~1.2.3-beta.2", ">=1.2.3-beta.2 <1.3.0-0"),
    ("^1.2.3", ">=1.2.3 <2.0.0-0"),
    ("^0.2.3", ">=0.2.3 <0.3.0-0"),
    ("^0.0.3", ">=0.0.3 <0.0.4-0"),
    ("^1.2.3-beta.2", ">=1.2.3-beta.2 <2.0.0-0"),
    ("^0.0.3-beta", ">=0.0.3-beta <0.0.4-0"),
    ("^1.2.x", ">=1.2.0 <2.0.0-0"),
    ("^0.0.x", "<0.1.0-0"),
    ("^0.0", "<0.1.0-0"),
    ("^1.x", ">=1.0.0 <2.0.0-0"),
    ("^0.x", "<1.0.0-0"),
]


@pytest.mark.parametrize("text, expected", README_RANGES)
def test_ranges_from_the_npm_readme(sv, text, expected):
    assert sv.Range(text).range == expected


def test_the_precedence_example_of_the_semver_spec(sv):
    # SemVer 2.0.0, item 11: 1.0.0-alpha < 1.0.0-alpha.1 < 1.0.0-alpha.beta < 1.0.0-beta
    # < 1.0.0-beta.2 < 1.0.0-beta.11 < 1.0.0-rc.1 < 1.0.0.
    spec = ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta", "1.0.0-beta.2",
            "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0"]
    shuffled = spec[:]
    random.Random(3).shuffle(shuffled)
    assert [v.version for v in sv.sort_versions([sv.Version(t) for t in shuffled])] == spec
    for low, high in zip(spec, spec[1:]):
        assert sv.compare(sv.Version(low), sv.Version(high)) == -1
        assert sv.compare(sv.Version(high), sv.Version(low)) == 1


def test_build_metadata_does_not_count_except_as_the_sort_tie_break(sv):
    a, b = sv.Version("1.0.0+20130313144700"), sv.Version("1.0.0+exp.sha.5114f85")
    assert sv.compare(a, b) == 0
    assert sv.compare_build(a, b) == -1  # a number before a word
    assert sv.Range("1.0.0").test(b)


@pytest.mark.parametrize("text", ["1.2", "01.2.3", "1.2.3-01", "1.2.3-", "1.2.3+", "1.2.3.4", "=1.2.3",
                                  "9007199254740992.0.0", "1" * 257 + ".0.0", ""])
def test_invalid_versions(sv, text):
    with pytest.raises(sv.SemVerError):
        sv.Version(text)


def test_valid_spellings(sv):
    assert sv.Version("v1.2.3").version == "1.2.3"
    assert sv.Version(" 1.2.3-0A.is.legal ").version == "1.2.3-0A.is.legal"
    assert sv.Version("1.2.3-beta+001.sha").build == ["001", "sha"]
    assert sv.Version("9007199254740991.0.0").major == 9007199254740991


def test_prerelease_rule(sv):
    caret = sv.Range("^1.2.0")
    assert not caret.test(sv.Version("1.3.0-beta"))
    assert not sv.Range("*").test(sv.Version("1.3.0-beta"))
    named = sv.Range(">=1.3.0-beta.1 <1.4.0")
    assert named.test(sv.Version("1.3.0-beta.2"))
    assert not named.test(sv.Version("1.3.1-beta.2"))  # a different major.minor.patch
    assert sv.Range("<2.0.0-0").test(sv.Version("1.9.9")) and not sv.Range("<2.0.0-0").test(sv.Version("2.0.0-0"))


@pytest.mark.parametrize("a, b, kind", [
    ("1.2.3", "2.0.0", "major"), ("1.2.3", "1.3.0", "minor"), ("1.2.3", "1.2.4", "patch"),
    ("1.2.3", "2.0.0-pre", "premajor"), ("1.0.0-1", "1.0.0", "major"), ("1.1.0-1", "1.1.0", "minor"),
    ("1.1.1-1", "1.1.1", "patch"), ("1.0.0-a", "1.0.0-b", "prerelease"), ("1.2.3", "1.2.3+b", None),
])
def test_diff(sv, a, b, kind):
    assert sv.diff(sv.Version(a), sv.Version(b)) == kind


def test_min_version(sv):
    assert sv.min_version(sv.Range("^1.2.3")).version == "1.2.3"
    assert sv.min_version(sv.Range(">1.2.3")).version == "1.2.4"
    assert sv.min_version(sv.Range(">1.2.3-beta")).version == "1.2.3-beta.0"
    assert sv.min_version(sv.Range(">=1.2.0 <2 || >0.5.0")).version == "0.5.1"
    assert sv.min_version(sv.Range(">2.0.0 <1.0.0")) is None
    assert sv.min_version(sv.Range("*")).version == "0.0.0"


@pytest.mark.parametrize("text, expected", [
    (">1.2", ">=1.3.0"), (">1", ">=2.0.0"), ("<=1.2", "<1.3.0-0"), ("<=1", "<2.0.0-0"),
    ("<1.2", "<1.2.0-0"), (">=1.2", ">=1.2.0"), ("=1.x", ">=1.0.0 <2.0.0-0"), (">*", "<0.0.0-0"),
])
def test_comparators_on_partial_versions(sv, text, expected):
    assert sv.Range(text).range == expected


def test_npm_allows_one_space_where_a_build_was_cut_out(sv):
    # npm's regexes take at most one whitespace character in these places (makeSafeRegex), so
    # removing "+foo" leaves two spaces and the operator stands alone: npm refuses both.
    for text in ("> +foo 1.2.3", "1.2.3 +build = 1.2.3"):
        with pytest.raises(sv.SemVerError, match="is not a valid range part"):
            sv.Range(text)


def test_the_256_character_limit(sv):
    assert len(sv.Version("1.2.3-" + "a" * 250).raw) == 256
    with pytest.raises(sv.SemVerError, match="at most 256 characters"):
        sv.Version("1.2.3-" + "a" * 251)


def test_a_null_set_and_any(sv):
    assert sv.Range("<0.0.0-0 1.2.3").range == "<0.0.0-0"
    assert sv.Range("<0.0.0-0 || 1.2.3").range == "1.2.3"
    assert sv.Range("1.2.3 || *").range == ""
    assert sv.Range("> 1.2.3   <  2").range == ">1.2.3 <2.0.0-0"


def test_one_version(sv):
    assert sv.expand("1.4.0-beta.2+exp.sha.5114f85").splitlines() == [
        "SemVer 1.4.0-beta.2+exp.sha.5114f85 (read with npm semver 7 rules)",
        "  major 1, minor 4, patch 0",
        "  pre-release beta.2: a pre-release of 1.4.0, so it sorts below 1.4.0",
        "  build exp.sha.5114f85: metadata only; ignored when comparing and matching",
        "  ^1.4.0-beta.2 means >=1.4.0-beta.2 <2.0.0-0 (at least 1.4.0-beta.2 and below 2.0.0)",
        "  ~1.4.0-beta.2 means >=1.4.0-beta.2 <1.5.0-0 (at least 1.4.0-beta.2 and below 1.5.0)",
        "Notes",
        "  - ranges leave pre-releases out unless a comparator in the same set names a 1.4.0 pre-release: "
        ">=1.4.0 does not match 1.4.0-beta.2, >=1.4.0-0 does",
    ]


def test_a_zero_major_version_with_a_v(sv):
    out = sv.expand("v0.3.1")
    assert "  ^0.3.1 means >=0.3.1 <0.4.0-0 (at least 0.3.1 and below 0.4.0)" in out
    assert "  - the leading v is not part of SemVer; npm reads it as 0.3.1" in out
    assert "  - major 0 is for initial development (SemVer item 4)" in out
    assert "Notes" not in sv.expand("2.0.0")


def test_a_list_of_versions(sv):
    assert sv.expand('"1.0.0-rc.1 1.0.0 1.0.0-beta.11 1.0.0-beta.2 1.0.0-alpha.beta 1.0.0-alpha.1"').splitlines() == [
        "6 versions, lowest to highest (SemVer precedence, ordered as npm's semver.sort)",
        "   1. 1.0.0-alpha.1",
        "   2. 1.0.0-alpha.beta   > 1: pre-release field 2: beta > 1 (a word sorts after a number)",
        "   3. 1.0.0-beta.2       > 2: pre-release field 1: beta > alpha (ASCII order)",
        "   4. 1.0.0-beta.11      > 3: pre-release field 2: 11 > 2 (numbers compare as numbers)",
        "   5. 1.0.0-rc.1         > 4: pre-release field 1: rc > beta (ASCII order)",
        "   6. 1.0.0              > 5: a release sorts after its pre-releases",
        "Highest: 1.0.0",
    ]


def test_two_versions_name_the_change(sv):
    out = sv.expand('"2.4.1, 1.2.0"')
    assert "   2. 2.4.1   > 1: major 2 > 1" in out
    assert "Change from 2.4.1 to 1.2.0: major (npm semver.diff)" in out
    out = sv.expand('"1.0.0-beta 1.0.0-alpha.1 1.0.0-alpha"')
    assert "   2. 1.0.0-alpha.1   > 1: more pre-release fields, the rest equal" in out
    assert "Highest: 1.0.0-beta" in out
    tie = sv.expand('"1.0.0+b 1.0.0+a 1.0.0-rc.1"')
    assert "   3. 1.0.0+b      = 2: same precedence: only build metadata differs" in tie
    assert "Highest release (no pre-release)" not in tie
    assert "Highest release (no pre-release): 1.0.0" in sv.expand('"1.0.0 2.0.0-rc.1"')
    assert "a leading v is not part of SemVer" in sv.expand('"v1.0.0 1.0.1"')


def test_a_range(sv):
    assert sv.expand('"^0.2.3"').splitlines() == [
        "Range ^0.2.3 (npm semver 7 rules)",
        "  means: >=0.2.3 <0.3.0-0",
        "  in words: at least 0.2.3 and below 0.3.0",
        "  lowest version it allows: 0.2.3",
        "Notes",
        "  - with major 0, ^ stays within the minor (^0.2.3 allows 0.2.x only) and with 0.0 within the patch "
        "(^0.0.3 allows 0.0.3 only); ^1.2.3 would allow anything below 2.0.0",
        "  - <0.3.0-0 means below 0.3.0; the -0 also keeps 0.3.0's own pre-releases out",
        "  - pre-releases (1.2.3-beta) match only when a comparator in the same set names a pre-release of the "
        "same major.minor.patch; *, x and ^1.2.0 never match 1.3.0-beta",
    ]


def test_range_notes_and_sets(sv):
    out = sv.expand('">=1.2.0 <2 || 3.x"')
    assert "  means: >=1.2.0 <2.0.0-0||>=3.0.0 <4.0.0-0" in out
    assert "  in words: any one of 2 sets" in out and "    set 2: at least 3.0.0 and below 4.0.0" in out
    assert "  - ~ allows patch updates" in sv.expand("~1.2")
    assert "with major 0" not in sv.expand("^1.2")
    hyphen = sv.expand('"1.2.3 - 2.3"')
    assert "  means: >=1.2.3 <2.4.0-0" in hyphen
    assert "  - a partial upper end covers all of it: in 1.2.3 - 2.3, 2.3 means every 2.3.x" in hyphen
    assert "partial upper end" not in sv.expand('"1.2.3 - 2.3.4"')
    assert "  lowest version it allows: none (no version matches)" in sv.expand('">2.0.0 <1.0.0"')
    assert "  in words: nothing (no version is below 0.0.0-0)" in sv.expand('"<0.0.0-0"')
    star = sv.expand("*")
    assert "  means: *" in star and "  in words: any release" in star
    words = sv.expand('">1.0.0 <=2.0.0 =3.0.0"')
    assert "  in words: above 1.0.0 and at most 2.0.0 and exactly 3.0.0" in words


def test_versions_against_a_range(sv):
    assert sv.expand('"1.1.9 1.4.2 1.9.9-beta.1 2.0.0 ^1.2.0"').splitlines() == [
        "Range ^1.2.0 means >=1.2.0 <2.0.0-0",
        "  (at least 1.2.0 and below 2.0.0)",
        "  1.1.9         no   below 1.2.0",
        "  1.4.2         yes",
        "  1.9.9-beta.1  no   pre-release: no comparator here names a 1.9.9 pre-release, so npm leaves it out",
        "  2.0.0         no   not below 2.0.0",
        "Highest match: 1.4.2 (npm maxSatisfying)",
        "Notes",
        "  - <2.0.0-0 means below 2.0.0; the -0 also keeps 2.0.0's own pre-releases out",
        "  - pre-releases match only when a comparator in the same set names a pre-release of the same "
        "major.minor.patch",
    ]


def test_match_reasons(sv):
    one = sv.expand('"1.3.0-beta.2 >=1.3.0-beta.1 <1.4.0"')
    assert "  1.3.0-beta.2  yes  pre-release allowed: >=1.3.0-beta.1 names 1.3.0" in one
    assert "Highest match" not in one
    sets = sv.expand('"1.5.0 ^1.0.0 <1.4.0 || >=2"')
    assert "  1.5.0  no   set 1: not below 1.4.0; set 2: below 2.0.0" in sets
    assert "(any one of 2 sets)" in sets
    assert "  1.2.3  no   not exactly 1.2.4" in sv.expand('"1.2.3 =1.2.4"')
    assert "  1.2.3  no   above 1.2.2" in sv.expand('"1.2.3 <=1.2.2"')
    assert "  1.2.3  no   not above 1.2.3" in sv.expand('"1.2.3 >1.2.3"')
    assert "Highest match: none (npm maxSatisfying)" in sv.expand('"1.0.0 1.1.0 ^2"')


def test_input_forms(sv):
    assert sv.parse("'1.2.3 - 2.0.0'")[0] == "range"  # a hyphen range, not a version and a range
    kind, versions, rng, text = sv.parse('"0.9.0 1.2.3 - 2.0.0"')
    assert kind == "match" and [v.version for v, _w in versions] == ["0.9.0"] and text == "1.2.3 - 2.0.0"
    assert sv.parse('"1.2.3 =1.2.3"')[0] == "match"
    with pytest.raises(ValueError, match="is not a valid range part"):  # one token, and npm refuses it
        sv.parse("`1.2.3,1.2.4`")
    assert sv.parse('"1.2.3, 1.2.4"')[0] == "list"
    assert sv.parse("1.2")[0] == "range"


@pytest.mark.parametrize("value, message", [
    ("", "nothing given"),
    ('""', "nothing given"),
    ("01.2.3", "is not a valid range part (SemVer numbers have no leading zeros)"),
    ('"1.2.3 foo"', "'foo' is not a version or a range npm accepts: 'foo' is not a valid range part"),
    ("1.2.3.4", "'1.2.3.4' is not a version or a range npm accepts"),
    ("9" * 20 + ".0.0", "larger than npm accepts"),
])
def test_bad_values_raise_with_a_clear_message(sv, value, message):
    with pytest.raises(ValueError, match=None) as info:
        sv.expand(value)
    assert message in str(info.value)


def test_limits(sv):
    many = " ".join(f"1.0.{i}" for i in range(sv.MAX_VERSIONS + 1))
    with pytest.raises(ValueError, match="21 versions given; up to 20"):
        sv.expand(f'"{many}"')
    assert sv.parse(" ".join(f"1.0.{i}" for i in range(sv.MAX_VERSIONS)))[0] == "list"
    with pytest.raises(ValueError, match="up to 1000 are read"):
        sv.expand("1" * 1001)


def test_preview(sv):
    assert sv.preview("") == [
        ("^1.2.3", "^1.2.3 = >=1.2.3 <2.0.0-0", "example"),
        ('"1.4.2 ^1.2.0"', "1.4.2 in ^1.2.0: yes", "example"),
        ('"1.0.0-alpha 1.0.0-beta 1.0.0"', "highest of 3: 1.0.0", "example"),
    ]
    assert sv.preview("^0.2") == [("^0.2", "^0.2 = >=0.2.0 <0.3.0-0", "semver")]
    assert sv.preview(">=1.2") == [('">=1.2"', ">=1.2 = >=1.2.0", "semver")]
    assert sv.preview("1.0.0-rc.1") == [("1.0.0-rc.1", "1.0.0-rc.1: pre-release of 1.0.0", "semver")]
    assert sv.preview("2.0.0") == [("2.0.0", "2.0.0: release", "semver")]
    assert sv.preview('"1.0.0 1.2.0 ^1"') == [('"1.0.0 1.2.0 ^1"', "highest in ^1: 1.2.0", "semver")]
    assert sv.preview("junk") == []


def test_preview_text_survives_hermes_reference_parsing(sv):
    # Hermes's plugin reference value is a quoted run without newlines or \S+ minus ,.;!? at the end.
    import re
    pattern = re.compile(r"""@semver:(?P<value>(?:`[^`\n]+`|"[^"\n]+"|'[^'\n]+')|\S+)""")
    for query in ("^1.2.3", ">=1.2", "1.0.0 ^1", "1.2.3 - 2"):
        inserted = sv.preview(query)[0][0]
        value = pattern.search(f"see @semver:{inserted} now").group("value").rstrip(",.;!?")
        assert sv.parse(value) == sv.parse(query) or sv.summary(value) == sv.summary(query)


# ------------------------------------------------------------------- against npm's real package

NODE = shutil.which("node")
PACKAGE = os.environ.get("SEMVER_PACKAGE")  # a checkout of github.com/npm/node-semver


@pytest.mark.skipif(not (NODE and PACKAGE), reason="needs node and SEMVER_PACKAGE (an npm semver checkout)")
def test_every_answer_matches_npm_semver(sv):
    fixtures = json.loads(subprocess.run([NODE, str(HERE / "semver_fixtures.js"), PACKAGE], check=True,
                                         capture_output=True, text=True, encoding="utf-8").stdout)
    cases = semver_cases.fixture_cases(fixtures) + semver_cases.random_cases(random.Random(2026), 4000)
    run = subprocess.run([NODE, str(HERE / "semver_oracle.js"), PACKAGE], input=json.dumps(cases), check=True,
                         capture_output=True, text=True, encoding="utf-8")
    reply = json.loads(run.stdout)
    assert reply["package"].startswith("7.")
    mismatches = []
    for case, ans in zip(cases, reply["answers"]):
        want = "ERROR" if "error" in ans else ans.get("value")
        mine = semver_cases.answer(sv, case)
        if mine != want:
            mismatches.append((case, want, mine))
    assert len(cases) > 30_000 and len(fixtures["pairs"]) > 200
    assert not mismatches, mismatches[:10]


# ------------------------------------------------------------------- Hermes wiring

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


def test_provider_expands_and_suggests(semver_plugin, hermes_api):
    provider = semver_plugin.make_provider()
    assert isinstance(provider, hermes_api.ContextReferenceProvider)
    assert provider.prefix == "semver" and provider.description
    assert "  means: >=1.2.3 <2.0.0-0" in asyncio.run(provider.expand("^1.2.3"))
    items = asyncio.run(provider.autocomplete("^1.2.3", limit=5))
    assert [(i.text, i.meta) for i in items] == [("^1.2.3", "semver")]
    assert len(asyncio.run(provider.autocomplete("", limit=2))) == 2
    assert asyncio.run(provider.autocomplete("^1.2.3", limit=0)) == []
    with pytest.raises(ValueError, match="nothing given"):
        asyncio.run(provider.expand(""))


def test_register_registers_one_context_reference(semver_plugin, hermes_api):
    calls = []

    class Ctx:
        def register_context_reference(self, provider):
            calls.append(provider)

    semver_plugin.register(Ctx())
    assert len(calls) == 1 and calls[0].prefix == "semver"
