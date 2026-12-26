"""`--scene tests.fakes.clis.drawn_mine`: `drawn_accounts` with one session under «mine», so that «mine» has its heading under
«Sessions» by CLI and can be folded, as the owner's live layout has it. Only the owner's case (tests/e2e/test_foot_line.py)
loads it; the other scenes stay as they are. Load after `whole`, as `drawn_accounts`."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.claude.entry import row_from_entry                            # a row, as the CLI lists it
from ade.model.source import own_row                                         # the row of its own account
from tests.fakes.clis import drawn_accounts as drawn                         # the accounts, as the picture has them
from tests.fakes.clis.five_accounts import HOME, entry                       # the fake home; an entry as the CLI lists it

N, NAME, FOLDER, STATE = 0x3a0, "tidy the monthly export", "books", ("done", "idle")  # the session: number, name, folder, state
base = drawn.scene((drawn.claude("mine"), *drawn.FIRST), ("codex", "opencode", "agy"),
                   (drawn.five.USUAL, "codex", "opencode", "agy"))           # drawn_accounts, unchanged


def prepare(adapters, root: Path) -> None:
    """`drawn_accounts`, and one session of «mine» listed while it is signed in."""
    base(adapters, root)                                                     # the accounts, the rows, the scripts
    adapters.fs.add_dir(f"{HOME}/{FOLDER}")                                  # its folder exists
    signed = adapters.accounts.scripts["mine"]                               # «mine» as drawn_accounts has it
    row = own_row(row_from_entry(entry(N, NAME, FOLDER, STATE, {})))         # the session, as its account lists it

    def script(source) -> None:
        """Signed in and moving, as before; and the one session of this account."""
        signed(source)                                                       # as drawn_accounts
        source.rows = (row,)                                                 # its heading now has a row

    adapters.accounts.scripts["mine"] = script
