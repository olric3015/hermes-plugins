"""float-ref: ``@float:`` references that show what a floating-point number really stores.

``@float:0.1``, ``@float:9007199254740993`` or ``@float:"0.1 + 0.2 == 0.3"`` puts the exact stored
value into the message: the rounding error, how Python and JavaScript print it, its bits, the numbers
next to it, what float32, float16 and bfloat16 make of it, and how a small calculation comes out.
Nothing runs and nothing is read.
In the TUI and the desktop app, ``@float:`` followed by a number previews it as a suggestion.
"""

from __future__ import annotations

from . import floats

PREFIX = "float"
DESCRIPTION = "Show what a floating-point number or a small calculation really stores"


def make_provider():
    """A ContextReferenceProvider for ``@float:``, built against Hermes's own base class."""
    from agent.context_references import ContextCompletionItem, ContextReferenceProvider

    class FloatReferenceProvider(ContextReferenceProvider):
        prefix = PREFIX
        description = DESCRIPTION

        async def autocomplete(self, query: str, *, limit: int = 10) -> list:
            return [ContextCompletionItem(text=text, display=display, meta=meta)
                    for text, display, meta in floats.preview(query)[:limit]]

        async def expand(self, target: str) -> str:
            return floats.expand(target)

    return FloatReferenceProvider()


def register(ctx) -> None:
    ctx.register_context_reference(make_provider())
