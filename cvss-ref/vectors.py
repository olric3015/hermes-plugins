"""Read CVSS vectors (2.0, 3.0, 3.1 and 4.0) and work their scores out.

Scores are computed on exact fractions with the rounding each specification asks for, so no result
depends on floating-point noise. Standard library only (``re``, ``fractions``); no Hermes import.
"""

from __future__ import annotations

import re
from fractions import Fraction

from .v4scores import SCORES

MAX_CHARS = 2000
MAX_VECTORS = 5
EXAMPLES = (
    ("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H", "a vector: its score and what each part means"),
    ("CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N", "CVSS 4.0"),
    ("7.5", "a bare score: its severity rating"),
)

# --- the metrics: name, then what each value means ----------------------------------------------------------

_REQUIREMENT = {"X": "not defined", "L": "low", "M": "medium", "H": "high"}
_REQUIREMENTS = {
    "CR": ("Confidentiality Requirement", _REQUIREMENT),
    "IR": ("Integrity Requirement", _REQUIREMENT),
    "AR": ("Availability Requirement", _REQUIREMENT),
}

_V2 = {
    "AV": ("Access Vector", {"N": "network, exploitable remotely", "A": "adjacent network (same LAN, Wi-Fi or Bluetooth range)",
                             "L": "local access or a local account"}),
    "AC": ("Access Complexity", {"L": "low, no special conditions", "M": "medium, somewhat special conditions",
                                 "H": "high, special conditions that are rare in practice"}),
    "AU": ("Authentication", {"N": "none", "S": "the attacker logs in once", "M": "the attacker logs in two or more times"}),
    "C": ("Confidentiality Impact", {"N": "none", "P": "partial, some data is disclosed", "C": "complete, all data is disclosed"}),
    "I": ("Integrity Impact", {"N": "none", "P": "partial, some data can be changed", "C": "complete, anything can be changed"}),
    "A": ("Availability Impact", {"N": "none", "P": "partial, reduced or interrupted service", "C": "complete shutdown"}),
    "E": ("Exploitability", {"ND": "not defined", "U": "unproven", "POC": "proof of concept", "F": "functional exploit",
                             "H": "high, works everywhere or spreads by itself"}),
    "RL": ("Remediation Level", {"ND": "not defined", "OF": "official fix", "TF": "temporary fix", "W": "workaround",
                                 "U": "unavailable"}),
    "RC": ("Report Confidence", {"ND": "not defined", "UC": "unconfirmed", "UR": "uncorroborated", "C": "confirmed"}),
    "CDP": ("Collateral Damage Potential", {"ND": "not defined", "N": "none", "L": "low", "LM": "low to medium",
                                            "MH": "medium to high", "H": "high"}),
    "TD": ("Target Distribution", {"ND": "not defined", "N": "none", "L": "low (1-25% of systems)",
                                   "M": "medium (26-75% of systems)", "H": "high (76-100% of systems)"}),
    **{key: (name, {"ND": "not defined", "L": "low", "M": "medium", "H": "high"})
       for key, (name, _) in _REQUIREMENTS.items()},
}

_V3 = {
    "AV": ("Attack Vector", {"N": "network, remote, possibly across the internet",
                             "A": "adjacent, only from the same network or radio range",
                             "L": "local, through local access or a file the victim opens", "P": "physical access to the device"}),
    "AC": ("Attack Complexity", {"L": "low, works repeatably", "H": "high, depends on conditions beyond the attacker's control"}),
    "PR": ("Privileges Required", {"N": "none, no login needed", "L": "low, an ordinary user account", "H": "high, an administrator account"}),
    "UI": ("User Interaction", {"N": "none", "R": "required, a user has to do something"}),
    "S": ("Scope", {"U": "unchanged, the damage stays within the same security authority",
                    "C": "changed, the damage reaches beyond the vulnerable component's authority"}),
    "C": ("Confidentiality", {"H": "high, all or critical data is disclosed", "L": "low, some data is disclosed", "N": "none"}),
    "I": ("Integrity", {"H": "high, all or critical data can be changed", "L": "low, limited changes", "N": "none"}),
    "A": ("Availability", {"H": "high, service can be denied completely or seriously", "L": "low, reduced performance or interruptions",
                           "N": "none"}),
    "E": ("Exploit Code Maturity", {"X": "not defined", "U": "unproven", "P": "proof of concept", "F": "functional exploit",
                                    "H": "high, works reliably or needs no exploit code"}),
    "RL": ("Remediation Level", {"X": "not defined", "O": "official fix", "T": "temporary fix", "W": "workaround", "U": "unavailable"}),
    "RC": ("Report Confidence", {"X": "not defined", "U": "unknown", "R": "reasonable", "C": "confirmed"}),
    **_REQUIREMENTS,
}

