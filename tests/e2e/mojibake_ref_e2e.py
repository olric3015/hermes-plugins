"""End-to-end check of mojibake-ref against a real Hermes checkout (not collected by pytest).

    PYTHONPATH=<hermes checkout> <hermes venv python> tests/e2e/mojibake_ref_e2e.py

Installs the plugin into a throwaway HERMES_HOME and runs real one-shot `hermes chat` turns
against a loopback provider, then reads the request Hermes sent to the model: the `@mojibake:`
references must have been expanded in place. A child process then asks the TUI gateway's own
`complete.path` handler for `@mojibake:` suggestions. Nothing leaves 127.0.0.1.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
HOME = Path(os.environ.get("MOJIBAKE_E2E_HOME") or tempfile.mkdtemp(prefix="mojibake-ref-e2e-"))
ANSWER = "ANSWER-m0j all done"


def garble(text: str, codec: str) -> str:
    """``text`` written as UTF-8 and read as ``codec``."""
    return text.encode("utf-8").decode(codec)


CSV = garble("Güzel bir gün, İstanbul", "cp1252")
QUOTE = garble("it’s", "cp1252")
TWICE = garble(garble("über", "cp1252"), "cp1252")
CONSOLE = garble("Türkçe", "cp857")


def _env() -> dict:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("OPENAI", "ANTHROPIC", "OPENROUTER", "GIT_"))}
    env.update(HERMES_HOME=str(HOME), HERMES_DISABLE_LAZY_INSTALLS="1", PYTHONUTF8="1",
               PYTHONIOENCODING="utf-8", MOJIBAKE_E2E_HOME=str(HOME))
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
    """Ask the TUI gateway for @mojibake: suggestions (its import moves stdout, so write a file)."""
    from hermes_cli.plugins import discover_plugins
    from tui_gateway import server

    discover_plugins(force=True)
    out = {}
    for word in (f"@mojibake:{QUOTE}", "@mojibake:", "@mojibake:plain"):
        out[word] = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "complete.path", "params": {"word": word}})
    (HOME / "complete.json").write_text(json.dumps(out, ensure_ascii=False, default=str), encoding="utf-8")
    return 0


def main() -> int:
    from tests.fakes.fake_llm_provider import FakeLLMServer, Text, write_hermes_home

    prompts = (
        f'Excel shows @mojibake:"{CSV}" for my CSV.',
        f"The page says @mojibake:{QUOTE}. And the log has @mojibake:{TWICE}",
        f'The console printed @mojibake:"{CONSOLE}" but this is fine: @mojibake:plain',
    )
    with FakeLLMServer([Text(ANSWER) for _ in prompts]) as srv:
        write_hermes_home(HOME, srv.base_url, extra_config="plugins:\n  enabled: [mojibake-ref]\n")
        shutil.copytree(REPO / "mojibake-ref", HOME / "plugins" / "mojibake-ref")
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
        assert "plugin expansion error" not in text

    # A quoted value with spaces, garbled as Windows-1252 (and read the same way as Windows-1254).
    assert "Mojibake repaired: 3 sequences in 1 layer.\n\nRepaired text:\nGüzel bir gün, İstanbul\n" in first
    assert "Cause: written as UTF-8, read as Windows-1252 / ISO-8859-1 (Western European). Also fits: " \
           "Windows-1254 (Turkish)." in first
    assert f"  {garble('ü', 'cp1252')} -> ü  (bytes C3 BC, U+00FC LATIN SMALL LETTER U WITH DIAERESIS), 2 times" \
        in first
    # An unquoted value whose sentence "." stays out, and a value garbled twice.
    assert "Repaired text:\nit’s\n" in second
    assert "Mojibake repaired: 3 sequences in 2 layers.\n\nRepaired text:\nüber\n" in second
    assert "Layer 2, the first wrong reading: written as UTF-8, read as Windows-1252" in second
    # A Turkish console reading, and plain text left alone.
    assert "Repaired text:\nTürkçe\n" in third
    assert "read as code page 857 (the Turkish Windows console)" in third
    assert "No mojibake found: no part of the text reads as UTF-8 shown in another code page.\n" \
           "Text (5 characters): plain" in third

    run = subprocess.run([sys.executable, __file__, "child"], env=_env(), capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=300)
    assert run.returncode == 0, run.stderr[-4000:]
    replies = json.loads((HOME / "complete.json").read_text(encoding="utf-8-sig"))
    for word, reply in replies.items():
        items = reply["result"]["items"]
        print(word, "->", [(i["text"], i.get("display"), i.get("meta")) for i in items])
    preview = replies[f"@mojibake:{QUOTE}"]["result"]["items"]
    assert [(i["text"], i["display"]) for i in preview] == [
        (f"@mojibake:{QUOTE}", f"{QUOTE} -> it’s (Windows-1252 / ISO-8859-1)")], preview
    examples = replies["@mojibake:"]["result"]["items"]
    assert len(examples) == 3 and all(i["text"].startswith('@mojibake:"') for i in examples), examples
    assert replies["@mojibake:plain"]["result"]["items"] == []
    print("E2E OK")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        sys.exit(child())
    code = main()
    shutil.rmtree(HOME, ignore_errors=True)
    sys.exit(code)
