"""`--scene tests.fakes.clis.one_account`: `five_accounts` with Claude Code's usual account alone, and the programs of
the other CLIs on the computer: each can be added. A second account of Claude Code called «spare» starts signed out."""
from ade.model.account import OUT, AccountView                               # who an account is signed in as
from ade.model.claude.supported import signed_out                            # what its check says then
from ade.model.source import Check                                           # as a source answers
from tests.fakes.clis.five_accounts import USUAL, having                     # the rows, the accounts

SPARE = "spare"                                                              # the account that a login is wanted for


def prepare(adapters, root) -> None:
    """The one account, and what a new one answers."""
    def out(source) -> None:
        """Nobody is signed in to it yet: its login, once ended, changes that."""
        source.checked = Check(signed_out(SPARE, "/home/user/.claude-spare"))
        source.signed_in = AccountView(OUT, None, None, None)
    having((USUAL,), usual="")(adapters, root)
    adapters.accounts.scripts[SPARE] = out                                   # before anything of it is read
