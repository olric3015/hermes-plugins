"""End-to-end check of exit-ref against a real Hermes checkout (not collected by pytest).

    PYTHONPATH=<hermes checkout> <hermes venv python> tests/e2e/exit_ref_e2e.py

Installs the plugin into a throwaway HERMES_HOME and runs real one-shot `hermes chat` turns
against a loopback provider, then reads the request Hermes sent to the model: the `@exit:`
references must have been expanded in place. A child process then asks the TUI gateway's own
`complete.path` handler for `@exit:` suggestions. Nothing leaves 127.0.0.1.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HOME = Path(os.environ.get("EXIT_E2E_HOME") or tempfile.mkdtemp(prefix="exit-ref-e2e-"))
ANSWER = "ANSWER-x1t all done"


def _env() -> dict:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("OPENAI", "ANTHROPIC", "OPENROUTER", "GIT_"))}
    env.update(HERMES_HOME=str(HOME), HERMES_DISABLE_LAZY_INSTALLS="1", PYTHONUTF8="1",
               PYTHONIOENCODING="utf-8", EXIT_E2E_HOME=str(HOME))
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
    """Ask the TUI gateway for @exit: suggestions (its import moves stdout, so write a file)."""
    from hermes_cli.plugins import discover_plugins
    from tui_gateway import server

    discover_plugins(force=True)
    out = {}
    for word in ("@exit:137", "@exit:", "@exit:-1073741819", "@exit:banana"):
        out[word] = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "complete.path", "params": {"word": word}})
    (HOME / "complete.json").write_text(json.dumps(out, ensure_ascii=False, default=str), encoding="utf-8")
    return 0


def main() -> int:
    from tests.fakes.fake_llm_provider import FakeLLMServer, Text, write_hermes_home

    prompts = (
        "My build died with @exit:137 and the Windows runner said @exit:0xC0000005.",
        'Python gave returncode @exit:-11 and the job log says @exit:"exit code 127, 141"',
        "What does @exit:SIGTERM mean, and @exit:banana?",
    )
    with FakeLLMServer([Text(ANSWER) for _ in prompts]) as srv:
        write_hermes_home(HOME, srv.base_url, extra_config="plugins:\n  enabled: [exit-ref]\n")
        shutil.copytree(REPO / "exit-ref", HOME / "plugins" / "exit-ref")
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

    # A signal status, and a Windows status whose sentence "." stays out of the value.
    assert "Exit code 137\n  meaning   killed by signal 9: a shell reports 128 + the signal number" in first
    assert "  signal    SIGKILL (kill): ends the process at once" in first
    assert "the Linux OOM killer" in first
    assert "Exit code 0xC0000005 (3221225477), a Windows exit code" in first
    assert "  meaning   STATUS_ACCESS_VIOLATION: access violation" in first
    assert "plugin expansion error" not in first
    # A Python returncode, and two codes in one quoted value with filler words.
    assert "Exit code -11\n  meaning   as a returncode from Python's subprocess or asyncio: killed by signal 11" in second
    assert "  signal    SIGSEGV (segmentation fault)" in second
    assert "Exit code 127\n  meaning   command not found" in second
    assert "Exit code 141" in second and "  signal    SIGPIPE (broken pipe)" in second
    assert "plugin expansion error" not in second
    # A signal name, and a value that is neither.
    assert "Signal SIGTERM (15 on Linux and macOS)" in third
    assert "  exit code 143 in a shell; returncode -15 in Python's subprocess" in third
    assert ("@exit:banana?: plugin expansion error: 'banana' is not an exit code or a signal name: "
            "try 137, 0xC0000005, -9 or SIGKILL") in third

    run = subprocess.run([sys.executable, __file__, "child"], env=_env(), capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=300)
    assert run.returncode == 0, run.stderr[-4000:]
    replies = json.loads((HOME / "complete.json").read_text(encoding="utf-8-sig"))
    for word, reply in replies.items():
        items = reply["result"]["items"]
        print(word, "->", [(i["text"], i.get("display"), i.get("meta")) for i in items])
    preview = replies["@exit:137"]["result"]["items"]
    assert [(i["text"], i["display"]) for i in preview] == [("@exit:137", "137 = killed by SIGKILL (128 + 9)")], preview
    examples = replies["@exit:"]["result"]["items"]
    assert [i["text"] for i in examples] == ["@exit:137", "@exit:127", "@exit:0xC0000005"], examples
    windows = replies["@exit:-1073741819"]["result"]["items"]
    assert [i["display"] for i in windows] == ["0xC0000005 = STATUS_ACCESS_VIOLATION"], windows
    assert replies["@exit:banana"]["result"]["items"] == []
    print("E2E OK")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(child())
    code = main()
    shutil.rmtree(HOME, ignore_errors=True)
    sys.exit(code)
