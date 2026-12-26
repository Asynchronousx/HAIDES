"""The accounts of a coding CLI that a file describes, for who adds one (`usecases/accounts`): how each becomes a source
of sessions (`adapters/source_port.AccountMaker`).

Its usual account is the one the CLI has by itself, with no folder named: here only once a person adds it, since a CLI
found on this computer never joins the app by itself. More of them, each in a folder of its own, can be had where the
CLI's file names the variable that says which folder to read.
"""
from __future__ import annotations


from ade.adapters.source_port import SessionSource                           # the app's default source
from ade.model.cli_description import Description                            # what its file says
from ade.model.path_form import inner                                        # a path's written forms
from ade.model.source import renamed                                         # an account's name
from ade.model.source_list import AddedSource                                # an account, as it is kept
from ade.usecases.held_parts import Parts
from ade.usecases.held_source import HeldSource                              # what each one is; what it is given
from ade.usecases.listed_source import ListedSource                          # or this, with a list of its own


class HeldAccounts:
    """One described CLI, and the accounts a person can have of it."""

    def __init__(self, described: Description, parts: Parts):
        """Nothing is run or read. `parts` is what every such source shares."""
        self._described, self._parts = described, parts                      # its file; the outside world
        self.cli, self.label = described.name, described.label               # as it is kept, and as a person reads it

    def folder(self) -> str | None:
        """The folder of its usual account, in the inner form of its path: the one the CLI's own variable names as the
        app was started, else the one its file says; None when neither does."""
        env = self._parts.env                                                # as its lines get it
        folder = self._described.account.place(env.pty_environment(), str(env.app_dirs().home))
        return inner(folder, self._parts.host) if folder else None           # None: only the CLI knows it

    def place(self) -> str | None:
        """The folder its file names, below the home, or one called as the CLI is; None where no variable tells it of
        another."""
        described, home = self._described, self._parts.env.app_dirs().home   # its file; the person's home
        if described.account.variable is None:                               # one account on a computer
            return None                                                      # no folder is of use
        return inner(f"{home}/{described.account.folder or f'.{self.cli}'}", self._parts.host)  # as `folder` writes it

    def left_out(self) -> tuple[str, ...]:
        """None: a described CLI gets what the person has set, on whichever account."""
        return ()                                                            # its file names no credential

    def refuses(self, home: str | None) -> str | None:
        """Its usual account it always has; one in a folder only where its file names a variable for that folder."""
        if home is None or self._described.account.variable is not None:     # its own; or one it can be told
            return None                                                      # it can be had
        return f"{self.label} has one account on a computer: nothing tells it to read another folder"  # said

    async def missing(self) -> str | None:
        """That its program is not found, by its name; None when it is there. The disk is asked now."""
        program, variables = self._described.program, self._parts.env.pty_environment()  # as its lines get them
        if await self._parts.lines.program(program, variables) is not None:  # where a run would find it
            return None                                                      # it is there
        return f"{self.label} is not found: its program is called {program}, looked for on the PATH this app sees"

    def source(self, added: AddedSource, beside: SessionSource) -> HeldSource | ListedSource:
        """The account `added` as a source, by the name its person gave it; `beside` has no part in it. For a CLI that
        lists its sessions itself nothing is kept here; of any other, what the app kept is not read yet
        (`usecases/held.Held.join`)."""
        kind = HeldSource if self._described.sessions is None else ListedSource  # as its file has it
        source = kind(self._described, self._parts, added.id, added.home)    # its words have the CLI's name
        source.source = renamed(source.source, added.label)                  # and its account's, as it is called now
        return source                                                        # nothing was run
