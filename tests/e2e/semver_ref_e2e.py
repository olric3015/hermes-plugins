"""End-to-end check of semver-ref against a real Hermes checkout (not collected by pytest).

    PYTHONPATH=<hermes checkout> <hermes venv python> tests/e2e/semver_ref_e2e.py

Installs the plugin into a throwaway HERMES_HOME and runs real one-shot `hermes chat` turns
against a loopback provider, then reads the request Hermes sent to the model: the `@semver:`
references must have been expanded in place. A child process then asks the TUI gateway's own
`complete.path` handler for `@semver:` suggestions. Nothing leaves 127.0.0.1.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HOME = Path(os.environ.get("SEMVER_E2E_HOME") or tempfile.mkdtemp(prefix="semver-ref-e2e-"))
ANSWER = "ANSWER-s3v all done"


def _env() -> dict:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("OPENAI", "ANTHROPIC", "OPENROUTER", "GIT_"))}
    env.update(HERMES_HOME=str(HOME), HERMES_DISABLE_LAZY_INSTALLS="1", PYTHONUTF8="1",
               PYTHONIOENCODING="utf-8", SEMVER_E2E_HOME=str(HOME))
    return env


def _hermes(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "hermes_cli.main", *args], env=_env(),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)


def _user_text(body: dict) -> str:
    """The newest user message of a chat-completions request, as plain text."""
    message = [m for m in body["messages"] if m.get("role") == "user"][-1]
    content = message["content"]
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    return content


def child() -> int:
    """Ask the TUI gateway for @semver: suggestions (its import moves stdout, so write a file)."""
    from hermes_cli.plugins import discover_plugins
    from tui_gateway import server

    discover_plugins(force=True)
    out = {}
    for word in ("@semver:^1.2", "@semver:", '@semver:"1.9.9-beta.1 ^1.2.0"', "@semver:junk"):
        out[word] = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "complete.path", "params": {"word": word}})
    (HOME / "complete.json").write_text(json.dumps(out, ensure_ascii=False, default=str), encoding="utf-8")
    return 0


def main() -> int:
    from tests.fakes.fake_llm_provider import FakeLLMServer, Text, write_hermes_home

    prompts = (
        'Which of these will npm install? @semver:"1.1.9 1.4.2 1.9.9-beta.1 2.0.0 ^1.2.0" and is @semver:^0.2.3.',
        'Sort these: @semver:"1.0.0-rc.1 1.0.0 1.0.0-beta.11 1.0.0-beta.2" then @semver:v1.4.0-beta.2+exp.sha.5114f85',
        'What does this allow? @semver:">=1.2.0 <2 || 3.x" and @semver:01.2.3',
    )
    with FakeLLMServer([Text(ANSWER) for _ in prompts]) as srv:
        write_hermes_home(HOME, srv.base_url, extra_config="plugins:\n  enabled: [semver-ref]\n")
        shutil.copytree(REPO / "semver-ref", HOME / "plugins" / "semver-ref")
        # No -Q: quiet mode sends the query to the agent without expanding @ references.
        for prompt in prompts:
            run = _hermes("chat", "-q", prompt, "--oneshot")
            assert run.returncode == 0, f"hermes chat failed:\n{run.stdout[-2000:]}\n{run.stderr[-2000:]}"
            assert ANSWER in run.stdout, "the scripted answer was not printed"
        first, second, third = (_user_text(body) for body in srv.main_requests()[:3])
    for text in (first, second, third):
        print(text)
        print("-" * 40)
        assert "unsupported reference type" not in text

    # Versions checked against a range, and an unquoted caret range whose sentence "." stays out.
    assert "Range ^1.2.0 means >=1.2.0 <2.0.0-0" in first
    assert "  1.1.9         no   below 1.2.0" in first
    assert "  1.4.2         yes" in first
    assert ("  1.9.9-beta.1  no   pre-release: no comparator here names a 1.9.9 pre-release, "
            "so npm leaves it out") in first
    assert "  2.0.0         no   not below 2.0.0" in first
    assert "Highest match: 1.4.2 (npm maxSatisfying)" in first
    assert "Range ^0.2.3 (npm semver 7 rules)\n  means: >=0.2.3 <0.3.0-0" in first
    assert "  - with major 0, ^ stays within the minor" in first
    assert "plugin expansion error" not in first
    # Versions sorted, and one version with a leading v and build metadata.
    assert "4 versions, lowest to highest" in second
    assert "   2. 1.0.0-beta.11   > 1: pre-release field 2: 11 > 2 (numbers compare as numbers)" in second
    assert "   4. 1.0.0           > 3: a release sorts after its pre-releases" in second
    assert "SemVer 1.4.0-beta.2+exp.sha.5114f85 (read with npm semver 7 rules)" in second
    assert "  build exp.sha.5114f85: metadata only; ignored when comparing and matching" in second
    assert "  - the leading v is not part of SemVer; npm reads it as 1.4.0-beta.2" in second
    assert "plugin expansion error" not in second
    # Two sets joined by ||, and a value npm refuses.
    assert "  means: >=1.2.0 <2.0.0-0||>=3.0.0 <4.0.0-0" in third
    assert "    set 2: at least 3.0.0 and below 4.0.0" in third
    assert ("@semver:01.2.3: plugin expansion error: '01.2.3' is not a version or a range npm accepts: "
            "'01.2.3' is not a valid range part (SemVer numbers have no leading zeros)") in third

    run = subprocess.run([sys.executable, __file__, "child"], env=_env(), capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=300)
    assert run.returncode == 0, run.stderr[-4000:]
    replies = json.loads((HOME / "complete.json").read_text(encoding="utf-8-sig"))
    for word, reply in replies.items():
        items = reply["result"]["items"]
        print(word, "->", [(i["text"], i.get("display"), i.get("meta")) for i in items])
    preview = replies["@semver:^1.2"]["result"]["items"]
    assert [(i["text"], i["display"]) for i in preview] == [("@semver:^1.2", "^1.2 = >=1.2.0 <2.0.0-0")], preview
    examples = replies["@semver:"]["result"]["items"]
    assert [i["text"] for i in examples] == ["@semver:^1.2.3", '@semver:"1.4.2 ^1.2.0"',
                                             '@semver:"1.0.0-alpha 1.0.0-beta 1.0.0"'], examples
    match = replies['@semver:"1.9.9-beta.1 ^1.2.0"']["result"]["items"]
    assert [i["display"] for i in match] == ["1.9.9-beta.1 in ^1.2.0: no"], match
    assert replies["@semver:junk"]["result"]["items"] == []
    print("E2E OK")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(child())
    code = main()
    shutil.rmtree(HOME, ignore_errors=True)
    sys.exit(code)
