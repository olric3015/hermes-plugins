"""End-to-end check of errno-ref against a real Hermes checkout (not collected by pytest).

    PYTHONPATH=<hermes checkout> <hermes venv python> tests/e2e/errno_ref_e2e.py

Installs the plugin into a throwaway HERMES_HOME and runs real one-shot `hermes chat` turns
against a loopback provider, then reads the request Hermes sent to the model: the `@errno:`
references must have been expanded in place. A child process then asks the TUI gateway's own
`complete.path` handler for `@errno:` suggestions. Nothing leaves 127.0.0.1.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HOME = Path(os.environ.get("ERRNO_E2E_HOME") or tempfile.mkdtemp(prefix="errno-ref-e2e-"))
ANSWER = "ANSWER-e7n all done"


def _env() -> dict:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("OPENAI", "ANTHROPIC", "OPENROUTER", "GIT_"))}
    env.update(HERMES_HOME=str(HOME), HERMES_DISABLE_LAZY_INSTALLS="1", PYTHONUTF8="1",
               PYTHONIOENCODING="utf-8", ERRNO_E2E_HOME=str(HOME))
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
    """Ask the TUI gateway for @errno: suggestions (its import moves stdout, so write a file)."""
    from hermes_cli.plugins import discover_plugins
    from tui_gateway import server

    discover_plugins(force=True)
    out = {}
    for word in ("@errno:ECONNREFUSED", "@errno:", "@errno:-4058", "@errno:banana"):
        out[word] = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "complete.path", "params": {"word": word}})
    (HOME / "complete.json").write_text(json.dumps(out, ensure_ascii=False, default=str), encoding="utf-8")
    return 0


def main() -> int:
    from tests.fakes.fake_llm_provider import FakeLLMServer, Text, write_hermes_home

    prompts = (
        "My script says @errno:ECONNREFUSED and the Mac build said errno @errno:61.",
        'Python printed @errno:"[Errno 8] nodename nor servname provided, or not known" and Node gave @errno:-4058',
        "What is @errno:WinError:32, and @errno:banana?",
    )
    with FakeLLMServer([Text(ANSWER) for _ in prompts]) as srv:
        write_hermes_home(HOME, srv.base_url, extra_config="plugins:\n  enabled: [errno-ref]\n")
        shutil.copytree(REPO / "errno-ref", HOME / "plugins" / "errno-ref")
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

    # A name, and a bare number whose sentence "." stays out of the value.
    assert "ECONNREFUSED: Connection refused\n  number    111 on Linux, 61 on macOS, 10061 in Python on Windows" in first
    assert '  Node.js   code "ECONNREFUSED"; errno -111 on Linux, -61 on macOS, -4078 on Windows' in first
    assert "Errno 61\n  Linux     ENODATA: No data available\n  macOS     ECONNREFUSED: Connection refused" in first
    assert "plugin expansion error" not in first
    # A pasted lookup error puts the lookup first; a Node.js number on Windows.
    assert "Errno 8\n" in second
    assert second.index("\n\nEAI_NONAME: ") < second.index("\n\nENOEXEC: ")
    assert "Errno -4058\n  Node.js   ENOENT on Windows (libuv's number)" in second
    assert "plugin expansion error" not in second
    # A Windows error written as one word, and a value that is none.
    assert "WinError 32: ERROR_SHARING_VIOLATION" in third
    assert "  Python    PermissionError, with errno 13 (EACCES) and winerror 32" in third
    assert ("@errno:banana?: plugin expansion error: 'banana' holds no errno, error name or Windows error; try @errno:ECONNREFUSED, @errno:111 or @errno:WinError:32") in third

    run = subprocess.run([sys.executable, __file__, "child"], env=_env(), capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=300)
    assert run.returncode == 0, run.stderr[-4000:]
    replies = json.loads((HOME / "complete.json").read_text(encoding="utf-8-sig"))
    for word, reply in replies.items():
        items = reply["result"]["items"]
        print(word, "->", [(i["text"], i.get("display"), i.get("meta")) for i in items])
    preview = replies["@errno:ECONNREFUSED"]["result"]["items"]
    assert [(i["text"], i["display"]) for i in preview] == [
        ("@errno:ECONNREFUSED", "ECONNREFUSED = Connection refused (111 Linux, 61 macOS, 10061 Windows)")], preview
    examples = replies["@errno:"]["result"]["items"]
    assert [i["text"] for i in examples] == ["@errno:ECONNREFUSED", "@errno:111", "@errno:WinError:32"], examples
    node = replies["@errno:-4058"]["result"]["items"]
    assert [i["display"] for i in node] == ["-4058 = ENOENT in Node.js on Windows"], node
    assert replies["@errno:banana"]["result"]["items"] == []
    print("E2E OK")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(child())
    code = main()
    shutil.rmtree(HOME, ignore_errors=True)
    sys.exit(code)
