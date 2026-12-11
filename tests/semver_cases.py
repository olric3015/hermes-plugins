"""Cases for holding semver-ref against npm's semver package (tests/semver_oracle.js).

``answer`` puts semver-ref's own result in the shape the oracle prints, so the two can be compared
with ``==``; an exception becomes ``"ERROR"``, as the oracle reports a thrown error.
"""

import functools

NUMBERS = ["0", "1", "2", "3", "9", "10", "11", "42", "00", "01", "x", "X", "*", "9007199254740991",
           "9007199254740992"]
PRE_IDS = ["alpha", "beta", "rc", "0", "1", "2", "10", "11", "a1", "1a", "-", "--", "x", "01", "0a",
           "beta-2", "pre", "9007199254740992"]
BUILD_IDS = ["build", "001", "1", "sha", "exp", "x-y"]
OPERATORS = ["", "=", "^", "~", "~>", ">", ">=", "<", "<=", "v", "=v", "> ", ">= ", "^ ", "~ ", "<v"]


def fixture_cases(fixtures):
    cases = []
    for r, v in fixtures["pairs"]:
        cases += [{"kind": "satisfies", "v": v, "r": r}, {"kind": "range", "r": r},
                  {"kind": "minVersion", "r": r}]
    for r in fixtures["ranges"]:
        cases += [{"kind": "range", "r": r}, {"kind": "minVersion", "r": r}]
    for a, b in fixtures["vpairs"]:
        cases += [{"kind": "compare", "a": a, "b": b}, {"kind": "compareBuild", "a": a, "b": b},
                  {"kind": "diff", "a": a, "b": b}, {"kind": "valid", "v": a}, {"kind": "valid", "v": b}]
    for v in fixtures["versions"]:
        cases.append({"kind": "valid", "v": v})
    return cases


def _number(rnd, exact=False):
    pool = [n for n in NUMBERS if n not in ("x", "X", "*")] if exact else NUMBERS
    return rnd.choice(pool[:9] if rnd.random() < 0.8 else pool)


def random_version(rnd):
    text = ".".join(_number(rnd, exact=True) if rnd.random() < 0.95 else _number(rnd) for _ in range(3))
    if rnd.random() < 0.15:
        text = "v" + text
    if rnd.random() < 0.45:
        text += "-" + ".".join(rnd.choice(PRE_IDS) for _ in range(rnd.randint(1, 3)))
    if rnd.random() < 0.15:
        text += "+" + ".".join(rnd.choice(BUILD_IDS) for _ in range(rnd.randint(1, 2)))
    return text


def _partial(rnd):
    shape = rnd.random()
    if shape < 0.35:
        return random_version(rnd)
    parts = [_number(rnd) for _ in range(rnd.randint(1, 3))]
    return ".".join(parts)


def random_range(rnd):
    sets = []
    for _ in range(rnd.choice([1, 1, 1, 2, 3])):
        if rnd.random() < 0.15:
            sets.append(f"{_partial(rnd)} - {_partial(rnd)}")
            continue
        parts = [rnd.choice(OPERATORS) + _partial(rnd) for _ in range(rnd.choice([1, 1, 2, 3]))]
        if rnd.random() < 0.04:
            parts.append(rnd.choice(["*", "x", "", "junk", "1.2.3.4", ">=", "^"]))
        sets.append((" " * rnd.choice([1, 1, 2])).join(parts))
    joiner = rnd.choice([" || ", "||", "  ||  "])
    return joiner.join(sets)


def random_cases(rnd, count):
    cases = []
    for _ in range(count):
        r = random_range(rnd)
        versions = [random_version(rnd) for _ in range(rnd.randint(2, 5))]
        a, b = versions[0], versions[1]
        cases += [{"kind": "range", "r": r}, {"kind": "satisfies", "v": a, "r": r},
                  {"kind": "minVersion", "r": r}, {"kind": "maxSatisfying", "list": versions, "r": r},
                  {"kind": "compare", "a": a, "b": b}, {"kind": "compareBuild", "a": a, "b": b},
                  {"kind": "diff", "a": a, "b": b}, {"kind": "valid", "v": a},
                  {"kind": "sort", "list": versions}]
    return cases


def answer(versions, case):
    """semver-ref's answer to one oracle case, in the oracle's JSON shape."""
    V = versions
    try:
        kind = case["kind"]
        if kind == "valid":
            try:
                return V.Version(case["v"]).version
            except V.SemVerError:
                return None
        if kind == "compare":
            return V.compare(V.Version(case["a"]), V.Version(case["b"]))
        if kind == "compareBuild":
            return V.compare_build(V.Version(case["a"]), V.Version(case["b"]))
        if kind == "diff":
            return V.diff(V.Version(case["a"]), V.Version(case["b"]))
        if kind == "sort":
            parsed = {text: V.Version(text) for text in case["list"]}
            key = functools.cmp_to_key(lambda x, y: V.compare_build(parsed[x], parsed[y]))
            return sorted(case["list"], key=key)
        if kind == "range":
            return V.Range(case["r"]).range
        if kind == "satisfies":
            try:
                rng = V.Range(case["r"])
            except V.SemVerError:
                return False
            try:
                return rng.test(V.Version(case["v"]))
            except V.SemVerError:
                return False
        if kind == "maxSatisfying":
            try:
                rng = V.Range(case["r"])
            except V.SemVerError:
                return None
            best = None
            for text in case["list"]:
                try:
                    version = V.Version(text)
                except V.SemVerError:
                    continue
                if rng.test(version) and (best is None or V.compare(best[1], version) == -1):
                    best = (text, version)
            return best[0] if best else None
        if kind == "minVersion":
            found = V.min_version(V.Range(case["r"]))
            return found.version if found else None
        raise AssertionError(kind)
    except V.SemVerError:
        return "ERROR"
