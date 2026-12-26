"""What New session starts with, kept from the person's last starts (`model/starts`, `adapters/starts_store`): for each
folder the account, for each account the model and the effort; and the default account the person chose (`choose`), which
goes before all of that until they take it back or the account is forgotten. A page is told of it with the accounts.

It is kept when a start of the person's worked (`worked`, from `Lifecycle.keep`); a caller's start changes nothing. With
one account there is nothing to choose between: then nothing is read and nothing written, and the one pair is where it
always was, in the settings, which hold the default account's whatever else there is.

A folder stands for its repository, found on the disk when it is asked about and never by the clock
(`adapters/git_place`). What was kept of an account that was forgotten stays: it counts for nothing (`start_source`),
and holds again when the account is added again under its id.

The file is read once, when it is first needed. One that is damaged was set aside, and nothing is kept from then on but
what follows; where the system refused even that, nothing is written over it. A disk that refuses a write takes nothing
from the start that worked. Each is said once in the log.
"""
from __future__ import annotations

import asyncio                                                               # one reader and writer at a time
from dataclasses import replace                                              # the default account, chosen or not
from typing import Callable, Mapping                                         # who knows a verdict; what one lacks

from ade.adapters.clock import Clock                                         # a stamp
from ade.adapters.git_place import GitPlaces                                 # which repository a folder is in
from ade.adapters.log import Log                                             # a damaged file; a disk that refuses
from ade.adapters.starts_store import StartsStore                            # the file
from ade.model.hostile_path import barred                                    # what never reaches the disk
from ade.model.record import stamp                                           # a file set aside
from ade.model.source import DEFAULT, PROGRAM, full_key, source_of       # the app's own account; a key
from ade.model.start_source import standing, start_source                    # a folder kept; which account it says
from ade.model.start_state import StartState, offered, start_state           # what is still offered; the answer
from ade.model.starts import LastChoice, Starts                              # what is kept
from ade.usecases.model_lists import ModelLists                              # the models of each account
from ade.usecases.own_tree import in_repository                               # whether a worktree can be made there
from ade.usecases.settings import SettingsService                            # the default account's pair
from ade.usecases.sources import Sources                                     # the accounts there are
from ade.usecases.view import ViewHub                                        # whose paths these are