_SYSTEM = {"H": "high, total loss", "L": "low, limited loss", "N": "none"}
_V4 = {
    "AV": _V3["AV"],
    "AC": ("Attack Complexity", {"L": "low, no protection to get around", "H": "high, a built-in protection (such as ASLR) has to be evaded"}),
    "AT": ("Attack Requirements", {"N": "none", "P": "present, needs a certain configuration, a won race or an on-path position"}),
    "PR": _V3["PR"],
    "UI": ("User Interaction", {"N": "none", "P": "passive, a user only has to use the system normally",
                                "A": "active, a user has to take a specific step or dismiss a warning"}),
    "VC": ("Vulnerable System Confidentiality", _SYSTEM),
    "VI": ("Vulnerable System Integrity", _SYSTEM),
    "VA": ("Vulnerable System Availability", _SYSTEM),
    "SC": ("Subsequent System Confidentiality", _SYSTEM),
    "SI": ("Subsequent System Integrity", _SYSTEM),
    "SA": ("Subsequent System Availability", _SYSTEM),
    "E": ("Exploit Maturity", {"X": "not defined", "A": "attacked, exploitation or ready-made exploit tools reported",
                               "P": "proof of concept, no attacks known", "U": "unreported"}),
    **_REQUIREMENTS,
}

_V3_BASE = ("AV", "AC", "PR", "UI", "S", "C", "I", "A")
_V4_BASE = ("AV", "AC", "AT", "PR", "UI", "VC", "VI", "VA", "SC", "SI", "SA")
_SAFETY = {"S": "safety, people could be hurt"}


def _modified(base, metrics, extra=()):
    """The M* metrics: each overrides the base metric of the same name for one environment."""
    return {"M" + key: ("Modified " + metrics[key][0],
                        {"X": "not defined", **metrics[key][1], **(_SAFETY if "M" + key in extra else {})}) for key in base}


_V3.update(_modified(_V3_BASE, _V3))
_V4.update(_modified(_V4_BASE, _V4, ("MSI", "MSA")))
_V4_SCORED = tuple(_V4)
_V4.update({
    "S": ("Safety", {"X": "not defined", "N": "negligible", "P": "present, people could be hurt"}),
    "AU": ("Automatable", {"X": "not defined", "N": "no", "Y": "yes, attackers can automate every step"}),
    "R": ("Recovery", {"X": "not defined", "A": "automatic", "U": "by a user", "I": "irrecoverable"}),
    "V": ("Value Density", {"X": "not defined", "D": "diffuse", "C": "concentrated"}),
    "RE": ("Vulnerability Response Effort", {"X": "not defined", "L": "low", "M": "moderate", "H": "high"}),
    "U": ("Provider Urgency", {"X": "not defined", "CLEAR": "clear", "GREEN": "green", "AMBER": "amber", "RED": "red"}),
})

_METRICS = {"2.0": _V2, "3.0": _V3, "3.1": _V3, "4.0": _V4}
_BASE = {"2.0": ("AV", "AC", "AU", "C", "I", "A"), "3.0": _V3_BASE, "3.1": _V3_BASE, "4.0": _V4_BASE}
_THREAT = {"2.0": ("E", "RL", "RC"), "3.0": ("E", "RL", "RC"), "3.1": ("E", "RL", "RC"), "4.0": ("E",)}
_SUPPLEMENTAL = ("S", "AU", "R", "V", "RE", "U")
_UNSET = ("X", "ND")
_WRITTEN = {"AU": "Au", "CLEAR": "Clear", "GREEN": "Green", "AMBER": "Amber", "RED": "Red"}


