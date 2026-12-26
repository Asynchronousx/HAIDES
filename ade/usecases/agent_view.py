"""Claude Code's agent view opened in the pane, from the new-session panel's last row: the list of every background
session, which Claude Code draws itself (today reached by starting a session with no prompt and pressing ← in it).

The line is `claude agents --settings <a start's> [--model <m>] [--effort <e>]` (the source's `agent_view_line`), in the
folder of the press, resolved as a start's folder is: given absolute, then its links followed. The settings are a
start's own (by the palette's kind), so that the view draws in the app's theme and what it dispatches edits in place;
the model and the effort, each left out when not given, are the defaults of the sessions it dispatches. The pane runs it
as a pty of its own kind (`PtyKind.AGENTS`, `Terminal.open_view`): the person's keys reach
it, an outside caller's never, and the app types nothing into it. A live launch in the pane refuses it. The app's
record claims what the view dispatches or resumes (`Recorder.claim_view`): while the pane runs the view, and for
`model.own.CLAIM_S` after, every background row new since the moment the view OPENED (its baseline is the last whole
read before the open, or a read made at the open when the app has none yet; the claim is opened before the view's pty,
and withdrawn when the view does not open). A claimed row shows on the left at the next push; nothing is selected for
it while the view runs. The view's own end gives the pane and the selection to the newest row claimed from it (by
`started_at`, after one more read of the list), else to the row it opened over by the attach rule, as before.
The view has a place in the list (`View.agents`, `model.agents_place`), kept in the layout: set when it opens (a
second opening replaces it: one row), kept whenever the app closes the program (a row selected or opened, a start,
the login, the last window, the app stopping), cleared when the program ends by itself (`follow_ends` and the end's
choice) or by the person's `agent-view-close` (`close_agent_view`).
Functions over the command table's collaborators (`Deps`), given by name; no state of their own.
"""
from __future__ import annotations

from ade.adapters.clock import Clock                                         # the turn after a push
from ade.model.acted import folder_path                                      # a start's folder: absolute, resolved
from ade.model.agents_place import AgentsPlace                               # the view's place in the list
from ade.model.driving import PtyKind                                        # the pane's kind for the view
from ade.model.session import Row                                            # a session
from ade.model.source import Start                                           # what the view's sessions start with
from ade.model.state import State                                            # the pushed tree
from ade.model.view import set_agents                                        # the place's one transition
from ade.usecases.lifecycle import Lifecycle                                 # starts and resumes
from ade.usecases.record import Recorder                                     # the claim of what the view dispatches
from ade.usecases.sessions import Sessions                                   # the selected row as listed
from ade.usecases.settings import SettingsService                            # the palette's kind
from ade.usecases.sources import Sources                                     # who draws the view
from ade.usecases.terminal import Terminal                                   # the pane
from ade.usecases.view import ViewHub                                        # the selection

NOTE = "{cli}'s agent view"                                                  # the pane's note beside it
HELD = "a session is starting in the pane"                                   # a live launch holds the pane


async def open_agent_view(folder: str, model: str | None, effort: str | None, *, terminal: Terminal,
                          sources: Sources, lifecycle: Lifecycle, settings: SettingsService, sessions: Sessions,
                          hub: ViewHub) -> dict[str, object]:
    """Open the agent view in the pane, in `folder` (absolute, else `ValueError`; its links followed by
    `Lifecycle.resolve_path`), with a start's settings and `model` and `effort` when given (None: no flag); answered
    once its pty is open. Refused in words while a live launch holds the pane (nothing touched). A folder the pty
    cannot open in is said in words, and the pane is given back by the attach rule: nothing is left open. The view
    is opened over the selected row as listed; the record's claim for it is opened first (`Recorder.claim_view`,
    nothing with no record), withdrawn when the view does not open, and its end's choice given to the pane
    (`Terminal.end_view_with`). Once open, its place is set (one `apply`, the layout saved); a refusal or a failure
    leaves the place as it was. The collaborators are the command table's (`Deps`)."""
    cwd = await lifecycle.resolve_path(folder_path(folder, hub.host))        # absolute, then as the list spells it
    source = sources.offering("agent_view")                                  # the one the panel starts sessions on
    start = Start(cwd, settings.palette().kind, model=model, effort=effort)  # a start's palette; no prompt
    line = source.agent_view_line(start)                                     # the model and the effort checked
    place = AgentsPlace(cwd, model, effort, hub.host)                        # its row's place, checked before the pty
    record = sessions.record                                                 # the app's own sessions, or None
    if record is not None and not record.baseline_known():                   # no whole read since the start
        await sessions.poll_once()                                           # one now, before the view's pty
    row, opening = _selected(sessions, hub), True                            # the selection as listed; not open yet
    if record is not None:                                                   # the app keeps its own sessions
        record.claim_view(lambda: opening or terminal.kind is PtyKind.AGENTS)  # from the list as it is at the open
    try:
        opened = await terminal.open_view(line, PtyKind.AGENTS, NOTE.format(cli=source.source.label), row,
                                          source.environment())              # in the pane, over it
    except OSError as error:                                                 # the folder cannot be opened
        _withdraw(record)                                                    # no view: no claim
        await terminal.attach(row, explicit=False)                           # given back by the attach rule
        raise RuntimeError(f"the agent view could not open in {cwd}: {error.strerror or error}; nothing was "
                           "opened") from error                              # said in the row's words
    finally:                                                                 # open, refused or failed
        opening = False                                                      # the pane's kind says it from now on
    if not opened:                                                           # a person's start holds the pane
        _withdraw(record)                                                    # no view: no claim
        raise RuntimeError(HELD)                                             # said; the launch untouched
    terminal.end_view_with(lambda over: _given_back(over, terminal=terminal, sessions=sessions,
                                                    lifecycle=lifecycle, hub=hub))  # its place, the newest claimed
    hub.apply(lambda view: set_agents(view, place))                          # its row: one, the layout saved
    return {"kind": PtyKind.AGENTS.value, "folder": cwd}                     # open: the person drives it


