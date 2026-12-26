"""`--scene tests.fakes.clis.forty_rows`: the thirty sessions of `five_accounts`, and ten more of the usual account, so
that the list is longer than any window of the checks. Every name is made up."""
from pathlib import Path                                                     # the app's folder

from tests.fakes.clis import five_accounts                                   # the thirty, their accounts, their files

MORE = 10                                                                    # forty in all


def prepare(adapters, root: Path) -> None:
    """The thirty, then ten at rest that started before them."""
    five_accounts.prepare(adapters, root)                                    # the accounts and their rows
    adapters.cli.entries += [five_accounts.entry(100 + n, f"an older task, number {n}", "guide", five_accounts.DONE, {})
                             for n in range(1, MORE + 1)]                    # under all the others
