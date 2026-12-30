"""End-to-end check of cvss-ref against a real Hermes checkout (not collected by pytest).

    PYTHONPATH=<hermes checkout> <hermes venv python> tests/e2e/cvss_ref_e2e.py

Installs the plugin into a throwaway HERMES_HOME and runs real one-shot `hermes chat` turns
against a loopback provider, then reads the request Hermes sent to the model: the `@cvss:`
references must have been expanded in place. A child process then asks the TUI gateway's own
`complete.path` handler for `@cvss:` suggestions. Nothing leaves 127.0.0.1.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HOME = Path(os.environ.get("CVSS_E2E_HOME") or tempfile.mkdtemp(prefix="cvss-ref-e2e-"))
ANSWER = "ANSWER-c55 all done"
V31 = "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"
V40 = "CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:N/SI:N/SA:N"


def _env() -> dict:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("OPENAI", "ANTHROPIC", "OPENROUTER", "GIT_"))}
    env.update(HERMES_HOME=str(HOME), HERMES_DISABLE_LAZY_INSTALLS="1", PYTHONUTF8="1",
               PYTHONIOENCODING="utf-8", CVSS_E2E_HOME=str(HOME))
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
    """Ask the TUI gateway for @cvss: suggestions (its import moves stdout, so write a file)."""
    from hermes_cli.plugins import discover_plugins
    from tui_gateway import server

    discover_plugins(force=True)
    out = {}
    for word in (f"@cvss:{V31}", "@cvss:", "@cvss:7.5", "@cvss:banana"):
        out[word] = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "complete.path", "params": {"word": word}})
    (HOME / "complete.json").write_text(json.dumps(out, ensure_ascii=False, default=str), encoding="utf-8")
    return 0


def main() -> int:
    from tests.fakes.fake_llm_provider import FakeLLMServer, Text, write_hermes_home

    prompts = (
        f"The scanner reports @cvss:{V31}. How bad is it?",
        f'Is the advisory right: @cvss:"9.8 {V31.replace("PR:N", "PR:L")} AV:L"?',
        f"Compare @cvss:{V40}, the old @cvss:(AV:N/AC:L/Au:N/C:P/I:P/A:P) and @cvss:banana?",
    )
    with FakeLLMServer([Text(ANSWER) for _ in prompts]) as srv:
        write_hermes_home(HOME, srv.base_url, extra_config="plugins:\n  enabled: [cvss-ref]\n")
        shutil.copytree(REPO / "cvss-ref", HOME / "plugins" / "cvss-ref")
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

    # A bare vector whose sentence "." stays out of it.
    assert f"CVSS 3.1 score 9.8, Critical (base score)\n  vector  {V31}\n" in first
    assert "plugin expansion error" not in first
    # A quoted reference: a claimed score and a change.
    assert "CVSS 3.1 score 8.8, High (base score)" in second
    assert "With AV:L: 7.8 High (was 8.8 High, -1.0)" in second
    assert "the score written with it, 9.8, does not match: this vector gives base 8.8" in second
    assert "plugin expansion error" not in second
    # Three references in one message: 4.0, 2.0 in the usual parentheses, and one that cannot be read.
    assert "CVSS 4.0 score 9.3, Critical (CVSS-B: base metrics only)" in third
    assert "CVSS 2.0 score 7.5, High (base score)" in third
    assert "@cvss:banana?: plugin expansion error: cannot read 'banana': write a CVSS vector" in third

    run = subprocess.run([sys.executable, __file__, "child"], env=_env(), capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=300)
    assert run.returncode == 0, run.stderr[-4000:]
    replies = json.loads((HOME / "complete.json").read_text(encoding="utf-8-sig"))
    for word, reply in replies.items():
        items = reply["result"]["items"]
        print(word, "->", [(i["text"], i.get("display"), i.get("meta")) for i in items])
    preview = replies[f"@cvss:{V31}"]["result"]["items"]
    assert [(i["text"], i["display"]) for i in preview] == [(f"@cvss:{V31}", "CVSS 3.1: 9.8 Critical")], preview
    examples = replies["@cvss:"]["result"]["items"]
    assert [i["text"] for i in examples] == [f"@cvss:{V31}", f"@cvss:{V40}", "@cvss:7.5"], examples
    assert [i["display"] for i in replies["@cvss:7.5"]["result"]["items"]] == ["7.5 = High"]
    assert replies["@cvss:banana"]["result"]["items"] == []
    print("E2E OK")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(child())
    code = main()
    shutil.rmtree(HOME, ignore_errors=True)
    sys.exit(code)
