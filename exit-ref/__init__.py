"""exit-ref: ``@exit:`` references that explain a process exit code.

``@exit:137``, ``@exit:0xC0000005``, ``@exit:-9`` or ``@exit:SIGSEGV`` puts what the code means into the
message: the signal behind a 128+N status and its usual causes, the conventions shells, Python, git,
curl, pytest, GNU timeout and Docker give to small codes, BSD sysexits.h names, and the Windows status
behind a large code such as an access violation. Nothing runs and nothing is read.
In the TUI and the desktop app, ``@exit:`` followed by a code previews it as a suggestion.
"""

from __future__ import annotations

from . import codes

PREFIX = "exit"
DESCRIPTION = "Explain an exit code, a signal or a Windows status: what ended the process and why"


def make_provider():
    """A ContextReferenceProvider for ``@exit:``, built against Hermes's own base class."""
    from agent.context_references import ContextCompletionItem, ContextReferenceProvider

    class ExitReferenceProvider(ContextReferenceProvider):
        prefix = PREFIX
        description = DESCRIPTION

        async def autocomplete(self, query: str, *, limit: int = 10) -> list:
            return [ContextCompletionItem(text=text, display=display, meta=meta)
                    for text, display, meta in codes.preview(query)[:limit]]

        async def expand(self, target: str) -> str:
            return codes.expand(target)

    return ExitReferenceProvider()


def register(ctx) -> None:
    ctx.register_context_reference(make_provider())
