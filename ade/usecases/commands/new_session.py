"""The commands that say what a new session can start with, for the panel and for any other caller: `models`, the models
of an account (`usecases/model_lists`), and `start-choice`, what the panel begins with in a folder
(`usecases/last_starts`). They only read, and none of them moves the selection. The start itself is `start`
(`commands/run`).
"""
from __future__ import annotations

from typing import Mapping                                                   # the checked arguments

from ade.model.acted import folder_path                                      # a folder as it was typed
from ade.model.command import Arg, Kind, Spec                                # an entry
from ade.model.source import source_of                                       # the account a key is of
from ade.usecases.commands.table import Caller, Deps, Handler, Table         # the table and its collaborators

FAMILY = "new-session"                                                       # this file's name in a stub's message
SOURCE = Arg("source", "str", False, help="which account, by its name or its id as `accounts` lists them; left out: "
             "the one the app runs on")
NARROWED = Arg("narrowed", "str", False, help="the account that the list shows alone, by its name or its id as "
               "`accounts` lists them; left out: the list shows all of them")
FRESH = Arg("fresh", "bool", False, help="have its CLI asked again when its last answer is more than a minute old")
WHERE = Arg("folder", "path", False, help="where the session would run: then `set` is the model that is set there")
PLACE = Arg("folder", "path", False, help="where the session would run; left out: no folder is chosen yet, and the "
            "answer is about the likely account")
PICKED = Arg("source", "str", False, help="the account that is chosen already, by its name or its id as `accounts` lists "
             "them: the answer is about that one; left out: it says which one")
SPECS: tuple[Spec, ...] = (
    Spec("models", Kind.OPEN, (SOURCE, FRESH, WHERE), "the models a session of an account can start with, in its CLI's "
         "own order: each with the word `start` takes, its name, its provider and its own efforts; at once, as far as "
         "they are known, and whether the CLI is still being asked; `takes` is `name` for a CLI that lists none and "
         "takes one that you name, and `nothing` for one that a start gives none; `set` is the one that `auto` stands "
         "for, where its CLI tells it"),
    Spec("start-choice", Kind.OPEN, (PLACE, NARROWED, PICKED),
         "what New session begins with in a folder, kept from the person's last starts: the account last used in its "
         "repository, or the likely one and that the person is to say it first; the model and the effort last used on "
         "it, in the words `start` takes, and which of them it no longer offers; whether the folder is in a Git "
         "repository, where `start` can give a session a worktree of its own"),
)
STAGE: Mapping[str, str] = {spec.name: "3" for spec in SPECS}                # one build label for the family


def register(table: Table, deps: Deps) -> None:
    """Enter this family's commands."""
    handlers = {"models": _models(deps), "start-choice": _start_choice(deps)}  # one each
    for spec in SPECS:                                                       # every command of the family
        table.register(spec, handlers[spec.name])                            # bound to its collaborators


def _models(deps: Deps) -> Handler:
    """`models [source] [fresh] [folder]`: `ModelLists.of`; an account that is signed out answers none, and why."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """At once, whatever the CLI does."""
        if deps.models is None:                                              # built without them
            raise RuntimeError("models: this backend lists no models")       # said
        key, folder = deps.sources.named(args.get("source")), args.get("folder")  # the account, or no such name
        where = None if folder is None else await deps.lifecycle.resolve_path(folder_path(str(folder), deps.hub.host))
        return deps.models.of(key, bool(args.get("fresh", False)), where)    # its links followed, as a start's
    return handler                                                           # registered


def _start_choice(deps: Deps) -> Handler:
    """`start-choice [folder] [narrowed] [source]`: `LastStarts.beginning`; a folder that is not there is one never
    used."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Nothing is started, and nothing kept."""
        if deps.last_starts is None:                                         # built without them
            raise RuntimeError("start-choice: this backend keeps no starts")  # said
        narrowed, picked = (None if name is None else source_of(deps.sources.named(name))  # or no such name; "" is one
                            for name in (args.get("narrowed"), args.get("source")))  # None: all of them; none yet
        folder = args.get("folder")                                          # None: none is chosen yet
        where = None if folder is None else await deps.lifecycle.resolve_path(folder_path(str(folder), deps.hub.host))
        return await deps.last_starts.beginning(where, narrowed, picked)     # its links followed, as a start's
    return handler                                                           # registered
