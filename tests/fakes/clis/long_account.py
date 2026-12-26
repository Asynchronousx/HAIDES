"""`--scene tests.fakes.clis.long_account`: two accounts of Claude Code, the second with a long name, and Codex."""
from dataclasses import replace                                              # the same account, called otherwise
from pathlib import Path                                                     # the app's folder

from tests.fakes.clis.five_accounts import CODEX, USUAL, WORK, having        # the rows, the accounts

LONG = "the shared one of the shop"                                          # what the person called it


def prepare(adapters, root: Path) -> None:
    """The scene of those three, the second renamed."""
    having((USUAL, WORK, CODEX))(adapters, root)
    adapters.added.sources = tuple(replace(one, label=LONG) if one.id == WORK else one for one in adapters.added.sources)
    adapters.accounts.scripts[LONG] = adapters.accounts.scripts["work"]       # the same rows under that name
