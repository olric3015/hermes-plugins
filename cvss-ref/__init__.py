"""cvss-ref: ``@cvss:`` references that explain a CVSS vector or score.

``@cvss:CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H`` puts the score, the severity and the meaning of
each metric into the message, worked out by the formulas of the CVSS version it names. A score written
in front of the vector is checked, and metrics written after it show what they would change.
In the TUI and the desktop app, ``@cvss:`` followed by a vector previews its score as a suggestion.
"""

from __future__ import annotations

from . import vectors

PREFIX = "cvss"
DESCRIPTION = "Explain a CVSS vector: its score, severity and what each metric means"


def make_provider():
    """A ContextReferenceProvider for ``@cvss:``, built against Hermes's own base class."""
    from agent.context_references import ContextCompletionItem, ContextReferenceProvider

    class CvssReferenceProvider(ContextReferenceProvider):
        prefix = PREFIX
        description = DESCRIPTION

        async def autocomplete(self, query: str, *, limit: int = 10) -> list:
            return [ContextCompletionItem(text=text, display=display, meta=meta)
                    for text, display, meta in vectors.preview(query)[:limit]]

        async def expand(self, target: str) -> str:
            return vectors.expand(target)

    return CvssReferenceProvider()


def register(ctx) -> None:
    ctx.register_context_reference(make_provider())
