"""mojibake-ref: ``@mojibake:`` references that repair text read with the wrong code page.

``@mojibake:"GÃ¼zel bir gÃ¼n"`` puts the repaired text (``Güzel bir gün``) into the message, with
the code page it was read as (Windows-1252, Windows-1254, a Windows console code page ...), each
sequence that changed and its bytes, and the usual causes. Text read wrongly twice is repaired too.
Nothing runs and nothing is read.
In the TUI and the desktop app, ``@mojibake:`` followed by text previews the repair as a suggestion.
"""

from __future__ import annotations

from . import repair

PREFIX = "mojibake"
DESCRIPTION = "Repair mojibake such as GÃ¼zel or itâ€™s and say which code page garbled it"


def make_provider():
    """A ContextReferenceProvider for ``@mojibake:``, built against Hermes's own base class."""
    from agent.context_references import ContextCompletionItem, ContextReferenceProvider

    class MojibakeReferenceProvider(ContextReferenceProvider):
        prefix = PREFIX
        description = DESCRIPTION

        async def autocomplete(self, query: str, *, limit: int = 10) -> list:
            return [ContextCompletionItem(text=text, display=display, meta=meta)
                    for text, display, meta in repair.preview(query)[:limit]]

        async def expand(self, target: str) -> str:
            return repair.expand(target)

    return MojibakeReferenceProvider()


def register(ctx) -> None:
    ctx.register_context_reference(make_provider())
