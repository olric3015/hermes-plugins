"""cvss-ref: what an @cvss: reference expands to, and the suggestions it offers.

Scores are held against published ones and, where it is installed, against Red Hat's ``cvss`` package.
"""

import asyncio
import itertools
import random
import sys
import types
from fractions import Fraction

import pytest

V31 = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"
V40 = "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N"
V20 = "AV:N/AC:L/Au:N/C:P/I:P/A:P"


def _notes(out):
    return [line[4:] for line in out.splitlines() if line.startswith("  - ")]


def _results(cv, text):
    return {name: float(score) for name, score in cv.scores(cv._read_vector(text))[0]}


# --- output -------------------------------------------------------------------------------------------


def test_a_base_vector(cv):
    assert cv.expand(V31).splitlines() == [
        "CVSS 3.1 score 9.8, Critical (base score)",
        f"  vector  {V31}",
        "  AV:N    Attack Vector: network, remote, possibly across the internet",
        "  AC:L    Attack Complexity: low, works repeatably",
        "  PR:N    Privileges Required: none, no login needed",
        "  UI:N    User Interaction: none",
        "  S:U     Scope: unchanged, the damage stays within the same security authority",
        "  C:H     Confidentiality: high, all or critical data is disclosed",
        "  I:H     Integrity: high, all or critical data can be changed",
        "  A:H     Availability: high, service can be denied completely or seriously",
        "  parts   exploitability 3.9, impact 5.9 (of the base score)",
        "Notes",
        "  - a score without environmental metrics rates the flaw in general, not the risk to one system",
    ]


def test_temporal_and_environmental_scores_lead(cv):
    assert cv.expand(V31 + "/E:P/RL:O").startswith("CVSS 3.1 score 8.8, High (base 9.8, temporal 8.8)\n")
    out = cv.expand(V31 + "/MAV:L")
    assert out.startswith("CVSS 3.1 score 8.4, High (base 9.8, environmental 8.4)\n")
    assert "  MAV:L   Modified Attack Vector: local" in out
    assert "Notes" not in out


def test_v4_names_the_score_and_explains_the_threat_default(cv):
    out = cv.expand(V40)
    assert out.startswith("CVSS 4.0 score 9.3, Critical (CVSS-B: base metrics only)\n")
    assert "  group   MacroVector 000200, the set" in out
    assert ("no Exploit Maturity (E) is given, so CVSS 4.0 assumes attacks are happening; it would be "
            "8.9 High with E:P (proof of concept only), 8.1 High with E:U (no known exploit)") in _notes(out)
    out = cv.expand(V40 + "/E:P/CR:L/U:Red")
    assert "(CVSS-BTE: base, threat and environmental metrics; the base score alone is 9.3)" in out
    assert "  U:Red   Provider Urgency: red" in out
    assert _notes(out) == ["supplemental metrics (U) add information; they never change the score"]
    assert cv.expand(V40 + "/U:Red").startswith("CVSS 4.0 score 9.3, Critical (CVSS-B: ")


def test_v2(cv):
    out = cv.expand(f"({V20})")
    assert out.startswith(f"CVSS 2.0 score 7.5, High (base score)\n  vector  {V20}\n")
    assert "  Au:N    Authentication: none\n" in out
    assert "  parts   exploitability 10.0, impact 6.4 " in out
    assert any("there is no Critical" in n for n in _notes(out))
    assert _results(cv, "CVSS:2.0/" + V20) == _results(cv, "CVSS2#" + V20) == {"base": 7.5}


def test_a_written_score_is_checked(cv):
    for text in ("9.8/" + V31, "9.8 " + V31, "9.8, " + V31):
        assert "the score written with it, 9.8, is right" in _notes(cv.expand(text)), text
    assert ("the score written with it, 9.1, does not match: this vector gives base 9.8"
            in _notes(cv.expand("9.1 " + V31)))
    assert "the score written with it, 9.8, is its base score" in _notes(cv.expand("9.8 " + V31 + "/E:P/RL:O"))
    assert ("the score written with it, 5.0, does not match: this vector gives base 9.8, temporal 8.8"
            in _notes(cv.expand("5 " + V31 + "/E:P/RL:O")))
    assert "is right" in cv.expand("7.5/" + V20)


