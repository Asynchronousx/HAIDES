"""`--scene tests.fakes.clis.nothing_listed`: Claude Code and Codex are there and no session of either is listed, so that
New session opens with no folder to begin with. Codex was started before, in `~/site`. Given alone."""
from pathlib import Path                                                     # the app's folder

from ade.model.record import Record                                          # what the app kept: nothing
from ade.usecases.held_accounts import HeldAccounts                          # makes a described CLI's accounts
from tests.fakes.clis import used_before                                     # the one start there was
from tests.fakes.clis.five_accounts import CODEX, HOME, USUAL, having        # the accounts and their programs


def prepare(adapters, root: Path) -> None:
    """Two CLIs, no row, two folders that are there."""
    having((USUAL, CODEX))(adapters, root)
    adapters.cli.entries = []
    for whose in (USUAL, CODEX):
        adapters.record.of(whose).record = Record(None, {})
    made = HeldAccounts.source                                               # as `five_accounts` makes one

    def source(self, added, beside):
        """The account, whose list is empty."""
        one = made(self, added, beside)
        one.rows = ()
        return one
    HeldAccounts.source = source
    used_before.prepare(adapters, root)
    adapters.fs.add_dir(f"{HOME}/site"), adapters.fs.add_dir(f"{HOME}/notes")