class Vector:
    """One vector: its version, its metrics in the order written, and notes about how it was read."""

    def __init__(self, version, metrics, notes=(), claim=None):
        self.version, self.metrics, self.notes, self.claim = version, metrics, list(notes), claim

    def value(self, key):
        """The value of a metric, or None when it is absent or "not defined"."""
        value = self.metrics.get(key)
        return None if value in _UNSET else value

    def effective(self, key):
        """The value a 3.x or 4.0 environmental score uses: the modified metric, else the base metric."""
        return self.value("M" + key) or self.metrics[key]

    def only(self, keys):
        return Vector(self.version, {k: v for k, v in self.metrics.items() if k in keys})

    def groups(self):
        """(has threat or temporal metrics, has environmental metrics)."""
        threat = _THREAT[self.version]
        rest = set(self.metrics) - set(_BASE[self.version]) - set(threat)
        if self.version == "4.0":
            rest -= set(_SUPPLEMENTAL)
        return any(self.value(k) for k in threat), any(self.value(k) for k in rest)

    def text(self):
        body = "/".join(self.pair(k) for k in self.metrics)
        return body if self.version == "2.0" else f"CVSS:{self.version}/{body}"

    def pair(self, key):
        name = "Au" if key == "AU" and self.version == "2.0" else key
        value = self.metrics[key]
        return f"{name}:{_WRITTEN.get(value, value)}"


# --- scores -------------------------------------------------------------------------------------------------


def _f(text):
    return Fraction(text)


def _table(**weights):
    return {key: Fraction(value) for key, value in weights.items()}


