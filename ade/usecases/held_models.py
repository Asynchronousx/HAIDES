"""The models that the account of a described CLI has (`model/cli_models`): asked of the CLI the first time somebody
wants to know them, and kept in memory alone; and the one a person has set there (`usecases/held_set`).

Its line may take seconds and the network, so nobody waits for it: what is known is given at once, and who reads the
rows is told when it was answered. An answer that fails takes nothing away. A start waits for it in one case alone: its
model is given by a line that runs before the session's terminal opens (`given`), where the list is what judges a name.

The two lines that only ask run one after the other. Each may start a server of its own for its answer, and of two at
the same moment one died in a home its CLI had never used (OpenCode 2.6.7, 5 times of 6).
"""
from __future__ import annotations

import asyncio                                                               # the line runs by itself
import math                                                                  # never asked yet
from dataclasses import replace                                              # one without its efforts
from typing import Awaitable, Callable                                       # what is asked; who is told

from ade.adapters.clock import Clock                                         # how old an answer is
from ade.model.broken_cli import error_line                                  # which of its words name what happened
from ade.model.cli_description import Description                            # what its file says of them
from ade.model.cli_models import Model                                       # one of them
from ade.model.cli_models_read import names                                   # whether an answer names one
from ade.model.command_line import CliResult                                 # how one of its lines ended
from ade.model.model_list import LIST, NAME, NOTHING, ModelList              # what is known of them now
from ade.model.terminal.safe_text import one_line                            # a CLI's own words, made safe
from ade.usecases.held_set import HeldSet                                    # which one is set

OLD_S = 3600.0                                                               # an account may have others by then
AGAIN_S = 60.0                                                               # after a line that failed or said nothing;
                                                                             # and for a person who looks at them
READY_S, REST_S = 15.0, 0.2                                                  # until a model is there; between two looks
WORDS_MAX = 160                                                              # characters of what a CLI said


