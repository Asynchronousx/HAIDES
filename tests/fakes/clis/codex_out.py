"""`--scene tests.fakes.clis.codex_out`: `five_accounts` where Codex says that nobody is signed in, as it does for a
person who gave it a key of their own. Its own login, run in the pane, ends at the first byte typed, with nobody signed
in; a session's start ends at once, so that the pane is free again."""
from pathlib import Path

from ade.model.account import OUT, AccountView                               # who an account is signed in as
from ade.model.held.words import signed_out                                  # what the window says of it
from ade.model.source import Check                                           # what a check says
from ade.usecases.held_accounts import HeldAccounts                          # who makes the described CLIs' accounts
from tests.fakes.clis import five_accounts as five                           # the rows, the accounts
from tests.fakes.clis.second_login import LoginPty                           # a login that ends


class EndingPty(LoginPty):
    """The login's pty, whose line that starts a session prints and ends, as Claude Code's does."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """The stand-in for each of the two; any other line stays open."""
        if "start" in argv:                                                  # the fake source's
            self.CAT = self.LAUNCH                                           # this pty's alone
        await super().open(argv, cwd, env, cols, rows)


def prepare(adapters, root: Path) -> None:
    """The five, one of them signed out."""
    five.prepare(adapters, root)
    made = HeldAccounts.source                                               # as `five_accounts` makes one

    def source(self, added, beside):
        """The account, with what its check says."""
        one = made(self, added, beside)
        if added.id == five.CODEX:                                           # its CLI says it too
            one.checked = Check(signed_out(self._described, self._described.label))
            one.signed_in = AccountView(OUT, None, None, None)
        return one
    HeldAccounts.source = source
    adapters.new_pty = lambda: EndingPty(root, [], {})                       # each login is a first one: left
