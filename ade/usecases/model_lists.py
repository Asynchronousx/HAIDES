"""The models of each account, for whoever is about to start a session there (`models`).

Nobody waits for a CLI. `of` answers at once with what is known, and has the CLI asked in the background where that is
due (`SessionSource.models`). Whoever holds an answer learns that it is no longer true by a number in the pushed state
(`model/source_state`), which grows each time the answer would be another one. That is looked at whenever a list of
sessions was read and whenever a verdict came or went (`Sessions.put_sources`), and asks nobody anything. An account
whose models nobody wanted to know has no number.

An account whose CLI cannot be used now (`usecases/readiness`: not signed in, not found, too old) offers none, and says
why in the bar's words; its CLI is not asked.
"""
from __future__ import annotations

from typing import Callable, Mapping                                         # who knows a verdict; the numbers

from ade.adapters.source_port import SessionSource                           # a CLI on one account
from ade.model.model_list import ModelsState, models_state                   # the answer
from ade.usecases.sessions import Sessions                                   # which pushes the numbers
from ade.usecases.sources import Sources                                     # the accounts there are


class ModelLists:
    """What was last answered of each account, and whether that is still so."""

    def __init__(self, sources: Sources, sessions: Sessions, verdict: Callable[[str], str | None]):
        """Nothing is asked. `verdict` says, of the source of an id, why it cannot be used now, in words, or None."""
        self._sources, self._sessions, self._verdict = sources, sessions, verdict  # who is asked; who is told
        self._told: dict[str, ModelsState] = {}                              # source id → its last answer
        self._where: dict[str, str | None] = {}                              # → the folder that one was about
        sessions.use_model_numbers(self.numbers)                             # pushed beside what each CLI offers
        sources.on_removed(lambda source: self._told.pop(source.source.id, None))  # nobody asks of it again

    def of(self, key: str, fresh: bool = False, folder: str | None = None) -> ModelsState:
        """The models of the source `key` names (`Sources.named`), as they are known now, and the one that is set for a
        start in `folder`; its CLI is asked for them in the background when it never was, or long ago; with `fresh`, a
        minute ago. One that is not there any more is a `SourceGone`."""
        source = self._sources.of(key)                                       # or gone, in words
        number = self._number(source)                                        # one more, when an older answer is held
        self._where[source.source.id] = folder                               # where the one who asks would start
        said = self._answer(source, number, True, fresh)                     # from here on, what is true
        self._told[source.source.id] = said                                  # and what the next one is compared with
        self._sessions.put_sources()                                         # those others learn it now
        return said                                                          # at once

    def now(self, key: str) -> ModelsState:
        """The same as far as it is known: no CLI is asked, and nobody is told when it becomes another."""
        source = self._sources.of(key)                                       # or gone, in words
        return self._answer(source, self._number(source))                    # what `of` would answer with

    def numbers(self) -> Mapping[str, int]:
        """The number of each account whose models somebody asked for, by its source's id: it has grown when the answer
        would be another one by now."""
        return {one.source.id: self._number(one) for one in self._sources.all() if one.source.id in self._told}

    def _number(self, source: SessionSource) -> int:
        """The number of one account now: 0 until its first answer."""
        told = self._told.get(source.source.id)                              # what somebody holds
        if told is None:                                                     # nobody asked
            return 0                                                         # nothing to compare with
        if self._answer(source, told["number"]) != told:                     # it would be another one
            told = self._told[source.source.id] = self._answer(source, told["number"] + 1)  # told by its number
        return told["number"]                                                # as the state has it

    def _answer(self, source: SessionSource, number: int, ask: bool = False, fresh: bool = False) -> ModelsState:
        """What is known now, as it is answered; its CLI is asked only with `ask`, and only when it can be used."""
        who = source.source                                                  # its id, and the name a person reads
        verdict = self._verdict(who.id)                                      # why nothing would start there
        known = source.models(ask and verdict is None, fresh, self._where.get(who.id))
        return models_state(who.id, who.label, known, verdict, number)