def _half_up(value, places=1):
    scale = 10 ** places
    return Fraction((value * scale + Fraction(1, 2)) // 1, scale)


def _ceil_tenth(value):
    return Fraction(-((-value * 10) // 1), 10)


def _roundup(version, value):
    """CVSS 3.0 rounds up to one decimal; 3.1 first drops everything past the fifth decimal."""
    return _ceil_tenth(value if version == "3.0" else _half_up(value, 5))


_W2 = {
    "AV": _table(L="0.395", A="0.646", N="1"),
    "AC": _table(H="0.35", M="0.61", L="0.71"),
    "AU": _table(M="0.45", S="0.56", N="0.704"),
    "CIA": _table(N="0", P="0.275", C="0.66"),
    "E": _table(U="0.85", POC="0.9", F="0.95", H="1"),
    "RL": _table(OF="0.87", TF="0.9", W="0.95", U="1"),
    "RC": _table(UC="0.9", UR="0.95", C="1"),
    "CDP": _table(N="0", L="0.1", LM="0.3", MH="0.4", H="0.5"),
    "TD": _table(N="0", L="0.25", M="0.75", H="1"),
    "REQ": _table(L="0.5", M="1", H="1.51"),
}
_W3 = {
    "AV": _table(N="0.85", A="0.62", L="0.55", P="0.2"),
    "AC": _table(L="0.77", H="0.44"),
    "PR": _table(N="0.85", L="0.62", H="0.27"),
    "PR changed": _table(N="0.85", L="0.68", H="0.5"),
    "UI": _table(N="0.85", R="0.62"),
    "CIA": _table(H="0.56", L="0.22", N="0"),
    "E": _table(H="1", F="0.97", P="0.94", U="0.91"),
    "RL": _table(U="1", W="0.97", T="0.96", O="0.95"),
    "RC": _table(C="1", R="0.96", U="0.92"),
    "REQ": _table(H="1.5", M="1", L="0.5"),
}


def _threat_factor(vector, weights):
    factor = Fraction(1)
    for key in ("E", "RL", "RC"):
        if vector.value(key):
            factor *= weights[key][vector.value(key)]
    return factor


def _requirement(vector, key, weights):
    return weights["REQ"][vector.value(key)] if vector.value(key) else Fraction(1)


def _score_v2(vector):
    exploitability = 20 * _W2["AV"][vector.metrics["AV"]] * _W2["AC"][vector.metrics["AC"]] * _W2["AU"][vector.metrics["AU"]]

    def impact(requirements):
        left = Fraction(1)
        for key in "CIA":
            weight = _W2["CIA"][vector.metrics[key]]
            left *= 1 - weight * (_requirement(vector, key + "R", _W2) if requirements else 1)
        return _f("10.41") * (1 - left)

    def base(value):
        return Fraction(0) if value == 0 else _half_up(
            (_f("0.6") * value + _f("0.4") * exploitability - _f("1.5")) * _f("1.176"))

    factor = _threat_factor(vector, _W2)
    scores = [("base", base(impact(False)))]
    threat, environment = vector.groups()
    if threat:
        scores.append(("temporal", _half_up(scores[0][1] * factor)))
    if environment:
        adjusted = _half_up(base(min(Fraction(10), impact(True))) * factor)
        damage = _W2["CDP"][vector.value("CDP") or "N"]
        spread = _W2["TD"][vector.value("TD") or "H"]
        # A tiny adjusted impact can take the 2.0 equation just below zero; a score cannot go there.
        scores.append(("environmental", max(Fraction(0), _half_up((adjusted + (10 - adjusted) * damage) * spread))))
    return scores, (_half_up(exploitability), _half_up(impact(False)))


def _score_v3(vector):
    version = vector.version

    def parts(get, modified):
        changed = get("S") == "C"
        left = Fraction(1)
        for key in "CIA":
            left *= 1 - _W3["CIA"][get(key)] * (_requirement(vector, key + "R", _W3) if modified else 1)
        loss = min(1 - left, _f("0.915")) if modified else 1 - left
        if not changed:
            impact = _f("6.42") * loss
        elif modified and version == "3.1":
            impact = _f("7.52") * (loss - _f("0.029")) - _f("3.25") * (loss * _f("0.9731") - _f("0.02")) ** 13
        else:
            impact = _f("7.52") * (loss - _f("0.029")) - _f("3.25") * (loss - _f("0.02")) ** 15
        exploitability = (_f("8.22") * _W3["AV"][get("AV")] * _W3["AC"][get("AC")]
                          * _W3["PR changed" if changed else "PR"][get("PR")] * _W3["UI"][get("UI")])
        total = Fraction(0) if impact <= 0 else _roundup(
            version, min((_f("1.08") if changed else 1) * (impact + exploitability), Fraction(10)))
        return total, exploitability, max(impact, Fraction(0))

    base, exploitability, impact = parts(vector.metrics.__getitem__, False)
    factor = _threat_factor(vector, _W3)
    scores = [("base", base)]
    threat, environment = vector.groups()
    if threat:
        scores.append(("temporal", _roundup(version, base * factor)))
    if environment:
        scores.append(("environmental", _roundup(version, parts(vector.effective, True)[0] * factor)))
    return scores, (_half_up(exploitability), _half_up(impact))


# Steps from the most severe value of each metric, counted the way the 4.0 reference calculator does.
_STEPS = {
    "AV": "NALP", "PR": "NLH", "UI": "NPA", "AC": "LH", "AT": "NP", "VC": "HLN", "VI": "HLN", "VA": "HLN",
    "SC": "SHLN", "SI": "SHLN", "SA": "SHLN", "CR": "HML", "IR": "HML", "AR": "HML",
}
# The most severe vectors of each level, and how many steps deep the level is.
_EQ1 = ("AV PR UI", {"0": (("NNN",), 1), "1": (("ANN", "NLN", "NNP"), 4), "2": (("PNN", "ALP"), 5)})
_EQ2 = ("AC AT", {"0": (("LN",), 1), "1": (("HN", "LP"), 2)})
_EQ36 = ("VC VI VA CR IR AR", {
    "00": (("HHHHHH",), 7), "01": (("HHLMMH", "HHHMMM"), 6),
    "10": (("LHHHHH", "HLHHHH"), 8), "11": (("LHLHMH", "LHHHMM", "HLHMHM", "HLLMHH", "LLHHHM"), 8),
    "21": (("LLLHHH",), 10)})
_EQ4 = ("SC SI SA", {"0": (("HSS",), 6), "1": (("HHH",), 5), "2": (("LLL",), 4)})
_LOWER36 = {"00": ("01", "10"), "01": ("11",), "10": ("11",), "11": ("21",), "21": ()}


def _macro(get):
    """The levels of EQ1, EQ2, EQ3+EQ6, EQ4 and EQ5."""
    near = [get(k) == "N" for k in ("AV", "PR", "UI")]
    eq1 = "0" if all(near) else "1" if any(near) and get("AV") != "P" else "2"
    eq2 = "0" if get("AC") == "L" and get("AT") == "N" else "1"
    high = [get(k) == "H" for k in ("VC", "VI", "VA")]
    eq3 = "0" if high[0] and high[1] else "1" if any(high) else "2"
    eq6 = "0" if any(h and get(r) == "H" for h, r in zip(high, ("CR", "IR", "AR"))) else "1"
    subsequent = [get(k) for k in ("SC", "SI", "SA")]
    eq4 = "0" if "S" in subsequent else "1" if "H" in subsequent else "2"
    return eq1, eq2, eq3 + eq6, eq4, {"A": "0", "P": "1", "U": "2"}[get("E")]


def _macro_score(macro):
    """Tenths of a point, or None for a MacroVector that does not exist."""
    eq1, eq2, eq36, eq4, eq5 = macro
    row = SCORES.get(eq1 + eq2 + eq36)
    if row is None or eq4 > "2" or eq5 > "2":
        return None
    return row[int(eq4) * 3 + int(eq5)]


def _distance(get, group, level):
    """Steps below the first most severe vector of the level that is at least as severe everywhere."""
    keys, levels = group
    for top in levels[level][0]:
        steps = [_STEPS[k].index(get(k)) - _STEPS[k].index(t) for k, t in zip(keys.split(), top)]
        if min(steps) >= 0:
            return sum(steps)
    raise AssertionError("no most severe vector above this one")


def _score_v4(vector):
    def get(key):
        value = vector.effective(key) if key in _V4_BASE else vector.value(key)
        return value or {"E": "A"}.get(key, "H")

    if all(get(k) == "N" for k in ("VC", "VI", "VA", "SC", "SI", "SA")):
        return Fraction(0), None
    macro = _macro(get)
    value = _macro_score(macro)
    eq1, eq2, eq36, eq4, eq5 = macro
    drops = []
    for group, level, lower in (
            (_EQ1, eq1, [(str(int(eq1) + 1), eq2, eq36, eq4, eq5)]),
            (_EQ2, eq2, [(eq1, str(int(eq2) + 1), eq36, eq4, eq5)]),
            (_EQ36, eq36, [(eq1, eq2, other, eq4, eq5) for other in _LOWER36[eq36]]),
            (_EQ4, eq4, [(eq1, eq2, eq36, str(int(eq4) + 1), eq5)])):
        below = [s for s in map(_macro_score, lower) if s is not None]
        if below:
            drops.append(Fraction((value - max(below)) * _distance(get, group, level), group[1][level][1]))
    if _macro_score((eq1, eq2, eq36, eq4, str(int(eq5) + 1))) is not None:
        drops.append(Fraction(0))
    if drops:
        value -= sum(drops) / len(drops)
    result = _half_up(Fraction(value) / 10)
    return result, eq1 + eq2 + eq36[0] + eq4 + eq5 + eq36[1]


def scores(vector):
    """([(group name, score)], detail): the last score is the one that counts."""
    if vector.version == "2.0":
        return _score_v2(vector)
    if vector.version != "4.0":
        return _score_v3(vector)
    threat, environment = vector.groups()
    result, macro = _score_v4(vector)
    name = "CVSS-B" + "T" * threat + "E" * environment
    if name == "CVSS-B":
        return [(name, result)], macro
    return [("CVSS-B", _score_v4(vector.only(_V4_BASE))[0]), (name, result)], macro


def final(vector):
    return scores(vector)[0][-1][1]


def rating(version, score):
    if version == "2.0":
        return "Low" if score < 4 else "Medium" if score < 7 else "High"
    if score == 0:
        return "None"
    return "Low" if score < 4 else "Medium" if score < 7 else "High" if score < 9 else "Critical"


def _rated(vector):
    score = final(vector)
    return f"{float(score):.1f} {rating(vector.version, score)}"


# --- reading ------------------------------------------------------------------------------------------------

_PREFIX = re.compile(r"CVSS[:V]?(\d+(?:\.\d+)?)[/#]", re.I)
_SCORE = re.compile(r"\d{1,2}(?:\.\d+)?")
_METRIC = re.compile(r"[A-Z]{1,3}:[A-Z]+(?:/[A-Z]{1,3}:[A-Z]+)*/?", re.I)


def _short(text, limit=60):
    return text if len(text) <= limit else text[:limit - 3] + "..."


def _pairs(text):
    metrics = {}
    for part in text.strip("/").split("/"):
        key, colon, value = part.upper().partition(":")
        if not colon or not key or not value:
            raise ValueError(f"cannot read {_short(part)!r}: a vector is made of parts like AV:N, separated by /")
        if key in metrics:
            raise ValueError(f"{key} is written twice")
        metrics[key] = value
    return metrics


def _check(version, metrics):
    known = _METRICS[version]
    for key, value in metrics.items():
        if key not in known:
            raise ValueError(f"CVSS {version} has no metric {_short(key)!r}")
        if value not in known[key][1]:
            allowed = ", ".join(_WRITTEN.get(v, v) for v in known[key][1])
            name = "Au" if key == "AU" and version == "2.0" else key
            raise ValueError(f"{name}:{_short(value)} is not a CVSS {version} value; {known[key][0]} takes {allowed}")


def _read_vector(text, claim=None):
    notes = []
    prefix = _PREFIX.match(text)
    metrics = _pairs(text[prefix.end():] if prefix else text)
    if prefix:
        written = prefix.group(1)
        version = {"2": "2.0", "4": "4.0"}.get(written, written)
        if version not in _METRICS:
            raise ValueError(f"there is no CVSS {written} vector format; this reads 2.0, 3.0, 3.1 and 4.0")
    else:
        version = "4.0" if metrics.keys() & {"VC", "VI", "VA", "AT"} else "2.0" if "AU" in metrics else "3.1"
        if version != "2.0":
            notes.append(f"the vector has no CVSS: prefix; its metrics were read as CVSS {version}")
    _check(version, metrics)
    missing = [k for k in _BASE[version] if k not in metrics]
    if missing:
        names = ", ".join(f"{'Au' if k == 'AU' else k} ({_METRICS[version][k][0]})" for k in missing)
        raise ValueError(f"this CVSS {version} vector is incomplete, it has no {names}")
    if version == "4.0" and list(metrics) != [k for k in _V4 if k in metrics]:
        notes.append("CVSS 4.0 fixes the order of the metrics and this vector is out of order; strict parsers reject it")
    return Vector(version, metrics, notes, claim)


def _read_score(text):
    score = Fraction(text)
    if score > 10:
        raise ValueError(f"{text} is not a CVSS score: scores run from 0.0 to 10.0")
    if (score * 10).denominator != 1:
        raise ValueError(f"{text} is not a CVSS score: scores have one decimal")
    return score


def _is_vector(token):
    """Whether a token is a vector of its own, as opposed to a change like AV:L or PR:H/UI:R."""
    return bool(_PREFIX.match(token)) or token.count("/") >= 5


def read(text):
    """[(vector, [changes])] and bare scores, in the order written."""
    if len(text) > MAX_CHARS:
        raise ValueError(f"the reference is {len(text):,} characters long; at most {MAX_CHARS:,} are read")
    items, claim = [], None
    for token in re.split(r"[\s,;]+", text.strip()):
        token = token.strip("()[]")
        if not token:
            continue
        joined = re.match(r"(\d{1,2}(?:\.\d+)?)/(?=CVSS|AV:)", token, re.I)  # "7.5/CVSS:3.1/AV:N/..."
        if joined:
            if claim is not None:
                items.append(claim)
            claim, token = _read_score(joined.group(1)), token[joined.end():]
        if _SCORE.fullmatch(token):
            if claim is not None:
                items.append(claim)
            claim = _read_score(token)
        elif _is_vector(token):
            items.append((_read_vector(token, claim), []))
            claim = None
        elif _METRIC.fullmatch(token):
            if claim is not None or not items or isinstance(items[-1], Fraction):
                raise ValueError(f"{_short(token)!r} is only part of a vector; write the whole vector, "
                                 "then the change: \"CVSS:3.1/AV:N/... AV:L\"")
            vector, changes = items[-1]
            change = _pairs(token)
            _check(vector.version, change)
            changes.append(change)
        else:
            raise ValueError(f"cannot read {_short(token)!r}: write a CVSS vector such as "
                             "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H, or a score such as 7.5")
    if claim is not None:
        items.append(claim)
    if not items:
        raise ValueError("write a CVSS vector or score after @cvss:, for example @cvss:7.5")
    if len(items) > MAX_VECTORS:
        raise ValueError(f"{len(items)} vectors or scores in one reference; at most {MAX_VECTORS} are read")
    return items


# --- writing ------------------------------------------------------------------------------------------------

_BTE = {"CVSS-B": "base metrics only", "CVSS-BT": "base and threat metrics", "CVSS-BE": "base and environmental metrics",
        "CVSS-BTE": "base, threat and environmental metrics"}


_V2_NOTE = "CVSS 2.0 itself has no ratings; Low, Medium and High are NVD's ranges, and there is no Critical"
_GENERAL_NOTE = "a score without environmental metrics rates the flaw in general, not the risk to one system"


def _headline(vector, results):
    name, score = results[-1]
    line = f"CVSS {vector.version} score {float(score):.1f}, {rating(vector.version, score)}"
    if vector.version == "4.0":
        line += f" ({name}: {_BTE[name]}"
        return line + (f"; the base score alone is {float(results[0][1]):.1f})" if len(results) > 1 else ")")
    if len(results) == 1:
        return line + " (base score)"
    return line + " (" + ", ".join(f"{n} {float(s):.1f}" for n, s in results) + ")"


def _v4_threat_note(vector):
    options = []
    for value, meaning in (("P", "proof of concept only"), ("U", "no known exploit")):
        options.append(f"{_rated(Vector('4.0', {**vector.metrics, 'E': value}))} with E:{value} ({meaning})")
    return "no Exploit Maturity (E) is given, so CVSS 4.0 assumes attacks are happening; it would be " + ", ".join(options)


def _describe(vector):
    metrics = _METRICS[vector.version]
    results, detail = scores(vector)
    score = results[-1][1]
    lines = [_headline(vector, results), f"  vector  {vector.text()}"]
    unset = []
    for key, value in vector.metrics.items():
        if value in _UNSET:
            unset.append(vector.pair(key))
            continue
        name, values = metrics[key]
        lines.append(f"  {vector.pair(key):<7} {name}: {values[value]}")
    if vector.version == "4.0":
        if detail:
            lines.append(f"  group   MacroVector {detail}, the set of similar vectors the score is read from")
    else:
        lines.append(f"  parts   exploitability {float(detail[0]):.1f}, impact {float(detail[1]):.1f} (of the base score)")
    notes = list(vector.notes)
    if vector.claim is not None:
        same = [n for n, s in results if s == vector.claim]
        if vector.claim == score:
            notes.append(f"the score written with it, {float(vector.claim):.1f}, is right")
        elif same:
            notes.append(f"the score written with it, {float(vector.claim):.1f}, is its {same[0]} score")
        else:
            notes.append(f"the score written with it, {float(vector.claim):.1f}, does not match: "
                         "this vector gives " + ", ".join(f"{n} {float(s):.1f}" for n, s in results))
    if unset:
        notes.append(f"not defined, so without effect: {', '.join(unset)}")
    if score == 0 and results[0][1] == 0:
        notes.append("no confidentiality, integrity or availability impact, so the score is 0 whatever the rest says")
    elif vector.version == "4.0" and not vector.value("E"):
        notes.append(_v4_threat_note(vector))
    if vector.version == "4.0" and any(vector.value(k) for k in _SUPPLEMENTAL):
        written = ", ".join(k for k in _SUPPLEMENTAL if vector.value(k))
        notes.append(f"supplemental metrics ({written}) add information; they never change the score")
    if vector.version == "3.0":
        newer = final(Vector("3.1", vector.metrics))
        if newer != score:
            notes.append(f"the same metrics score {float(newer):.1f} under CVSS 3.1, which changed the formula")
    if vector.version == "2.0":
        notes.append(_V2_NOTE)
    if not vector.groups()[1]:
        notes.append(_GENERAL_NOTE)
    return lines, notes


def _delta(old, new):
    change = final(new) - final(old)
    return "no change" if change == 0 else f"{float(change):+.1f}"


def _apply(vector, changes):
    """The vector after changes; a change replaces a metric or adds one, kept in the standard order."""
    merged = {**vector.metrics, **changes}
    return Vector(vector.version, {k: merged[k] for k in _METRICS[vector.version] if k in merged})


def _changed(vector, changes):
    lines = []
    for change in changes:
        new = _apply(vector, change)
        written = "/".join(new.pair(k) for k in change)
        lines.append(f"With {written}: {_rated(new)} (was {_rated(vector)}, {_delta(vector, new)})")
        lines.append(f"  vector  {new.text()}")
    return lines


def _compare(vectors):
    """How each later vector differs from the first, when both speak the same CVSS generation."""
    lines = []
    first = vectors[0]
    for number, other in enumerate(vectors[1:], 2):
        if other.version[0] != first.version[0]:
            lines.append(f"  1 -> {number}: CVSS {first.version} and {other.version} score differently, "
                         "so the two numbers do not compare directly")
            continue
        parts = []
        for key in _METRICS[first.version]:
            old, new = first.value(key), other.value(key)
            if old != new:
                name = "Au" if key == "AU" and first.version == "2.0" else key
                parts.append(f"{name} {_WRITTEN.get(old, old) or 'not set'} -> {_WRITTEN.get(new, new) or 'not set'}")
        lines.append(f"  1 -> {number}: {_rated(first)} -> {_rated(other)} ({_delta(first, other)}); "
                     + (", ".join(parts) if parts else "the same metrics"))
    return lines


def _describe_score(score):
    text = f"{float(score):.1f}"
    ranges = {"None": "0.0", "Low": "0.1-3.9", "Medium": "4.0-6.9", "High": "7.0-8.9", "Critical": "9.0-10.0"}
    new, old = rating("3.1", score), rating("2.0", score)
    old_range = {"Low": "0.0-3.9", "Medium": "4.0-6.9", "High": "7.0-10.0"}[old]
    return [f"CVSS score {text}: {new} in CVSS 3.x and 4.0 ({ranges[new]}); "
            f"{old} on NVD's scale for CVSS 2.0 ({old_range})"]


def expand(target):
    items = read(target)
    vectors = [item[0] for item in items if not isinstance(item, Fraction)]
    blocks, notes = [], []
    for item in items:
        if isinstance(item, Fraction):
            blocks.append(_describe_score(item))
            continue
        vector, changes = item
        lines, own = _describe(vector)
        if len(vectors) > 1:
            number = vectors.index(vector) + 1
            lines[0] = f"{number}. {lines[0]}"
            own = [note if note in (_V2_NOTE, _GENERAL_NOTE) else f"{number}: {note}" for note in own]
        blocks.append(lines + _changed(vector, changes))
        notes += [note for note in own if note not in notes]
    if len(vectors) > 1:
        blocks.append(["Differences"] + _compare(vectors))
    text = "\n\n".join("\n".join(block) for block in blocks)
    if notes:
        text += "\nNotes\n" + "\n".join(f"  - {note}" for note in notes)
    return text


def preview(query):
    """[(text to insert, what to show, detail)] for what is typed so far."""
    query = query.strip().strip("\"'`")
    if not query:
        return [(text, text, meta) for text, meta in EXAMPLES]
    try:
        items = read(query)
    except ValueError:
        return []
    if len(items) > 1:
        return []
    text = f'"{query}"' if re.search(r"[\s()\[\],;]", query) else query
    if isinstance(items[0], Fraction):
        return [(text, f"{float(items[0]):.1f} = {rating('3.1', items[0])}", "severity rating")]
    vector, changes = items[0]
    shown = f"CVSS {vector.version}: {_rated(vector)}"
    for change in changes:
        shown += f" -> {_rated(_apply(vector, change))}"
    return [(text, shown, "score and severity")]
