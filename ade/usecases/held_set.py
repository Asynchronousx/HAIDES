"""Which model a person has set in a described CLI for a start that names none (`model/cli_models_set`): asked for the
folder of the start, since a project can have settings of its own, by the CLI's line or in its file. Kept in memory
alone, and nothing of the settings but that model.
"""
from __future__ import annotations

import asyncio                                                               # it is asked by itself
import math                                                                  # never asked yet
from collections import OrderedDict                                          # the last folders
from dataclasses import dataclass                                            # what is known of one
from typing import Awaitable, Callable                                       # who is asked, and told

from ade.adapters.clock import Clock                                         # how old an answer is
from ade.adapters.last_lines import last_lines                               # a file of settings: read, never written
from ade.model.cli_models import Model                                       # what is set
from ade.model.cli_models_set import SetBy                                   # how to know it
from ade.model.command_line import CliResult                                 # how the line ended

AGAIN_S = 60.0                                                               # a person may have set another one
FOLDERS_MAX = 32                                                             # the oldest leaves


@dataclass(frozen=True)
class _Said:
    """What is known for one folder."""
    at: float = -math.inf                                                    # when it was asked
    model: Model | None = None                                               # None: none is set, or nobody could say
    why: str = ""                                                            # why nobody could, in words


class HeldSet:
    """The model that is set on one account, by folder."""

    def __init__(self, by: SetBy | None, ask: Callable[[tuple[str, ...]], Awaitable[CliResult | None]],
                 why: Callable[[CliResult | None], str], kept: Callable[[], str], native: Callable[[str], str],
                 clock: Clock, changed: Callable[[], None]):
        """Nothing is asked. `by`: None where the CLI's file does not say how. `ask` runs a line of the CLI, `why` tells
        how one that failed ended; `kept` gives the account's folder, `native` a folder as this system writes it."""
        self._by, self._ask, self._why, self._kept, self._native = by, ask, why, kept, native
        self._clock, self._changed = clock, changed                          # how old an answer is; who is told
        self._said: OrderedDict[str, _Said] = OrderedDict()                  # a folder → what is known
        self._asking: dict[str, asyncio.Task[None]] = {}                     # those that are asked for now
        self._closed = False                                                 # nobody is asked any more

    @property
    def told(self) -> bool:
        """Whether anybody can say which one is set."""
        return self._by is not None

    def known(self, folder: str | None, ask: bool) -> Model | None:
        """The one for `folder` as it is known now; with `ask` it is looked for in the background when that is a minute
        ago."""
        if folder is None:                                                   # nobody said where
            return None
        said = self._said.get(folder, _Said())
        if ask and self._clock.monotonic() - said.at >= AGAIN_S:
            self._look(folder)
        return said.model

    def every(self) -> tuple[Model, ...]:
        """Those that are set in the folders that were asked about, each once."""
        return tuple({said.model.id: said.model for said in self._said.values() if said.model is not None}.values())

    async def now(self, folder: str) -> tuple[Model | None, str]:
        """The one for `folder`, asked at this moment; and why nobody could say, in words."""
        if (task := self._look(folder)) is not None:
            await asyncio.wait([task])                                       # who waits may go: it is asked anyway
        said = self._said.get(folder, _Said())
        return said.model, said.why

    def close(self) -> None:
        """Nothing is asked any more."""
        self._closed = True
        for task in self._asking.values():
            task.cancel()

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _look(self, folder: str) -> asyncio.Task[None] | None:
        """Have it asked, once at a time for one folder; None where there is nobody to ask."""
        if self._by is None or self._closed:
            return None
        if folder not in self._asking:
            self._asking[folder] = asyncio.get_running_loop().create_task(self._asked(folder))
        return self._asking[folder]

    async def _asked(self, folder: str) -> None:
        """Ask once, and keep what is said; whoever reads it is told when it is another."""
        before, model, why = self._said.get(folder, _Said()).model, None, ""
        try:
            model = await (self._of_line(folder) if self._by.listed else self._of_files(folder))
        except ValueError as error:                                          # in words
            why = str(error)
        finally:                                                             # also when the app ends meanwhile
            self._asking.pop(folder, None)
        self._said[folder] = _Said(self._clock.monotonic(), model, why)
        self._said.move_to_end(folder)
        while len(self._said) > FOLDERS_MAX:
            self._said.popitem(last=False)
        if model != before:
            self._changed()

    async def _of_line(self, folder: str) -> Model | None:
        """What the CLI's own line says."""
        ran = await self._ask(self._by.line(self._native(folder)))
        if ran is None or ran.code != 0:
            raise ValueError(self._why(ran))
        return self._by.read(ran.stdout)

    async def _of_files(self, folder: str) -> Model | None:
        """What the account's file says. One of the folder's own counts only for a person who trusts the folder: while
        it names another model, nobody can say which of the two a session will have."""
        said = [self._by.read(await self._text(place, file), file)
                for place, file in ((self._kept(), self._by.file), (folder, self._by.here)) if file]
        mine, *here = said
        if any(one not in (None, mine) for one in here):
            raise ValueError(f"{self._by.here} in this folder names another one than {self._by.file} does")
        return mine

    async def _text(self, folder: str, file: str) -> str:
        """What stands in a file; nothing where there is none."""
        text = await last_lines(folder, file)
        if text is None:
            raise ValueError(f"{file} cannot be read")
        return text