def test_changes_after_a_vector(cv):
    out = cv.expand(V31 + " AV:L PR:H/UI:R MAV:P")
    assert ("With AV:L: 8.4 High (was 9.8 Critical, -1.4)\n"
            "  vector  CVSS:3.1/AV:L/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H") in out
    assert "With PR:H/UI:R: 6.8 Medium (was 9.8 Critical, -3.0)" in out
    assert f"With MAV:P: 6.8 Medium (was 9.8 Critical, -3.0)\n  vector  {V31}/MAV:P" in out
    assert "With S:U: 9.8 Critical (was 9.8 Critical, no change)" in cv.expand(V31 + " S:U")
    assert "With Au:S: 6.5 Medium (was 7.5 High, -1.0)" in cv.expand(V20 + " Au:S")


def test_several_vectors_are_compared(cv):
    out = cv.expand(f"{V31}, CVSS:3.0/AV:L/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H/E:P {V20} {V31}")
    assert out.startswith("1. CVSS 3.1 score 9.8") and "\n\n2. CVSS 3.0 score 7.9" in out
    assert "  1 -> 2: 9.8 Critical -> 7.9 High (-1.9); AV N -> L, E not set -> P\n" in out
    assert "  1 -> 3: CVSS 3.1 and 2.0 score differently" in out
    assert "  1 -> 4: 9.8 Critical -> 9.8 Critical (no change); the same metrics\n" in out
    assert "\n1. CVSS" not in out and "\n4. CVSS" in out
    assert len(_notes(out)) == len(set(_notes(out)))
    assert "2: the score written with it, 1.0, does not match" in cv.expand(f"{V31} 1.0 {V31}")


def test_bare_scores(cv):
    assert cv.expand("7.5") == ("CVSS score 7.5: High in CVSS 3.x and 4.0 (7.0-8.9); "
                                "High on NVD's scale for CVSS 2.0 (7.0-10.0)")
    assert cv.expand("9") == ("CVSS score 9.0: Critical in CVSS 3.x and 4.0 (9.0-10.0); "
                              "High on NVD's scale for CVSS 2.0 (7.0-10.0)")
    assert cv.expand("0").startswith("CVSS score 0.0: None in") and "Low on NVD's" in cv.expand("0")
    assert cv.expand("6.9, 4 " + V31 + " 3.9").count("CVSS score") == 2


@pytest.mark.parametrize("score, new, old", [
    ("0", "None", "Low"), ("0.1", "Low", "Low"), ("3.9", "Low", "Low"), ("4.0", "Medium", "Medium"),
    ("6.9", "Medium", "Medium"), ("7.0", "High", "High"), ("8.9", "High", "High"), ("9.0", "Critical", "High")])
def test_ratings(cv, score, new, old):
    assert (cv.rating("3.1", Fraction(score)), cv.rating("4.0", Fraction(score))) == (new, new)
    assert cv.rating("2.0", Fraction(score)) == old


def test_notes(cv):
    assert "the vector has no CVSS: prefix; its metrics were read as CVSS 3.1" in cv.expand(V31[9:])
    assert "were read as CVSS 4.0" in cv.expand(V40[9:])
    assert "prefix" not in cv.expand(V20) + cv.expand(V31)
    swapped = V40.replace("AV:N/AC:L", "AC:L/AV:N")
    assert any("out of order" in n for n in _notes(cv.expand(swapped)))
    assert "out of order" not in cv.expand(V40)
    assert "not defined, so without effect: E:X, RL:X" in _notes(cv.expand(V31 + "/E:X/RL:X"))
    zero = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N"
    assert cv.expand(zero).startswith("CVSS 3.1 score 0.0, None") and "so the score is 0" in cv.expand(zero)
    old = "CVSS:3.0/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H/MPR:L"
    assert "the same metrics score 10.0 under CVSS 3.1, which changed the formula" in _notes(cv.expand(old))
    assert "under CVSS 3.1" not in cv.expand(V31.replace("3.1", "3.0"))


