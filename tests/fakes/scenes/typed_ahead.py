"""The scene `typed_ahead` (`--scene typed_ahead`): the scene `keys_back`, whose terminals say nothing for a while and
then give back what reaches them, with two sessions more that ask something as they are opened.

- `ASKS` waits for an approval: words typed too early could answer it.
- `FRESH` has never had a turn: its CLI may ask first whether the folder is trusted.

Every name is made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes import keys_back                                     # its slow terminals, its two rows
from tests.fakes.scenes.start_choice import FOLDER, started                  # an entry's shape

ASKS, FRESH = "000000ca", "000000cb"                                         # the two more


def prepare(adapters, root: Path) -> None:
    """The other scene, then the two rows."""
    keys_back.prepare(adapters, root)
    more = [{**started(10, FOLDER), "name": "made-up asker", "state": "blocked", "waitingFor": "permission prompt"},
            {**started(11, FOLDER), "name": "made-up fresh", "state": "blocked"}]  # nothing written of it: no prompt yet
    adapters.cli.entries = [*adapters.cli.entries, *more]
