"""Given after `unready_accounts`: Antigravity's own login, run in the pane, ends at the first byte typed into it. The
first one is left with nobody signed in, the second one signs its person in, and every check from then on says so."""
from pathlib import Path

from ade.model.source import Check                                           # what a check says
from ade.usecases.held_accounts import HeldAccounts                          # who makes the described CLIs' accounts
from tests.fakes.app import CatPty                                           # `cat -v`, and the launch that ends
from tests.fakes.clis.five_accounts import AGY                               # whose login it is
from tests.fakes.scenes.account_switch import ENDS                           # one byte, and it ends

LOGIN = ("made-up", "login")                                                 # its line, as the fake source gives it


class LoginPty(CatPty):
    """The fake composition's pty, whose login line ends at the first byte typed."""

    def __init__(self, root: Path, logins: list, made: dict):
        """Nothing runs until `open`; `logins` counts those opened, `made` holds the account."""
        super().__init__(root)                                               # the fake composition's pty
        self._logins, self._made = logins, made

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """A login's line ends; from the second one on its account is signed in."""
        if tuple(argv) == LOGIN:
            self.CAT = ENDS                                                  # this pty's stand-in alone
            self._logins.append(argv)                                        # one more
            if len(self._logins) > 1:                                        # this one is answered
                self._made[AGY].checked = Check()                            # nothing is wrong any more
        await super().open(argv, cwd, env, cols, rows)                       # the real adapter does the rest


def prepare(adapters, root: Path) -> None:
    """Every pty the one above, over the account as it was made."""
    logins, made, make = [], {}, HeldAccounts.source                         # as the scene before makes one

    def source(self, added, beside):
        """The account, kept for its login."""
        made[added.id] = make(self, added, beside)
        return made[added.id]
    HeldAccounts.source = source
    adapters.new_pty = lambda: LoginPty(root, logins, made)