async def close_agent_view(*, terminal: Terminal, sessions: Sessions, hub: ViewHub) -> dict[str, bool]:
    """`agent-view-close` (the view's row removed in the edit mode): with no place, `{"closed": False}` and nothing
    changed; else the place cleared (one `apply`) and `{"closed": True}`; when the pane runs the view, alive or ended,
    it is closed and the pane given to the selected row as listed by the attach rule (none: the card of nothing
    selected); a pane that runs anything else (a session, a launch, the login) is left untouched."""
    if hub.view.agents is None:                                              # no row
        return {"closed": False}                                             # nothing to remove
    _clear(hub)                                                              # the row goes, the layout saved
    if terminal.kind is PtyKind.AGENTS:                                      # the view in the pane, alive or ended
        await terminal.attach(_selected(sessions, hub), explicit=False)      # closed; the pane by the attach rule
    return {"closed": True}                                                  # removed


def follow_ends(hub: ViewHub, clock: Clock) -> None:
    """Once per backend: a push whose pane shows the agent view ended by itself (`kind` `agents`, `alive` false, which
    only the program's own end leaves: every close by the app takes the pty away first) while a place is set has that
    place cleared on the clock's next turn, never inside the push, and only while it is still that place (a new
    opening meanwhile keeps its own). The end's choice clears it too; this clears it when a poll or a press re-attached
    first, so that the choice never ran."""
    def seen(state: State) -> None:
        """Every push: the view's own end, with a place set."""
        pane, place = state["terminal"], hub.view.agents                     # as pushed; the place now
        if place is not None and pane["kind"] == PtyKind.AGENTS.value and not pane["alive"]:  # ended by itself
            clock.call_later(0, lambda: _clear(hub, place))                  # outside this push
    hub.subscribe(seen)                                                      # every push from now on


async def _given_back(over: Row | None, *, terminal: Terminal, sessions: Sessions, lifecycle: Lifecycle,
                      hub: ViewHub) -> None:
    """The view's own end: its place cleared first; then, with a record, one more read of the list (what was
    dispatched last is claimed by it), then the newest row claimed from the view, by `started_at`, selected and
    attached (`Lifecycle.select_new`); none, or a selection the person moved meanwhile: the attach rule for `over`
    (the row it opened over while still selected), as before. With no record: that attach rule alone."""
    _clear(hub)                                                              # the row goes with the program
    if sessions.record is None:                                              # no claim to read
        return await terminal.attach(over, explicit=False)                   # the attach rule, as before
    selected = hub.view.selected                                             # the person's, before the read
    await sessions.poll_once()                                               # a whole read: the claim's last take
    taken = set(sessions.record.claimed_since_view())                        # the rows claimed from this view
    newest = max((r for r in sessions.rows() if r.key in taken), key=lambda r: r.started_at, default=None)
    if hub.view.selected != selected:                                        # the person moved meanwhile
        return                                                               # left alone: the move attached its row
    if newest is None:                                                       # nothing dispatched from it
        return await terminal.attach(over, explicit=False)                   # the row it opened over, as before
    await lifecycle.select_new(newest, explicit=False)                       # selected, attached by the rule


def _clear(hub: ViewHub, place: AgentsPlace | None = None) -> None:
    """The view's place cleared (one `apply`, the layout saved) when one is set and, given `place`, while it is still
    that one; nothing written otherwise."""
    now = hub.view.agents                                                    # the place now
    if now is not None and (place is None or now is place):                  # set, and the one asked for
        hub.apply(lambda view: set_agents(view, None))                       # its row goes


def _withdraw(record: Recorder | None) -> None:
    """The claim opened for a view that did not open, withdrawn (nothing with no record)."""
    if record is not None:                                                   # the app keeps its own sessions
        record.withdraw_view()                                               # the claim before it is back


def _selected(sessions: Sessions, hub: ViewHub) -> Row | None:
    """The selected row as the last poll listed it; None with nothing selected, or a selection not listed."""
    key = hub.view.selected                                                  # the selection, which the view never moves
    return next((r for r in sessions.rows() if r.key == key), None) if key else None  # as listed