class HeldModels:
    """The models of one source; of a CLI that takes none as well."""

    def __init__(self, described: Description, run: Callable[..., Awaitable[CliResult | None]],
                 kept: Callable[[], str], native: Callable[[str], str], clock: Clock, changed: Callable[[], None]):
        """Nothing is asked. `run` runs a line of the CLI, None where its program is not there; given variables as well,
        one that only asks (`HeldAccount.ran`). `kept` gives the account's folder, `native` a folder as this system
        writes it; `changed` is told each time it was answered."""
        self._described, self._models = described, described.models          # its names; the table of its file
        self._run, self._clock, self._changed = run, clock, changed          # who is asked; who is told
        self._native = native                                                # for the line of a start
        self._free = asyncio.Lock()                                          # held by the one that asks
        self._set = HeldSet(described.models and described.models.set_by, self._ask, self._why, kept, native, clock,
                            changed)
        self._known: tuple[Model, ...] = ()                                  # as the CLI said last
        self._last, self._failed = -math.inf, ""                             # when it was asked; why it said nothing
        self._good = False                                                   # whether its last answer named one
        self._asking: asyncio.Task[None] | None = None                       # the line, while it runs
        self._turned = False                                                 # who is signed in may be another since it was asked
        self._closed = False                                                 # nobody is asked any more

    def known(self, ask: bool = True, fresh: bool = False, folder: str | None = None) -> ModelList:
        """Those that are known now, in the CLI's own order, and the one that is set for a start in `folder`. They are
        asked for in the background when they never were, or long ago, unless `ask` is False; with `fresh`, for a person
        who looks at them, when that is a minute ago. Until they were once, the CLI's word is waited for."""
        if self._models is None:                                             # a start of this CLI is given none
            return ModelList(takes=NOTHING)
        set_there = self._offered(self._set.known(folder, ask))
        if not self._models.listed:                                          # it lists none: a person names one
            return ModelList(takes=NAME, setup=self._models.setup, set=set_there)
        if ask and self._age() >= (AGAIN_S if fresh or not self._good else OLD_S):
            self._look()
        waiting = self._asking is not None or self._last == -math.inf        # at it now, or not asked yet
        silent = not (waiting or self._known or self._failed)                # it answered, and listed none
        return ModelList(self._all(), waiting, silent, "" if waiting else self._failed, LIST, self._models.setup,
                         set_there)

    def words(self, model: str | None, effort: str | None) -> tuple[str, ...]:
        """The arguments that give a start these two; nobody is asked. `ValueError` where they cannot be given."""
        if self._models is None:
            if model is not None or effort is not None:
                raise ValueError(f"{self._described.label} is not asked for a model or an effort here")
            return ()
        return self._models.words(self._all(), model, effort)

    def kept(self, model: str | None, effort: str | None) -> dict[str, str | None]:
        """What the app itself keeps of a start with these two: both for a CLI that does not, else nothing."""
        return {"model": model, "effort": effort} if self._models is not None and self._models.forgets else {}

    def again(self, model: str | None, effort: str | None) -> tuple[str, ...]:
        """The arguments that give a session that is opened again what was kept of its start. One that its CLI lists no
        more is given all the same: the CLI says so in the session's own terminal, and nothing takes its place."""
        try:
            return self._models.words((), model, effort) if self._models is not None else ()
        except ValueError:                                                   # its file has no such choice any more
            return ()

    async def given(self, model: str | None, prompted: bool, id: str, folder: str) -> str:
        """Give the session `id`, which is about to be opened in `folder`, its model by the line that does so. Empty
        when that is done, or there is nothing to do; else why not, in words: then no terminal opens.

        One that is `prompted` and names none is given the one that is set, by name: a CLI may send the first prompt
        before it has read its settings, and so to a model nobody chose (OpenCode 2.6.7, 4 times of 9)."""
        if self._models is None or not self._models.before or model is None and not (prompted and self._set.told):
            return ""
        label = self._described.label
        if model is None:
            one, why = await self._set.now(folder)
            if why:
                return f"{label} could not say which model is set, so nobody knows where the first prompt would go: " \
                       f"{why}. Choose a model by its name"
            if one is None:                                                  # none is: its own choice
                return ""
        elif (one := await self._listed(model)) is None:                     # never another one in its place
            return self._failed and f"{self._failed}; so nobody can say whether it has {model}" or \
                f"{label} lists no model {model} now"
        if prompted and not await self._ready(one, folder):                  # its first prompt would be lost
            return f"{label} does not have the model {one.id} in this folder after {READY_S:.0f} seconds"
        effort = next(iter(one.efforts), "") if model is None else ""        # the one that is set with it
        ran = await self._run(self._models.first(one, id, self._native(folder), effort))
        return "" if ran is not None and ran.code == 0 else f"{label} did not take the model {one.id}: {self._why(ran)}"

    async def _ready(self, one: Model, folder: str) -> bool:
        """Wait until the CLI has this model in `folder`, where its file has a line that says so. In a folder it has not
        seen it may know its maker's own models first and a person's a second later, and drop a prompt that comes before
        (OpenCode 2.6.7, 7 times of 10)."""
        began = self._clock.monotonic()
        while self._models.ready:
            ran = await self._run(self._models.asks(one, self._native(folder)))
            if ran is not None and ran.code == 0 and names(ran.stdout, one):
                break
            if self._clock.monotonic() - began >= READY_S:                   # not in this folder
                return False
            rested = asyncio.Event()                                         # by the app's clock
            self._clock.call_later(REST_S, rested.set)
            await rested.wait()
        return True

    def anew(self) -> None:
        """Somebody signed in or out, or may have: the list is asked for again, at once and in the background, where
        anybody ever wanted to know it. Until then the one that is known stays."""
        if self._last == -math.inf and self._asking is None:                 # nobody did, or it lists none
            return
        self._turned = True                                                  # a line that runs now may be too early
        self._look()

    def close(self) -> None:
        """Nothing is asked any more."""
        self._closed = True
        self._set.close()
        if self._asking is not None:
            self._asking.cancel()

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _all(self) -> tuple[Model, ...]:
        """Those it lists, and before them each that is set and that it does not list: a start can be given that one as
        well. Nothing while no list is known: what is set says nothing of the others."""
        listed = {one.id for one in self._known}
        those = (self._offered(one) for one in self._set.every() if one.id not in listed)
        return (*those, *self._known) if self._known else ()

    def _offered(self, one: Model | None) -> Model | None:
        """One that is set, as a start can be given it: with no effort where no start can be given one."""
        return one if one is None or self._models.effort else replace(one, efforts=())

    async def _listed(self, model: str) -> Model | None:
        """The one of this id, by a list that is less than a minute old: a CLI may take a name it does not have and say
        nothing."""
        if self._age() >= AGAIN_S:
            self._look()
        if self._asking is not None:                                         # who waits may go: it is asked anyway
            await asyncio.wait([self._asking])
        return next((one for one in (*self._known, *self._set.every()) if one.id == model), None)

    def _age(self) -> float:
        """The seconds since it was asked last."""
        return self._clock.monotonic() - self._last

    def _look(self) -> None:
        """Have it asked, by one line at a time."""
        if self._asking is None and not self._closed:
            self._asking = asyncio.get_running_loop().create_task(self._asked())

    async def _ask(self, words: tuple[str, ...]) -> CliResult | None:
        """How a line ended that only asks, once no other one does."""
        async with self._free:
            return await self._run(words, dict(self._models.variables))

    async def _asked(self) -> None:
        """Ask once, and keep what is said."""
        turned, self._turned = self._turned, False                           # what this answer is the first one after
        try:
            ran = await self._ask(self._models.listed)
            good = ran is not None and ran.code == 0
            found = self._models.read(ran.stdout) if good else ()
            self._last = self._clock.monotonic()
            label = self._described.label
            self._failed = "" if good else f"{label} could not be asked for its models: {self._why(ran)}"
        finally:                                                             # also when the app ends meanwhile
            self._asking = None
        self._good = bool(found)
        self._known = found if turned and good else found or self._known     # one that says nothing takes nothing
                                                                             # away, but after a sign-out that is the answer
        if self._turned:                                                     # somebody signed in or out while it ran
            self._look()
        self._changed()                                                      # it is not waited for any more

    def _why(self, ran: CliResult | None) -> str:
        """How a line ended that did not end well: its own words, or the little that is known."""
        if ran is None:
            return f"{self._described.program} is not on the PATH this app sees"
        said = one_line(error_line(ran) or ran.stderr.strip() or ran.stdout.strip(), WORDS_MAX)  # its error, else all
        return said or ("it did not answer in time" if ran.code is None else f"it ended with the code {ran.code}")
