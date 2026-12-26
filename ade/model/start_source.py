"""Which account New session starts with in a folder, and whether the person has to say it first. Pure.

First of all the default account, where the person chose one (`chosen`): in every folder, whatever was used there and
whatever the list shows, signed out or not. Only one that left, or whose program is not on this computer, is as none.
Without one, three cases, in this order (`start_source`):

1. the folder was used before: the account of the last start there;
2. it never was, and there is no doubt: the account of the last start anywhere;
3. it never was, and there is one, because a CLI has two accounts, or because the list shows one account alone and that
   is not the one used last: the person says it, with the likely one chosen before they do.

A folder stands here for its whole repository, with every worktree of it and every folder below (`standing`). An account
that is gone, or that cannot be used now, counts as one that was never used: a start there would not work. With no
folder chosen yet it is the likely one, and nobody is asked: the folder may have one of its own.
"""
from __future__ import annotations

from typing import Collection, Sequence                                      # the shapes of what is known

from ade.model.path_form import LINUX, split                                 # a path's last name
from ade.model.source import DEFAULT, Source                                 # the account the app runs on; one account

DOT = ".git"                                                                 # a repository's own directory, in it


def standing(folder: str, common: str | None, host: str = LINUX) -> str:
    """What is kept for `folder`, a path of `host`: for one in a repository the folder that holds the git directory its
    worktrees share (`common`), or that directory itself where it has a name of its own, as a bare one's. In none
    (`common` is None) the folder is itself, and stays the same when a session makes a repository of it."""
    above, name = (folder, DOT) if common is None else split(common, host)   # `/home/u/p`, `.git`
    return above if name == DOT else common                                  # `/home/u/p`, `/home/u/p.git`


def start_source(folder: str | None, used: Sequence[tuple[str, str]], sources: Sequence[Source],
                 usable: Collection[str], narrowed: str | None, chosen: str | None = None) -> tuple[str, bool]:
    """The id of the account a session in `folder` starts on, None while none is chosen, and whether the person is asked
    first. `used`: a folder
    and the id of the account last used there, the last of all at the end. `sources`: the accounts there are;
    `usable`: the ids of those a start works on now. `narrowed`: the id of the one the list shows alone; None: it shows
    all of them. With none ever used, the last one is the account the app runs on. `chosen`: the id of the default
    account; None: there is none, or its program is not here."""
    if chosen is not None and any(source.id == chosen for source in sources):  # the person said it once for all
        return chosen, False                                                 # a sign-in may come first
    here = dict(used).get(folder)                                            # the one of this folder, if any
    if here in usable:                                                       # there, and it works
        return here, False                                                   # 1
    last = next((id for _, id in reversed(used) if id in usable), DEFAULT)   # anywhere
    likely = last if narrowed is None else narrowed                          # what the person has before them
    twice = len({source.cli for source in sources}) < len(sources)           # a CLI with two accounts
    return likely, folder is not None and (twice or likely != last)          # 3, else 2
