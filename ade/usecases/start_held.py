"""A start on a source that keeps its terminals open (`model.source.HELD`), a person's or an outside caller's.

It takes no pane while it runs: the session is opened in a terminal of its own, and it is there, with its row's key,
once its program has shown that it runs. Nothing is looked for in a list afterwards, so two starts in one folder at the
same moment each find their own. A person may go on to another session while a CLI's server starts: then the new one is
in the list and the pane stays where it is. A caller's start is bounded and settled as it is on any other source
(`usecases/lifecycle`).
"""
from __future__ import annotations

from dataclasses import replace                                              # an answer, once it is selected

from ade.adapters.log import Log                                             # what ran, never a prompt
from ade.model.acted import Started, folder_path                             # how a start ends; its folder
from ade.model.settings import AUTO                                          # «the CLI's own default»
from ade.model.source import Start, full_key                                 # what is asked for; a row's key
from ade.usecases import own                                                 # a session the app has started
from ade.usecases.lifecycle import PERSON, Lifecycle                         # the selection
from ade.usecases.own_tree import OwnTrees                                   # which worktree a session was given
from ade.usecases.pane_held import is_held                                   # which sources these are
from ade.usecases.sessions import Sessions                                   # the list
from ade.usecases.settings import SettingsService                            # the palette's kind
from ade.usecases.sources import Sources                                     # the CLIs there are
from ade.usecases.view import ViewHub                                        # what is selected


async def start_held(source_id: str, folder: str, prompt: str | None, *, sources: Sources, lifecycle: Lifecycle,
                     sessions: Sessions, settings: SettingsService, hub: ViewHub, log: Log, model: str | None = None,
                     effort: str | None = None, caller: str | None = None, select: bool = False,
                     trees: OwnTrees | None = None, beside: str | None = None) -> Started:
    """Start a session of the CLI and account `source_id` in `folder`, with a first prompt or none. A start that failed
    says why, in its CLI's words where there are any, and leaves nothing behind. Refused in words for a source that is
    not of this kind. `model` and `effort`: the CLI's own words; `AUTO` leaves it to the CLI, and so does one left out
    (None) when the person has not chosen it for this account before (`Lifecycle.filled`).

    `caller` None: a person's start, never refused by the cap; the new session is selected while the selection is still
    the one of the start. Else the label of the caller that asked: `CapReached` unless one more is allowed, the row
    remembers who started it, and `select` as in `Lifecycle.settled_for_caller`.

    `trees` given: the session is to work in a Git worktree of its own, which its CLI makes at the start.
    `beside`: the conversation of the session it was asked from, whose group it joins (`own.launched`)."""
    cwd = await lifecycle.resolve_path(folder_path(folder, hub.host))        # links followed, as a list writes it
    gone = await lifecycle.last.gone(source_id, model) if lifecycle.last else ""  # a caller hears it; a person reads it
    words = await lifecycle.filled(full_key(source_id, ""), model, effort)   # one left out: the last one here
    model, effort = (None if word == AUTO else word for word in words)       # no word of its own
    start = Start(cwd, settings.palette().kind, prompt, model, effort, trees is not None)  # dark or light, as the window
    if caller is None:                                                       # a person's
        selected = hub.view.selected                                         # what they have before them
        started = await _run(source_id, start, None, sources, sessions, log, hub.host, trees, beside)
        if started.row is not None:                                          # it works: the next one begins so
            await lifecycle.keep(started.row.key, cwd, model, effort)
        if started.row is None or hub.view.selected != selected:             # it failed, or they have moved on
            return started
        await lifecycle.select_new(started.row, explicit=True)               # its terminal is open already
        return replace(started, selected=True)
    async with lifecycle.capped:                                             # until it is listed: the next counts it
        lifecycle.within_cap()                                               # or refused, nothing opened
        started = await _run(source_id, start, caller, sources, sessions, log, hub.host, trees, beside)
    if started.row is None:
        return started
    done = await lifecycle.settled_for_caller(started.row, select)
    return replace(done, note="; ".join(filter(None, (done.note, gone))) or None)


async def _run(source_id: str, start: Start, caller: str | None, sources: Sources, sessions: Sessions, log: Log,
               host: str, trees: OwnTrees | None, beside: str | None) -> Started:
    """The start itself, until its session is in the list as the app's own. Its source is looked up only here, with
    nothing awaited between that and its terminal: an account forgotten meanwhile opens none."""
    source = sources.of(full_key(source_id, ""))                             # a `SourceGone` when there is none
    if not is_held(source):                                                  # its start takes the pane
        raise ValueError(f"{source.source.account or source.source.label} keeps no terminal open: its sessions are "
                         "not started this way")
    line = source.start_line(start)                                          # refused in words by its source
    log.event("launch", argv=[line.argv[0]], cwd=start.folder, caller=caller or PERSON, **source.source.logged())
    ran = await (source.run(line) if trees is None else trees.run(source, line))  # until its program has shown that it
                                                                             # runs, in its worktree or in the folder
    if ran.code != 0:                                                        # it does not
        return Started(None, error=ran.stderr.strip() or ran.stdout.strip() or "not started")
    key = full_key(source_id, ran.stdout)                                    # its row's, as the app holds it
    await sessions.poll_once(key)                                            # listed from now on
    row = next((row for row in sessions.rows_of(key) if row.key == key), None)
    if row is None:                                                          # ended and taken out meanwhile
        return Started(None, error="not started: it ended at once")
    if caller is not None:                                                   # the window shows who started it
        sessions.set_caller(key, caller)
    await own.launched(sessions, (row,), start.folder, key, host=host, beside=beside)  # the app's own, whatever else was read
    return Started(row)
