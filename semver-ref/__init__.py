"""semver-ref: ``@semver:`` references that explain semantic versions and npm ranges.

``@semver:1.4.0-beta.2`` reads one version; ``@semver:"^0.2.3"`` spells out a range;
``@semver:"1.3.0 1.9.9-beta 2.0.0 ^1.2.0"`` says which of the versions the range allows and why;
``@semver:"1.0.0-rc.1 1.0.0 1.0.0-beta.11"`` sorts versions. The answers follow npm's semver
package. Nothing is fetched. In the TUI and the desktop app, ``@semver:`` followed by a value
previews it as a suggestion.
"""

from __future__ import annotations

from . import versions

PREFIX = "semver"
DESCRIPTION = "Explain a version or an npm range: what ^ and ~ allow, which versions match, how they sort"


def make_provider():
    """A ContextReferenceProvider for ``@semver:``, built against Hermes's own base class."""
    from agent.context_references import ContextCompletionItem, ContextReferenceProvider

    class SemverReferenceProvider(ContextReferenceProvider):
        prefix = PREFIX
        description = DESCRIPTION

        async def autocomplete(self, query: str, *, limit: int = 10) -> list:
            return [ContextCompletionItem(text=text, display=display, meta=meta)
                    for text, display, meta in versions.preview(query)[:limit]]

        async def expand(self, target: str) -> str:
            return versions.expand(target)

    return SemverReferenceProvider()


def register(ctx) -> None:
    ctx.register_context_reference(make_provider())