def test_case_and_trailing_slash(cv):
    assert cv.expand(V31.lower() + "/") == cv.expand(V31)
    assert "  U:Amber Provider Urgency: amber" in cv.expand(V40 + "/U:amber")


@pytest.mark.parametrize("text, message", [
    ("", "write a CVSS vector or score"),
    ("banana", "cannot read 'banana'"),
    ("AV:L", "only part of a vector"),
    ("7.5 AV:L", "only part of a vector"),
    ("11", "11 is not a CVSS score: scores run from 0.0 to 10.0"),
    ("7.55", "7.55 is not a CVSS score: scores have one decimal"),
    ("CVSS:5.0/AV:N", "there is no CVSS 5.0 vector format"),
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H", "is incomplete, it has no A (Availability)"),
    ("CVSS:2.0/AV:N/AC:L/C:P/I:P/A:P", "it has no Au (Authentication)"),
    (V31.replace("UI:N", "UI:P"), "UI:P is not a CVSS 3.1 value; User Interaction takes N, R"),
    (V31 + "/VC:H", "CVSS 3.1 has no metric 'VC'"),
    (V31 + "/AV:L", "AV is written twice"),
    (V31 + "/foo", "cannot read 'foo': a vector is made of parts like AV:N"),
    (V31 + " VC:H", "CVSS 3.1 has no metric 'VC'"),
    (V40 + "/SI:S", "SI is written twice"),
    (V40.replace("SI:N", "SI:S"), "SI:S is not a CVSS 4.0 value"),
    (V20 + "/U:Red", "CVSS 2.0 has no metric 'U'"),
    (" ".join(["1.0"] * 6), "6 vectors or scores in one reference; at most 5"),
    ("A" * 2001, "2,001 characters long; at most 2,000"),
])
def test_errors(cv, text, message):
    with pytest.raises(ValueError) as error:
        cv.expand(text)
    assert message in str(error.value)
    assert len(str(error.value)) < 400


def test_long_unknown_text_is_shortened(cv):
    with pytest.raises(ValueError) as error:
        cv.expand("x" * 1500)
    assert "x" * 57 + "..." in str(error.value) and "x" * 58 not in str(error.value)


# --- scores -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text, score", [
    # NVD: Heartbleed (CVE-2014-0160), Log4Shell (CVE-2021-44228), POODLE (CVE-2014-3566).
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N", 7.5),
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H", 10.0),
    ("CVSS:3.1/AV:N/AC:H/PR:N/UI:R/S:U/C:L/I:N/A:N", 3.1),
    ("CVSS:3.0/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N", 6.1),
    ("AV:N/AC:L/Au:N/C:P/I:N/A:N", 5.0),
    ("AV:N/AC:L/Au:N/C:C/I:C/A:C", 10.0),
    ("AV:L/AC:H/Au:N/C:C/I:C/A:C", 6.2),
    ("AV:N/AC:L/Au:N/C:N/I:N/A:N", 0.0),
    # The worked examples of the CVSS 2.0 guide (CVE-2002-0392, environmental score 9.2).
    ("AV:N/AC:L/Au:N/C:N/I:N/A:C/E:F/RL:OF/RC:C/CDP:H/TD:H/CR:M/IR:M/AR:H", 9.2),
    ("CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:H/SI:H/SA:H", 10.0),
])
def test_published_scores(cv, text, score):
    assert float(cv.final(cv._read_vector(text))) == score


def test_rounding_up(cv):
    """The 3.1 specification rounds 4.02 to 4.1 and 4.00 to 4.0, and ignores what is past five decimals."""
    for version in ("3.0", "3.1"):
        assert cv._roundup(version, Fraction("4.02")) == Fraction("4.1")
        assert cv._roundup(version, Fraction("4.00")) == Fraction("4.0")
    assert cv._roundup("3.1", Fraction("4.000002")) == Fraction("4.0")
    assert cv._roundup("3.0", Fraction("4.000002")) == Fraction("4.1")


def test_the_v2_equation_can_dip_below_zero(cv):
    tail = "AV:L/AC:H/Au:M/C:N/I:N/A:P/E:F/AR:L"
    assert _results(cv, tail + "/CDP:H")["environmental"] == 4.9
    assert _results(cv, tail)["environmental"] == 0.0


