"""Given after `one_account`: the first login of the account «spare», run in the pane, ends at the first byte typed into
it with its person signed in: its check has nothing against it any more, and its CLI says who."""
from pathlib import Path

from ade.model.source import Check                                           # what a check says
from tests.fakes.accounts import SIGNED_IN                                   # a login that is there
from tests.fakes.app import CatPty                                           # `cat -v`, and the launch that ends
from tests.fakes.clis.one_account import SPARE                               # whose login it is
from tests.fakes.scenes.account_switch import ENDS                           # one byte, and it ends
from tests.fakes.source import CLI, HOME                                     # the made-up program; its folder


class LoginPty(CatPty):
    """The fake composition's pty, whose login line ends at the first byte typed."""

    def __init__(self, root: Path, made: dict):
        """Nothing runs until `open`; `made` holds the account."""
        super().__init__(root)                                               # the fake composition's pty
        self._made, self._its = made, False                                  # whether its login runs in it

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """That login's line gets the stand-in that ends; any other is opened as the fake composition does."""
        if tuple(argv) == (CLI, "login", SPARE):
            self.CAT, self._its = ENDS, True                                 # this pty alone
        await super().open(argv, cwd, env, cols, rows)                       # the real adapter does the rest

    def feed_pty(self, data: bytes) -> None:
        """What is typed; the first byte signs its person in, unless it is Esc or Ctrl+C."""
        if self._its and data not in (b"\x1b", b"\x03"):
            one = self._made[SPARE]
            one.checked, one.signed_in, self._its = Check(), SIGNED_IN, False
        super().feed_pty(data)                                               # and the line ends


def prepare(adapters, root: Path) -> None:
    """Every pty the one above, over the account as the scene before makes it."""
    made, before = {}, adapters.accounts.scripts[SPARE]

    def spare(one) -> None:
        """The account, just added: nobody in it, its login line told apart by its last word."""
        before(one)
        made[SPARE] = one
        one.login_line = lambda: one._line(HOME, "login", SPARE)
    adapters.accounts.scripts[SPARE] = spare
    adapters.new_pty = lambda: LoginPty(root, made)
