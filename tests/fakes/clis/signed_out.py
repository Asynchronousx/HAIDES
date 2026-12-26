"""`--scene tests.fakes.clis.signed_out`: `five_accounts` where two of them are signed out, each with sessions in the
list: Claude Code's second one, and Codex."""
from ade.model.account import OUT, AccountView                               # who an account is signed in as
from ade.model.source import LOGIN, Check, Verdict                           # what a check says
from ade.usecases.held_accounts import HeldAccounts                          # who makes the described CLIs' accounts
from tests.fakes.clis import five_accounts as five                           # the rows, the accounts

CODEX = Check(Verdict("login", "Codex is not signed in. To sign in: codex login", "Codex is not signed in",
                      ("Sign in to it.", "codex login"), sign_in=True, lacks=LOGIN))  # as `model.held.words` says it
WORK = Check(Verdict("claude-not-logged-in", "Claude Code (work) is not signed in. To sign in: claude auth login",
                     "Claude Code is not signed in", ("Sign in to it.", "claude auth login"), sign_in=True, lacks=LOGIN))


def out(one, check):
    """The account `one`, with nobody signed in to it."""
    one.checked, one.signed_in = check, AccountView(OUT, None, None, None)
    return one


def prepare(adapters, root) -> None:
    """The five, two of them signed out."""
    five.prepare(adapters, root)
    made, second = HeldAccounts.source, adapters.accounts.scripts.get("work")  # as `five_accounts` makes one

    def source(self, added, beside):
        """The account, with what its check says."""
        one = made(self, added, beside)
        return out(one, CODEX) if added.id == five.CODEX else one

    def work(one):
        """Claude Code's second one: its rows, and nobody in it."""
        if second is not None:
            second(one)
        out(one, WORK)
    HeldAccounts.source = source
    adapters.accounts.scripts["work"] = work
