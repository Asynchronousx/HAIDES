"""A `first_offer.json` in memory: whether the first start's offer stands. Made with no word it is that of somebody who
updates, so that no test is offered anything it did not ask for."""
from __future__ import annotations

from ade.adapters.first_offer_file import FirstOfferFile                     # the adapter it stands for
from ade.model.first_offer import OVER                                       # never offered


class FakeFirstOfferFile:
    """`offer` is what a read gives; `writes` every word written, in order."""
    ADAPTER = FirstOfferFile                                                 # checked against it

    def __init__(self, offer: str = OVER):
        """`new`: a first start; `open`, `over`: as a last run left it."""
        self.offer = offer                                                   # the file's word
        self.writes: list[str] = []                                          # every write, in order
        self.refuses = False                                                 # the disk refuses, when the test says so

    async def read(self) -> str:
        """The word, or `OSError` when the disk refuses."""
        if self.refuses:                                                     # as the test says
            raise PermissionError(13, "made up")                             # as the system raises
        return self.offer                                                    # as kept

    async def write(self, offer: str) -> None:
        """Keep it, or `OSError` when the disk refuses."""
        if self.refuses:                                                     # full, or read only
            raise OSError(28, "made up")                                     # as the system raises
        self.offer = offer                                                   # the file, whole
        self.writes.append(offer)                                            # recorded
