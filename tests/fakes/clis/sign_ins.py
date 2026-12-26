"""`--scene tests.fakes.clis.sign_ins`: the sessions of Claude Code's usual account, Codex and Pi, whose sign-ins run in
the pane until somebody leaves them: each is `cat -v`, so that a key that reaches it is seen. Pi's is its whole screen, as
its file says it. An account of Claude Code's called «mine» that is added has nobody signed in to it, and
Ctrl+C ends its sign-in, as a real one's."""
from ade.model.account import OUT, AccountView                               # nobody
from ade.model.command_line import CommandLine                               # a program alone
from ade.model.source import LOGIN, Check, Verdict                           # what a check says then
from ade.usecases.held_accounts import HeldAccounts                          # who makes the described CLIs' accounts
from tests.fakes.app import CatPty                                          # `cat -v`
from tests.fakes.clis.five_accounts import CODEX, HOME, PI, USUAL, having    # the rows, the accounts

NOBODY = Check(Verdict("claude-not-logged-in", "Claude Code (mine) is not signed in", "nobody", ("made-up",), sign_in=True,
                       lacks=LOGIN))                                         # until somebody signs in


ENDS = "ends at ctrl+c"                                                      # the last word of the new one's line


class SignInPty(CatPty):
    """The fake app's pty; the new account's sign-in has the terminal's own Ctrl+C."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """`cat -v` with the keys as the terminal has them, for that line alone."""
        if argv[-1] == ENDS:
            self.CAT = ("sh", "-c", "stty -echo && printf 'made-up sign-in' && exec cat -v")
        await super().open(argv, cwd, env, cols, rows)                       # the real adapter does the rest


def prepare(adapters, root) -> None:
    """Three accounts; what a fourth one is once it is added."""
    having((USUAL, CODEX, PI), usual="", clis=("codex", "pi"))(adapters, root)
    made = HeldAccounts.source                                               # as `five_accounts` makes one

    def source(self, added, beside):
        """Pi's sign-in: its program with nothing after it."""
        one = made(self, added, beside)
        if added.id == PI:
            one.login_line = lambda: CommandLine(("pi",), HOME)
        return one
    HeldAccounts.source = source

    def nobody(one) -> None:
        """The account, just added."""
        one.signed_in, one.checked = AccountView(OUT, None, None, None), NOBODY
        one.login_line = lambda: CommandLine(("made-up", "login", ENDS), HOME)
    adapters.accounts.scripts["mine"] = nobody
    adapters.new_pty = lambda: SignInPty(root)
