"""The sources the app runs over, in one place: the default one, and the one each row belongs to.

A row's key names its source (`model.source.split_key`): whatever is done to a session, and the pane that shows it, go
to the CLI and the account it runs on and never to another's. A source is asked only for what it offers
(`Capabilities.offers`). Claude Code in its current folder is always there; another joins, and leaves, while the app
runs (`usecases/accounts`), and whoever reads the sessions is told (`on_added`, `on_removed`). A key of one that left
names nobody: it is refused in words (`SourceGone`).
"""
from __future__ import annotations

from typing import Callable, Mapping                                         # a listener; source id → source

from ade.adapters.source_port import SessionSource                           # a CLI on one account
from ade.model.command_line import CliResult                                 # how an act ended
from ade.model.row import Row                                                # a session
from ade.model.source import (DEFAULT, LINE, SEPARATOR, SourceGone, full_key, own_row, renamed,  # what a key names;
                              split_key)                                     # an account's name


class Sources:
    """The sources by id, the default one always among them."""

    def __init__(self, by_id: Mapping[str, SessionSource]):
        """As they were built (`adapters/sources`). Nothing is run or read."""
        self._by_id = dict(by_id)                                            # kept as given
        self.default = self._by_id[DEFAULT]                                  # where a new session starts
        self.chosen: str | None = None                                       # the default account's id, where one was chosen
        self._joined: list[Callable[[SessionSource], None]] = []             # told of each one that joins
        self._left: list[Callable[[SessionSource], None]] = []               # and of each one that leaves

    def all(self) -> tuple[SessionSource, ...]:
        """Every source, the default one first."""
        others = [source for id, source in self._by_id.items() if id != DEFAULT]  # as they joined
        return (self.default, *others)                                       # the order a person reads them in

    def of(self, key: str) -> SessionSource:
        """The source of the row `key`; an empty key is the default's. One that is not there any more is a `SourceGone`,
        in words."""
        source = self._by_id.get(split_key(key)[0])                          # by the id in the key
        if source is None:                                                   # its account was forgotten meanwhile
            whose = key.rstrip(SEPARATOR)                                    # a source named with no session in it
            raise SourceGone(f"{whose}: the CLI or the account it runs on is not there any more")  # said
        return source                                                        # the one it runs on

    def named(self, name: str | None) -> str:
        """The key of the source a caller names, by its id, by its account's name or by the name a person reads,
        whatever the case (what `of`, `offering` and `Sessions.poll_once` take); the default one's with no name. A name
        of none is a `SourceGone` that lists those there are."""
        if not name:                                                         # left out
            return DEFAULT                                                   # as it always was
        for told in (lambda one: one.id, lambda one: one.account, lambda one: one.label):  # an id before a name
            there = [id for id, one in self._by_id.items() if told(one.source).casefold() == name.casefold()]
            if len(there) > 1 and self._by_id[there[0]].source.account:      # two CLIs, each with an account so called
                raise ValueError(f"there are several accounts called {name}: name one by its id ({', '.join(there)})")
            if there:                                                        # that one, or a CLI's first
                return full_key(there[0], "")                                # its key, with no session in it
        raise SourceGone(f"no account or CLI is called {name}: there are {self.names()}")  # said

    def unnamed(self) -> str:
        """The key of the source that a start of the person's runs on when it names none: the default account they chose
        (`usecases/last_starts` keeps it), else the one the app runs on."""
        return DEFAULT if self.chosen not in self._by_id else full_key(self.chosen, "")  # None: never one of them

    def names(self) -> str:
        """The name of each source, as a caller may give it (`named`), for the words of a refusal: of the accounts that
        nobody named, the first of a CLI has the CLI's and the others their ids."""
        told = [(one.source.id, one.source.account or one.source.label) for one in self.all()]  # in their order
        first = {name: id for id, name in reversed(told)}                    # a name → the first that has it
        return ", ".join(name if first[name] == id else id for id, name in told)

    def offering(self, what: str, key: str = DEFAULT) -> SessionSource:
        """`of(key)` (none given: the default one) once it is known to offer `what`; else refused in words, before
        anything is run (`Source.must_offer`)."""
        source = self.of(key)                                                # the one it is asked of
        source.source.must_offer(what)                                       # or a refusal that names it
        return source                                                        # it may be asked

    def by_line(self, key: str) -> bool:
        """Whether the pane shows the session `key` by a line of its CLI that it runs (`Capabilities.open`); else in a
        terminal that the backend keeps."""
        return self.of(key).source.can.open == LINE                          # as its source declares it

    async def act(self, verb: str, row: Row) -> CliResult:
        """One act on a session (`Capabilities.acts`), asked of the source it runs on, under that source's own key."""
        return await self.of(row.key).act(verb, own_row(row))                # its words as written

    def own_folders(self) -> tuple[str, ...]:
        """Where the CLIs keep files of their own (`ConversationSource.own_folders`), every source's."""
        histories = [source.conversations for source in self.all() if source.conversations is not None]  # who has one
        return tuple(folder for history in histories for folder in history.own_folders())  # in the sources' order

    def add(self, source: SessionSource) -> None:
        """One more source, under its own id. An id in use is refused: its rows would be read as another's."""
        if source.source.id in self._by_id:                                  # two accounts under one id
            raise ValueError(f"there is a source {source.source.id!r} already")  # named
        self._by_id[source.source.id] = source                               # asked from now on
        for told in self._joined:                                            # its sessions are read from now on
            told(source)                                                     # in order

    def remove(self, id: str) -> None:
        """The source `id` leaves: its rows' keys name nobody from now on. Nothing is run and nothing it keeps is
        touched. The default one never leaves (`ValueError`); one that is not there is a `SourceGone`."""
        source = self.of(full_key(id, ""))                                   # or refused, in words
        if source is self.default:                                           # a new session starts there
            raise ValueError(f"{source.source.label} is the default one: it cannot be left out")  # said
        del self._by_id[id]                                                  # asked for nothing from now on
        for told in self._left:                                              # its sessions leave the list
            told(source)                                                     # in order

    def call(self, id: str, name: str) -> None:
        """The source `id` is called `name` from now on ("": as its CLI, by its number). Nothing else of it changes: its
        id stands in its sessions' keys."""
        one = self.of(full_key(id, ""))                                      # or refused, in words
        one.source = renamed(one.source, name)                               # what every word of it is made from

    def on_added(self, listener: Callable[[SessionSource], None]) -> None:
        """Be told of each source that joins from now on."""
        self._joined.append(listener)                                        # called in order

    def on_removed(self, listener: Callable[[SessionSource], None]) -> None:
        """Be told of each source that leaves, once no key names it any more."""
        self._left.append(listener)                                          # called in order
