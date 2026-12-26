"""The scene `account_switch` (`--scene shell --scene account_switch`): the window's account before and after a
login. `auth status` answers signed out at every read until the login's line (`… auth login`, run in the pane) has
opened in a pty, and signed in with a made-up address at every read from then on, however many reads the page makes
(after its first frame, at each opening of the menu, after each login); the start's check, told «signed out» by
another scene, reads signed in then too. The login's pty is a stand-in that ends at the
first byte typed into it (a test types ctrl+d), as a login ends once the person has answered it; every other line
keeps the fake composition's stand-in. No `claude` and no shell of the person is run; every value is made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.app import CatPty                                           # `cat -v`, and the launch that ends

AFTER = "other-made-up@example.org"                                          # the account signed in by the login
OUT = {"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"}  # before it: signed out
ENDS = ("sh", "-c", "stty raw -echo && printf 'made-up login prompt\\r\\n' && head -c 1 > /dev/null")  # one byte


def answer(email: str) -> dict:
    """`auth status`'s object for a session signed in with `email`."""
    return {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty", "email": email}


class LoginPty(CatPty):
    """The fake composition's pty, whose login line ends at the first byte typed and signs the account in."""

    def __init__(self, root: Path, cli):
        """Nothing runs until `open`; `cli` is the fake `claude` whose answer the login changes."""
        super().__init__(root)                                               # the fake composition's pty
        self._cli = cli                                                      # its `auth status` answer

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """The login's line gets the stand-in that ends, and every read from now on says signed in; any other line is
        opened as the fake composition opens it."""
        if tuple(argv[1:]) == ("auth", "login"):                             # the account's login
            self.CAT = ENDS                                                  # this pty's stand-in alone
            self._cli.outcomes["auth_status"] = answer(AFTER)                # signed in from now on, at every read
            self._cli.outcomes["login"] = True                               # and to the start's check
        await super().open(argv, cwd, env, cols, rows)                       # the real adapter does the rest


def prepare(adapters, root: Path) -> None:
    """Signed out at every read until a login opens; every pty the one above."""
    adapters.cli.outcomes["auth_status"] = dict(OUT)                         # an object, not a list: it stays
    adapters.new_pty = lambda: LoginPty(root, adapters.cli)                  # the login ends at its first byte
