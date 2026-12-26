"""`--scene tests.fakes.clis.sign_in_fails`, after `sign_ins`: Codex's sign-in ends by itself at once with an error, in the
shape in which OpenCode's choice of a sign-in does where it holds none: the reason, «Failed» under it, status 1."""
from ade.model.command_line import CommandLine                               # its sign-in's own line
from ade.usecases.held_accounts import HeldAccounts                          # who makes the described CLIs' accounts
from tests.fakes.clis.five_accounts import CODEX, HOME                       # the account, its folder
from tests.fakes.clis.sign_ins import SignInPty                              # every other one is as there

WHY = "The code has expired"                                                 # what it says
LINE = ("made-up", "login", "that fails")                                    # no other line's
FAILS = ("sh", "-c", f"printf '\\342\\226\\240  {WHY}\\r\\n\\342\\224\\202\\r\\n\\342\\224\\224  Failed\\r\\n'; exit 1")


class FailsPty(SignInPty):
    """The pty of that scene, but for this sign-in."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """That one gets the program that fails."""
        if tuple(argv) == LINE:
            self.CAT = FAILS
        await super().open(argv, cwd, env, cols, rows)


def prepare(adapters, root) -> None:
    """The pty, and Codex's line."""
    made = HeldAccounts.source                                               # as `sign_ins` makes one

    def source(self, added, beside):
        """Its account, with that line."""
        one = made(self, added, beside)
        if added.id == CODEX:
            one.login_line = lambda: CommandLine(LINE, HOME)
        return one
    HeldAccounts.source = source
    adapters.new_pty = lambda: FailsPty(root)