def test_requirements_and_modified_metrics_count_only_when_defined(cv):
    assert _results(cv, V31 + "/CR:X/MAV:X/E:X") == {"base": 9.8}
    assert _results(cv, V31 + "/MC:N/MI:N/MA:N") == {"base": 9.8, "environmental": 0.0}
    out = cv.expand(V31 + "/MC:N/MI:N/MA:N")
    assert "so the score is 0" not in out


def _metric(version, key, value, cv):
    return ("Au" if key == "AU" and version == "2.0" else key) + ":" + cv._WRITTEN.get(value, value)


def _vector(cv, version, chosen):
    body = "/".join(_metric(version, k, v, cv) for k, v in chosen)
    return body if version == "2.0" else f"CVSS:{version}/{body}"


def _all_base(cv, version):
    keys = cv._BASE[version]
    for values in itertools.product(*(cv._METRICS[version][k][1] for k in keys)):
        yield _vector(cv, version, zip(keys, values))


def _random(cv, version, count, seed=11):
    rng = random.Random(seed)
    metrics, base = cv._METRICS[version], cv._BASE[version]
    for _ in range(count):
        yield _vector(cv, version, [(k, rng.choice(list(metrics[k][1]))) for k in metrics
                                    if k in base or rng.random() < 0.4])


@pytest.mark.parametrize("version", ["2.0", "3.0", "3.1"])
def test_against_the_cvss_package(cv, version):
    package = pytest.importorskip("cvss")
    reference = package.CVSS2 if version == "2.0" else package.CVSS3
    checked = 0
    for text in itertools.chain(_all_base(cv, version), _random(cv, version, 3000)):
        ours, theirs = _results(cv, text), reference(text).scores()
        for name, value in zip(("base", "temporal", "environmental"), theirs):
            if name in ours:
                checked += 1
                assert ours[name] == float(value), (text, name)
    assert checked > 6000


def test_v4_against_the_cvss_package(cv):
    package = pytest.importorskip("cvss")
    sample = random.Random(3).sample(list(_all_base(cv, "4.0")), 5000)
    for text in itertools.chain(sample, _random(cv, "4.0", 5000)):
        assert float(cv.final(cv._read_vector(text))) == package.CVSS4(text).base_score, text


# --- suggestions and registration ---------------------------------------------------------------------


def test_preview(cv):
    assert [row[0] for row in cv.preview("")] == [text for text, _ in cv.EXAMPLES]
    assert cv.preview(V31) == [(V31, "CVSS 3.1: 9.8 Critical", "score and severity")]
    assert cv.preview('"' + V31 + ' AV:L') == [
        (f'"{V31} AV:L"', "CVSS 3.1: 9.8 Critical -> 8.4 High", "score and severity")]
    assert cv.preview(f"({V20})")[0][0] == f'"({V20})"'
    assert cv.preview("7.5") == [("7.5", "7.5 = High", "severity rating")]
    for text in ("banana", "CVSS:3.1/AV:N", f"{V31} {V31}"):
        assert cv.preview(text) == []


def test_every_example_reads(cv):
    for text, _ in cv.EXAMPLES:
        assert cv.expand(text)


def test_registers_one_provider(cvss_plugin, monkeypatch):
    module = types.ModuleType("agent.context_references")
    module.ContextReferenceProvider = type("ContextReferenceProvider", (), {})
    module.ContextCompletionItem = lambda **kw: types.SimpleNamespace(**kw)
    monkeypatch.setitem(sys.modules, "agent", types.ModuleType("agent"))
    monkeypatch.setitem(sys.modules, "agent.context_references", module)
    seen = []
    cvss_plugin.register(types.SimpleNamespace(register_context_reference=seen.append))
    [provider] = seen
    assert provider.prefix == "cvss" and provider.description
    assert asyncio.run(provider.expand("7.5")).startswith("CVSS score 7.5")
    items = asyncio.run(provider.autocomplete("", limit=2))
    assert len(items) == 2 and items[0].text == V31
