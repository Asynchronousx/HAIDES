"""Given after `signed_out`: the login of Codex, and that of Claude Code's second account, run in the pane, ends at the
first byte typed into it with its person signed in: its check has nothing against it any more, and its CLI says who."""
from pathlib import Path

from ade.model.source import Check                                           # what a check says
from ade.usecases.held_accounts import HeldAccounts                          # who makes the described CLIs' accounts
from tests.fakes.accounts import SIGNED_IN                                   # a login that is there
from tests.fakes.app import CatPty                                           # `cat -v`, and the launch that ends
from tests.fakes.clis.five_accounts import CODEX, WORK                       # whose logins they are
from tests.fakes.scenes.account_switch import ENDS                           # one byte, and it ends
from tests.fakes.source import CLI, HOME                                     # the made-up program; its folder


class LoginPty(CatPty):
    """The fake composition's pty, whose login lines end at the first byte typed."""

    def __init__(self, root: Path, made: dict):
        """Nothing runs until `open`; `made` holds the accounts, by their ids."""
        super().__init__(root)                                               # the fake composition's pty
        self._made, self._whose = made, None                                 # whose login runs in it

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """A login's line gets the stand-in that ends; any other is opened as the fake composition does."""
        if tuple(argv[:2]) == (CLI, "login") and argv[2:]:                   # one of the two
            self.CAT, self._whose = ENDS, argv[2]                            # this pty alone
        await super().open(argv, cwd, env, cols, rows)                       # the real adapter does the rest

    def feed_pty(self, data: bytes) -> None:
        """What is typed; the first byte into a login signs its person in."""
        if self._whose is not None:                                          # it ends well
            one = self._made[self._whose]
            one.checked, one.signed_in, self._whose = Check(), SIGNED_IN, None
        super().feed_pty(data)                                               # and the line ends


def prepare(adapters, root: Path) -> None:
    """Every pty the one above, over the accounts as the scene before makes them."""
    made, make, second = {}, HeldAccounts.source, adapters.accounts.scripts["work"]

    def kept(one, id: str):
        """The account `one`, with a login line that says whose it is."""
        made[id] = one
        one.login_line = lambda: one._line(HOME, "login", id)                # told apart by its last word
        return one

    def source(self, added, beside):
        """A described CLI's account; Codex's is kept."""
        one = make(self, added, beside)
        return kept(one, CODEX) if added.id == CODEX else one
    HeldAccounts.source = source
    adapters.accounts.scripts["work"] = lambda one: (second(one), kept(one, WORK))
    adapters.new_pty = lambda: LoginPty(root, made)
