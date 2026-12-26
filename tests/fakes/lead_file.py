"""`lead.json` in memory: what is written is what the next `take` gives, once."""
from __future__ import annotations

from ade.adapters.lead_file import LeadFile                                  # the adapter it stands for


class FakeLeadFile:
    """`kept` is the file's content; None: there is none."""
    ADAPTER = LeadFile                                                       # checked against it

    def __init__(self, kept: tuple[str, float] | None = None):
        """No file, or the one that a last run left."""
        self.kept = kept
        self.stops: tuple[str, ...] = ()                                     # `stopped.json`
        self.any = False                                                     # `lead-any.json`

    def pressed(self) -> bool:
        """Whether the person's press for any session is kept."""
        return self.any

    def keep_press(self, there: bool) -> None:
        """Keep it, or take it away."""
        self.any = there

    async def take(self) -> tuple[str, float] | None:
        """What is kept, which is gone after it."""
        kept, self.kept = self.kept, None
        return kept

    async def write(self, session: str, since: float) -> None:
        """Keep who leads."""
        self.kept = (session, since)

    async def forget(self) -> None:
        """Nobody leads."""
        self.kept = None

    async def stopped(self) -> tuple[str, ...]:
        """The sessions that a person stopped."""
        return self.stops

    async def keep_stopped(self, keys: tuple[str, ...]) -> None:
        """Keep them."""
        self.stops = tuple(keys)
