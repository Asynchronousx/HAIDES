"""What New session begins with in a folder, as `start-choice` answers it: the account (`model/start_source`), and the
model and the effort of the person's last start there (`model/starts`), as far as the account still offers them. Pure.
"""
from __future__ import annotations

from typing import TypedDict                                                 # what is answered

from ade.model.model_list import NAME, ModelsState                           # what an account offers now
from ade.model.settings import AUTO                                          # «the CLI's own default»


class StartState(TypedDict):
    """What `start-choice` answers. Each word is one that `start` takes."""
    source: str                                                              # the account: its id; "": the default
    ask: bool                                                                # the person says the account first, with
                                                                             # this one chosen before they do
    model: str                                                               # `auto`, or one of that account's
    effort: str                                                              # `auto`, or one of that model's
    dropped: dict[str, str]                                                  # what was kept and is offered no more, now
                                                                             # `auto`: by `model` and `effort`
    recent: list[str]                                                        # the models last named there, the last one
                                                                             # first
    repository: bool                                                         # the folder is in a Git repository: on an
                                                                             # account that can (`Capabilities.worktree`)
                                                                             # a session may have a worktree of its own


def offered(known: ModelsState, model: str | None, effort: str | None) -> tuple[str | None, str | None]:
    """Of a model and an effort that were chosen once, what the account offers now (`known`), each None when it does
    not: a start then leaves it to the CLI. With no model an effort counts when any model has it, as a start judges it.
    While it is not known what the account offers, both stay as they are."""
    if known["takes"] == NAME or known["why"] is not None or (known["waiting"] and not known["models"]):  # not known
        return model, effort                                                 # no reason to let go of them
    model = model if any(one["id"] == model for one in known["models"]) else None  # still there, or not
    efforts = {word for one in known["models"] if model in (None, one["id"]) for word in one["efforts"]}
    return model, effort if effort in efforts else None                      # that model's own, or any


def start_state(source: str, ask: bool, model: str | None, effort: str | None, known: ModelsState,
                repository: bool, recent: tuple[str, ...] = ()) -> StartState:
    """The answer: the account of the id `source`, whether the person is asked for it, the model and the effort kept
    for it (None: left to the CLI) held against what it offers now, and whether the folder is in a repository. `recent`:
    the models named there before."""
    still = offered(known, model, effort)                                    # what a start would be given
    kept = {"model": model, "effort": effort}                                # what was chosen
    dropped = {name: word for (name, word), now in zip(kept.items(), still) if word is not None and now is None}
    return StartState(source=source, ask=ask, model=still[0] or AUTO, effort=still[1] or AUTO, dropped=dropped,
                      recent=list(recent), repository=repository)