class LastStarts:
    """What is kept, and what it says of the next start."""

    def __init__(self, store: StartsStore | None, places: GitPlaces, sources: Sources, settings: SettingsService,
                 lists: ModelLists, verdict: Callable[[str], str | None], hub: ViewHub, clock: Clock, log: Log):
        """Nothing is read yet. `verdict` says, of the account of an id, why it cannot be used now, or None. With no
        `store` what is kept lasts as long as the app."""
        self._store, self._places, self._sources, self._settings = store, places, sources, settings
        self._lists, self._verdict, self._hub, self._clock, self._log = lists, verdict, hub, clock, log
        self._starts: Starts | None = None                                   # as in the file; None: not read yet
        self._closed = False                                                 # nothing is written over the file
        self._one = asyncio.Lock()                                           # a read, or a change with its write
        self._lacking: Callable[[], Mapping[str, str]] = dict                # what each account lacks, by its id
        self._told: Callable[[], None] = lambda: None                        # tells the pages of the accounts

    def use_list(self, lacking: Callable[[], Mapping[str, str]], told: Callable[[], None]) -> None:
        """Take who knows what an account lacks (`Verdict.lacks`), and who tells the pages which accounts there are."""
        self._lacking, self._told = lacking, told                            # before the start

    async def load(self) -> None:
        """The default account, known to the pages and to every start: at the app's start, and once an account was
        added. With one account nothing is read."""
        if len(self._sources.all()) > 1:                                     # one can be the default
            self._now((await self._kept()).default)                          # as it was chosen

    def default(self) -> str:
        """The key of the account that a start of the person's runs on when it names none."""
        key = self._sources.unnamed()                                        # the default one, or the app's own
        return DEFAULT if self._lacking().get(source_of(key)) == PROGRAM else key  # nothing can start on it

    async def choose(self, id: str, on: bool) -> str | None:
        """The account `id` is the default one from now on (`on`), or no longer; the id of the one that is now. A
        `RuntimeError` in words, with nothing changed, with one account alone, or when it cannot be written."""
        if on and len(self._sources.all()) < 2:                              # nothing to choose between
            raise RuntimeError("there is one account: every session starts on it")
        async with self._one:                                                # after any other change
            before = await self._read()                                      # all that is kept
            if (before.default == id) == on:                                 # so already
                return before.default
            after = replace(before, default=id if on else None)              # the rest as it was
            if self._closed:                                                 # a file nobody may write over
                raise RuntimeError("what is kept of your starts cannot be read, nor written over; it is as it was")
            try:
                if self._store is not None:                                  # else for as long as the app runs
                    await self._store.write(after)                           # whole, and first
            except (OSError, ValueError) as error:                           # the disk refuses
                raise RuntimeError(f"the default account cannot be written: {error}; it is as it was") from None
            self._starts = after                                             # as the next start of the app reads it
        self._now(after.default)
        return after.default

    async def forgotten(self, id: str) -> None:
        """The account `id` left the app: it is nobody's default any more. A disk that refuses is said in the log."""
        try:
            if self._sources.chosen == id:                                   # as it was told
                await self.choose(id, False)
        except RuntimeError as error:                                        # it counts for nothing all the same
            self._log.event("starts.unwritable", error=str(error))

    def _now(self, id: str | None) -> None:
        """Every start and every page has `id` for the default account from here on; None: none."""
        if self._sources.chosen != id:                                       # another one than before
            self._sources.chosen = id
            self._told()                                                     # with the accounts

    async def beginning(self, folder: str | None, narrowed: str | None, picked: str | None = None) -> StartState:
        """What the new-session panel begins with in `folder`, a whole path with its links followed; None: none is
        chosen yet. `narrowed`: the id of the account the list shows alone; None: it shows all of them. `picked`: the
        id of the account the person has said already, which is not looked for then; None: none yet. Only what is known:
        a CLI that has to be asked for its models is asked in the background, and the number of its account grows when
        it has answered (`ModelLists`)."""
        id, ask = picked or DEFAULT, False                                   # said; or with one account: that one
        if picked is None and len(self._sources.all()) > 1:                  # one of several
            place = None if folder is None else await self._standing(folder)  # its repository
            kept = await self._kept()                                        # every one used
            sources = [one.source for one in self._sources.all()]            # as they are after that
            usable = {one.id for one in sources if self._verdict(one.id) is None}  # where a start works now
            chosen = None if self._lacking().get(kept.default or "") == PROGRAM else kept.default  # its program
            id, ask = start_source(place, kept.folders, sources, usable, narrowed, chosen)  # the rule
        there = folder is not None and await in_repository(self._places, folder, self._hub.host)  # a worktree of it
                                                                             # can be made
        choice = await self._choice(id)                                      # with no wait between this and the list
        return start_state(id, ask, choice.model, choice.effort, self._lists.of(full_key(id, ""), folder=folder), there,
                           choice.recent)

    async def filled(self, id: str, model: str | None, effort: str | None) -> tuple[str | None, str | None]:
        """The model and the effort given to a start on the account `id`, each that was left out (None) as the person's
        last start there had it, where the account still offers it. A word that was given stays, `auto` too."""
        last = await self._choice(id)                                        # the person's
        now = self._lists.now(full_key(id, ""))                              # as it is known: a start asks nobody
        if model is None:                                                    # left out
            model = offered(now, last.model, None)[0]                        # or none
        if effort is None:                                                   # left out
            effort = offered(now, model, last.effort)[1]                     # of that model, or none; `auto` is
                                                                             # none of them, as with no model
        return model, effort

    async def gone(self, id: str, model: str | None) -> str:
        """The words for a start that left the model out (None) while the one the person chose last on the account `id`
        is offered no more: what it runs with instead. Empty when nothing is replaced."""
        last = (await self._choice(id)).model if model is None else None     # it named one: nothing to say
        kept = last is None or offered(self._lists.now(full_key(id, "")), last, None)[0] is not None
        return "" if kept else f"{last}, the model chosen here last, is no longer offered: started with auto"

    async def worked(self, id: str, folder: str, model: str | None, effort: str | None) -> None:
        """A start of the person's on the account `id` worked in `folder`, a whole path with its links followed: the
        account is that folder's from now on, and the two words are the account's, None for one left to the CLI."""
        await self._keeps(id, folder, None if id == DEFAULT else LastChoice(model, effort))  # that one's: the settings

    async def _keeps(self, id: str, folder: str, choice: LastChoice | None) -> None:
        """`folder` is the account `id`'s from now on, with its last choice; None: that stays as it is kept."""
        if len(self._sources.all()) < 2:                                     # nothing to choose between
            return
        place = await self._standing(folder)                                 # its repository
        async with self._one:                                                # after any other change
            before = await self._read()                                      # all that is kept
            self._starts = before.after(place, id, choice)                   # whatever the disk says
            if self._store is None or self._closed or self._starts == before:  # nowhere to, or nothing new
                return
            try:
                await self._store.write(self._starts)                        # whole
            except (OSError, ValueError) as error:                           # the disk refuses
                self._log.event("starts.unwritable", error=str(error))       # the start stands

    async def went_on(self, id: str, folder: str) -> None:
        """The person's session in `folder` goes on with the account `id`: the folder's next start is on it too, where
        no default account is set. What was chosen last on that account stays as it was."""
        await self._keeps(id, folder, None)                                  # the folder's account alone

    async def _standing(self, folder: str) -> str:
        """The folder that is kept for `folder`: one for its whole repository. A repository that is closed to git
        (`Place.closes`) is nobody's, and its folders are plain ones. A folder on another machine stands for itself: its
        path may only be being typed, and to look there is to connect."""
        host = self._hub.host                                                # whose path it is
        found = None if barred(folder, host) else await self._places.holding(folder, host)  # on the disk, now
        counts = found is not None and found.closes is None                  # a repository, and an open one
        return standing(folder, found.common if counts else None, host)

    async def _choice(self, id: str) -> LastChoice:
        """The person's last choice on the account `id`."""
        if id == DEFAULT:                                                    # where it always was
            settings = self._settings.get()
            return LastChoice(settings.last_model, settings.last_effort)
        return (await self._kept()).choice(id)                               # its own, never another's

    async def _kept(self) -> Starts:
        """All that is kept, read when it was not yet."""
        async with self._one:                                                # not between a change and its write
            return await self._read()

    async def _read(self) -> Starts:
        """`_kept` for whoever holds the lock."""
        if self._starts is None:                                             # the first need of it
            self._starts = Starts()                                          # what a failure leaves
            try:
                read = None if self._store is None else await self._store.read(stamp(self._clock.now()))
                if read is not None:                                         # what the file holds
                    self._starts = read.starts
                if read is not None and read.set_aside is not None:          # damaged: renamed
                    self._log.event("starts.unreadable", error=read.set_aside)
            except OSError as error:                                         # damaged, and it could not be put aside
                self._closed = True                                          # it stays as it is
                self._log.event("starts.unreadable", error=str(error))
        return self._starts
