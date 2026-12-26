"""The scene `first_start` (`--scene first_start`): nothing of the app's was kept before this start, and every listed
session runs outside it: the scene `elsewhere`'s three, two of them in plain terminals. The offer to bring them in stands
in the bar (`usecases/first_offer`).
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.first_offer import NEW                                        # a first start
from tests.fakes.first_offer_file import FakeFirstOfferFile                  # `first_offer.json` in memory
from tests.fakes.own import all_but                                          # the fakes' claim policy
from tests.fakes.scenes.elsewhere import STRANGERS                           # the three


def prepare(adapters, root: Path) -> None:
    """The three alone, none of them the app's; the list read every second."""
    for entry in STRANGERS:                                                  # each one's folder exists
        adapters.fs.add_dir(entry["cwd"])                                    # on the fake disk
    adapters.cli.entries = list(STRANGERS)                                   # nothing else is listed
    adapters.claim = all_but(entry.get("id") or entry["sessionId"] for entry in STRANGERS)  # not the app's own
    adapters.first = FakeFirstOfferFile(NEW)                                 # nothing kept yet
    adapters.store.settings = {"poll_visible_s": 1.0}                        # seen soon
