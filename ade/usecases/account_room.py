"""What an account that a person adds or renames may be called, and where a new one is kept: asked of the accounts there
are, those that this start cannot use included, and of the disk. The rules themselves are `model/accounts`; what is
asked here changes nothing. A part of `usecases/accounts`, which keeps the list.
"""
from __future__ import annotations

from contextlib import suppress                                              # a folder that is another's
from itertools import chain                                                  # the ids to try
from typing import Callable                                                  # the list as it is now

from ade.adapters.clock import Clock                                         # a stamp
from ade.adapters.record_store import RecordStore                            # whose sessions a kept record holds
from ade.adapters.source_port import AccountMaker                            # how one is made
from ade.adapters.sources_store import SourcesStore                          # an account's folder
from ade.model.accounts import folder_of, folders, free_folder, ids, name_of  # the rules
from ade.model.path_form import inner, same                                  # a path's written forms
from ade.model.record import stamp                                           # a file set aside
from ade.model.source import unnamed                                         # what one with no name is called
from ade.model.source_list import AddedSource, next_number                   # an account, as it is kept
from ade.usecases.sources import Sources                                     # those in use


class Room:
    """The names and the places that are left, for one list of accounts."""

    def __init__(self, sources: Sources, clock: Clock, system: str, maker: AccountMaker | None,
                 records: RecordStore | None, makes: Callable[[str], AccountMaker],
                 kept: Callable[[], tuple[AddedSource, ...]]):
        """Nothing is asked. `maker` makes the accounts of the CLI the app runs on, `makes` those of any; `kept`: the
        list as it is now; `system`: whose paths these are."""
        self._sources, self._clock, self._host = sources, clock, system      # those in use; the outside world
        self._maker, self._records = maker, records                          # the app's own CLI; the records
        self._makes, self._kept = makes, kept                                # every CLI; the list

    def plain(self, added: AddedSource) -> str:
        """What the CLI of an account is called, or its command where nothing describes it any more."""
        try:
            return self._makes(added.cli).label                              # as its file has it
        except ValueError:                                                   # its file is gone
            return added.cli                                                 # as the list has it

    def told_apart(self, added: AddedSource) -> str:
        """The name of an account of the file; "" where it is its CLI's own, as an older version kept it."""
        return "" if added.label.casefold() == self.plain(added).casefold() else added.label

    def title(self, added: AddedSource) -> str:
        """An account in a sentence: its name, else its CLI's with its number."""
        return added.label or unnamed(self.plain(added), added.number)       # as every page calls it

    def number(self, cli: str) -> int:
        """The number that one more account of `cli` gets."""
        return next_number(self._kept(), cli, "" if self._maker is None else self._maker.cli)  # nobody else's

    def called(self, cli: str, label: str, name: str, id: str | None = None) -> str:
        """`name` as an account of `cli` can have it, "" for none, for the CLI's own (`label`) or for what the account is
        called without one; refused when another account of that CLI has it, or is called so by its number, or when it is
        an id or another CLI's name: two CLIs may each have a «work». `id`: the account that is renamed, which may keep
        its own."""
        number = next((one.number for one in self._kept() if one.id == id), self.number(cli) if id is None else 1)
        if " ".join(name.split()).casefold() in (label.casefold(), unnamed(label, number).casefold()):  # nothing more
            return ""                                                        # none
        there = [one.source for one in self._sources.all() if one.source.id != id]  # the others in use
        kept = [one for one in self._kept() if one.id != id]                 # and those not used
        theirs = [*(one.account for one in there if one.cli == cli), *(one.label for one in kept if one.cli == cli)]
        others = [text for one in there for text in (one.id, one.cli_label or one.label, one.label)]  # what else a
                                                                             # command takes
        return name_of(name, [text for text in (*theirs, *others, *(one.id for one in kept)) if text])

    async def place(self, store: SourcesStore, maker: AccountMaker, name: str,
                     folder: str | None) -> tuple[str | None, str | None]:
        """Where a new account is kept: `folder`, or where nobody says one (`_home`). With no name and no folder also
        its id, since both have one number then: the first that is free on the disk and in the list."""
        if folder is not None:                                               # the caller's to say
            return None, folder_of(folder, self._host)                       # or refused
        if name or maker.place() is None or not self._usual_here(maker):     # called as it is, or the usual one
            return None, await self._home(store, maker, name)                # its id comes after
        taken = {text.casefold() for text in self._names()}                  # what a command could mean already
        for id, home in zip(ids(maker.cli, ""), folders(maker.place(), "")):  # `claude@2`, `~/.claude-2`
            if id in taken or not await self._keeps(id, home) or await store.there(home):  # somebody's, or was
                continue                                                     # the next number
            with suppress(ValueError):                                       # inside another account's
                await self._free(store, maker, home)                         # links followed
                return id, home                                              # nobody's
        raise RuntimeError(f"no number is left for one more account of {maker.label}")  # a thousand of them

    async def possible(self, store: SourcesStore, maker: AccountMaker, home: str | None) -> None:
        """Refused, in words, when there can be no account in `home` (None: its CLI's usual one), or when its program is
        not found. The disk is asked last."""
        if (why := maker.refuses(home)) is not None:                         # its CLI cannot be told so
            raise ValueError(why)                                            # said
        usual = next((one for one in self._kept() if one.cli == maker.cli and one.home is None), None)  # here already
        if home is None and usual is not None:                               # once is enough
            raise ValueError(f"the usual account of {maker.label} is here already: it is called {self.title(usual)}")
        if home is not None:                                                 # a folder of its own
            await self._free(store, maker, home)                             # links followed
        if (gone := await maker.missing()) is not None:                      # nothing would run
            raise RuntimeError(gone)                                         # its name, and where it is looked for

    async def id(self, maker: AccountMaker, name: str, home: str | None) -> str:
        """The id of a new account: the plainest that no account has as its id or its name (a command takes both), and
        that no kept record gives to another folder. A CLI's usual account has the CLI's own name where it can. The same
        folder under the same name gets back the id it had, and what the app knew of its sessions with it."""
        taken = {text.casefold() for text in self._names()}                  # what a command could mean already
        for id in chain((maker.cli,) if home is None else (), ids(maker.cli, name)):  # the plainest first
            if id.casefold() not in taken and await self._keeps(id, home):   # free, or its own from before
                return id                                                    # for good: keys and files bear it
        raise RuntimeError(f"no id is left for an account called {name}")    # a thousand of one name

    def _names(self) -> list[str]:
        """Every id and every name a person gave, those not used included: what a new id may not be."""
        there = [one.source for one in self._sources.all()]                  # those in use
        told = [text for one in there for text in (one.id, one.account)]     # a CLI's usual account has its CLI's name
        return [text for text in (*told, *(text for one in self._kept() for text in (one.id, one.label))) if text]

    def _usual_here(self, maker: AccountMaker) -> bool:
        """Whether the usual account of a CLI is in the app."""
        return maker is self._maker or any(one.cli == maker.cli and one.home is None for one in self._kept())

    async def _home(self, store: SourcesStore, maker: AccountMaker, name: str) -> str | None:
        """Where an account goes when nobody says: None, its CLI's usual one, while that is not here; else a folder of
        its own beside the usual one's, called as the account is (`~/.claude-work`), the first that is no other
        account's. One that is there is taken as it is, with whoever is signed in to it."""
        usual = maker.place() if self._usual_here(maker) else None           # None too: it takes no folder
        for home in () if usual is None else folders(usual, name):           # the plainest first
            with suppress(ValueError):                                       # another account's: the next one
                await self._free(store, maker, home)                         # links followed
                return home                                                  # nobody's
        return None                                                          # its usual one, or refused (`possible`)

    async def _free(self, store: SourcesStore, maker: AccountMaker, home: str) -> None:
        """Refused (`model.accounts.free_folder`) unless `home` has nothing to do with any other account's folder."""
        makers = (self._maker,) if maker is self._maker else (self._maker, maker)  # of the two CLIs, at most
        usual = [(one.label, one.folder()) for one in makers]                # their usual ones, where they are known
        added = [(self.title(one), one.home) for one in self._kept()]        # and those a person added
        held = [(name, folder) for name, folder in (*usual, *added) if folder]  # None: only the CLI knows it
        host = self._host                                                    # whose paths these are
        first, *others = [inner(path, host) for path in await store.real((home, *(folder for _, folder in held)))]
        for (name, _), folder in zip(held, others):                          # each where it leads
            free_folder(first, {name: folder}, host)                         # or a refusal that names the account

    async def _keeps(self, id: str, home: str | None) -> bool:
        """Whether the record kept under `id`, if there is one, is of the sessions of `home`, or names no folder."""
        if self._records is None:                                            # none is kept
            return True                                                      # nothing to confuse
        try:
            theirs = (await self._records.of(id).read(stamp(self._clock.now()))).record.folder  # whose sessions
        except OSError:                                                      # there, and nobody can say whose
            return False                                                     # left alone
        return theirs is None or home is not None and same(inner(theirs, self._host), home, self._host)
