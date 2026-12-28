"""End-to-end check of float-ref against a real Hermes checkout (not collected by pytest).

    PYTHONPATH=<hermes checkout> <hermes venv python> tests/e2e/float_ref_e2e.py

Installs the plugin into a throwaway HERMES_HOME and runs real one-shot `hermes chat` turns
against a loopback provider, then reads the request Hermes sent to the model: the `@float:`
references must have been expanded in place. A child process then asks the TUI gateway's own
`complete.path` handler for `@float:` suggestions. Nothing leaves 127.0.0.1.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HOME = Path(os.environ.get("FLOAT_E2E_HOME") or tempfile.mkdtemp(prefix="float-ref-e2e-"))
ANSWER = "ANSWER-f10t all done"


def _env() -> dict:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("OPENAI", "ANTHROPIC", "OPENROUTER", "GIT_"))}
    env.update(HERMES_HOME=str(HOME), HERMES_DISABLE_LAZY_INSTALLS="1", PYTHONUTF8="1",
               PYTHONIOENCODING="utf-8", FLOAT_E2E_HOME=str(HOME))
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
    """Ask the TUI gateway for @float: suggestions (its import moves stdout, so write a file)."""
    from hermes_cli.plugins import discover_plugins
    from tui_gateway import server

    discover_plugins(force=True)
    out = {}
    for word in ("@float:0.1+0.2", "@float:", "@float:0.75", "@float:banana"):
        out[word] = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "complete.path", "params": {"word": word}})
    (HOME / "complete.json").write_text(json.dumps(out, ensure_ascii=False, default=str), encoding="utf-8")
    return 0


def main() -> int:
    from tests.fakes.fake_llm_provider import FakeLLMServer, Text, write_hermes_home

    prompts = (
        "Why does @float:0.1+0.2==0.3 fail, and what is @float:0.1.",
        'Our user ID @float:9007199254740993 changes in the browser; also @float:"f32 0.1, 2.675"',
        "What is stored for @float:0x3FB999999999999A, and @float:banana?",
    )
    with FakeLLMServer([Text(ANSWER) for _ in prompts]) as srv:
        write_hermes_home(HOME, srv.base_url, extra_config="plugins:\n  enabled: [float-ref]\n")
        shutil.copytree(REPO / "float-ref", HOME / "plugins" / "float-ref")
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

    # A comparison without spaces, and a number whose sentence "." stays out of the value.
    assert "0.1+0.2==0.3 is False in double arithmetic\n  left      0.30000000000000004, stored 0.3000" in first
    assert "  exactly   True, so rounding changed the answer" in first
    assert "0.1 as a double (binary64: Python float, JavaScript number, C double)" in first
    assert "  stored    0.1000000000000000055511151231257827021181583404541015625\n" in first
    assert "plugin expansion error" not in first
    # A large integer, and two values in one quoted reference.
    assert "  prints    9007199254740992.0 in Python, 9007199254740992 in JavaScript" in second
    assert "0.1 as a float32 (binary32: C float, numpy.float32)" in second
    assert "round(2.675, 2) in Python and (2.675).toFixed(2) in JavaScript give 2.67, not 2.68" in second
    assert "plugin expansion error" not in second
    # A bit pattern, and a value that is not a number.
    assert "The bits 0x3FB999999999999A as a double" in third and "  prints    0.1\n" in third
    assert "@float:banana?: plugin expansion error: cannot read 'banana': write a number" in third

    run = subprocess.run([sys.executable, __file__, "child"], env=_env(), capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=300)
    assert run.returncode == 0, run.stderr[-4000:]
    replies = json.loads((HOME / "complete.json").read_text(encoding="utf-8-sig"))
    for word, reply in replies.items():
        items = reply["result"]["items"]
        print(word, "->", [(i["text"], i.get("display"), i.get("meta")) for i in items])
    preview = replies["@float:0.1+0.2"]["result"]["items"]
    assert [(i["text"], i["display"]) for i in preview] == [
        ("@float:0.1+0.2", "0.1+0.2 = 0.30000000000000004")], preview
    examples = replies["@float:"]["result"]["items"]
    assert [i["text"] for i in examples] == ["@float:0.1", '@float:"0.1 + 0.2"', "@float:9007199254740993"], examples
    exact = replies["@float:0.75"]["result"]["items"]
    assert [i["display"] for i in exact] == ["0.75 is stored exactly"], exact
    assert replies["@float:banana"]["result"]["items"] == []
    print("E2E OK")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(child())
    code = main()
    shutil.rmtree(HOME, ignore_errors=True)
    sys.exit(code)
