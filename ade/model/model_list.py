"""What is known of the models of an account, whichever CLI it is of, and what a page or a caller is told of them
(`models`). Pure.

A CLI that has to be asked for them may take seconds and the network, so an answer is what is known at one moment. It
says whether its CLI is still being asked, and it bears a number: while a page's state (`model/source_state`) holds the
same one, the answer is still what it would be.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # the shape
from typing import TypedDict                                                 # what is answered

from ade.model.cli_models import Model                                       # one of them

LIST, NAME, NOTHING = "list", "name", "nothing"                              # how a start is given a model: one its CLI
                                                                             # lists; one that a person names,
                                                                             # where it lists none; or none at all


@dataclass(frozen=True)
class ModelList:
    """The models of one source, as far as they are known now."""
    known: tuple[Model, ...] = ()                                            # in its CLI's own order
    waiting: bool = False                                                    # its CLI is being asked at this moment, or
                                                                             # was never asked yet
    silent: bool = False                                                     # it was asked, and listed none
    failed: str = ""                                                         # why its CLI could not be asked, in words
    takes: str = LIST                                                        # `LIST`, `NAME` or `NOTHING`
    setup: str = ""                                                          # where a person sets models up in the CLI
    set: Model | None = None                                                 # the one that is set there, for a start
                                                                             # that names none; None: none, or not known


class ModelState(TypedDict):
    """A model as it is answered."""
    id: str                                                                  # the word that `start` takes
    name: str                                                                # what a person reads
    efforts: list[str]                                                       # the words `start` takes with it, if any
    group: str                                                               # its provider, where its CLI says that; ""


class ModelsState(TypedDict):
    """What `models` answers. `auto`, the CLI's own default, is always a choice and is not among them."""
    source: str                                                              # whose they are: its id; "": the default
    takes: str                                                               # how a start is given one: see `LIST`
    models: list[ModelState]                                                 # in the CLI's own order
    set: ModelState | None                                                   # what `auto` stands for, where it is told
    waiting: bool                                                            # its CLI is still being asked
    why: str | None                                                          # why there is none, or none newer than
                                                                             # these, in words
    number: int                                                              # this answer's: see `model/source_state`


def models_state(source: str, label: str, known: ModelList, verdict: str | None, number: int) -> ModelsState:
    """The answer for the source `source`, which a person knows as `label`. `verdict` says what keeps its CLI from being
    used now (`usecases/readiness`): then nothing is offered, whatever is known, for no start would work."""
    said = {"source": source, "takes": known.takes, "number": number}        # whatever else there is to say
    if verdict is not None:                                                  # not signed in, not found, too old
        return ModelsState(**said, models=[], set=None, waiting=False, why=verdict)
    where = f"there: {known.setup}" if known.setup else f"in {label}"        # what its file says of that
    why = known.failed or (f"{label} lists no model. They are set up {where}" if known.silent else None)
    return ModelsState(**said, models=[_state(one) for one in known.known], set=known.set and _state(known.set),
                       waiting=known.waiting, why=why)


def _state(one: Model) -> ModelState:
    """One of them, as it is answered."""
    return ModelState(id=one.id, name=one.name, efforts=list(one.efforts), group=one.group)
