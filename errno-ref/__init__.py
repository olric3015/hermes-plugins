"""errno-ref: ``@errno:`` references that explain a system error number.

``@errno:ECONNREFUSED``, ``@errno:111``, ``@errno:"WinError 32"``, ``@errno:-4058`` or
``@errno:FileNotFoundError`` puts what the error means into the message: its text, its number on
Linux, macOS and Windows (they differ above 34), the Python exception and Node.js code it becomes,
and its usual causes. Host name lookup errors (socket.gaierror, Node's ENOTFOUND) are covered too.
Nothing runs and nothing is read.
In the TUI and the desktop app, ``@errno:`` followed by a value previews it as a suggestion.
"""

from __future__ import annotations

from . import errnos

PREFIX = "errno"
DESCRIPTION = "Explain an errno, a Windows error or a Node.js error code: what failed and why"


def make_provider():
    """A ContextReferenceProvider for ``@errno:``, built against Hermes's own base class."""
    from agent.context_references import ContextCompletionItem, ContextReferenceProvider

    class ErrnoReferenceProvider(ContextReferenceProvider):
        prefix = PREFIX
        description = DESCRIPTION

        async def autocomplete(self, query: str, *, limit: int = 10) -> list:
            return [ContextCompletionItem(text=text, display=display, meta=meta)
                    for text, display, meta in errnos.preview(query)[:limit]]

        async def expand(self, target: str) -> str:
            return errnos.expand(target)

    return ErrnoReferenceProvider()


def register(ctx) -> None:
    ctx.register_context_reference(make_provider())
