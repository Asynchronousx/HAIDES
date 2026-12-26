"""The commands that run sessions («Run sessions»): start, stop, restart, delete; hide, hide-all, restore and forget
(`usecases/hiding`); adopt (`usecases/own`); first-offer (`usecases/first_offer`). `delete`, `forget`, `forget-all`,
`hide-all` and `first-offer` are a person's, and the others go by who calls (`model/may`); the stated differences
between a person and a caller are decided from the caller record. A session outside the app is refused to every command
that names one (`usecases.own.refuse_outside`) but `adopt`. The new-session panel's past conversations: `resumable`
lists a folder's, `resume` continues one, `trust` runs one Claude Code refused for its folder in the pane, where it
asks; all a person's (the listing reads any conversation's opening words). Its last row: `agent-view` opens Claude
Code's agent view in the pane (`usecases/agent_view`), a person's (a view that dispatches sessions, driven by the
person's keys alone); the view then keeps a row at the top of the list, which `agent-view-close` removes, a person's
too.
"""
from __future__ import annotations

from contextlib import nullcontext                                           # where no session moves
from typing import Mapping                                                   # who builds what

from ade.model.acted import Started, folder_path, said                       # how a start ended; a folder; words
from ade.usecases.agent_view import close_agent_view, follow_ends, open_agent_view  # the agent view; its row
from ade.adapters.source_port import SessionSource                           # the CLI a session starts on
from ade.model.command import Arg, Kind, Spec, one_of                        # an entry; a word of a list
from ade.model.command_line import CliResult                                 # a command's outcome
from ade.model.first_offer import ADD, LATER                                 # the two answers to the first start's offer
from ade.model.record import HIDDEN                                          # a conversation the history holds
from ade.model.session import Row, SessionNameError, find_row                # a session, by its name
from ade.model.session_name import shown_name                                # what the list calls it
from ade.model.settings import AUTO, EFFORTS, MODELS                         # a start's two closed lists, and «auto»
from ade.model.source import DEFAULT, DELETE, RESTART, STOP, conversation_of, own_row, source_of, split_key  # whose
from ade.model.trust import NotTrusted                                       # a resume refused for its folder
from ade.model.view_state import view_state                                  # `restore`'s answer
from ade.usecases.commands.lead import lead_starts                           # a start of the one that leads
from ade.usecases.commands.table import Caller, Deps, Handler, Table, Via, actionable, named_row  # the table
from ade.usecases.first_offer import GONE                                    # nothing is offered
from ade.usecases.hiding import Hiding                                       # hide, restore, forget
from ade.usecases.own import adopt, refuse_acts                              # one adopted; its refusal
from ade.usecases.pane_held import is_held                                   # a CLI whose terminals the app keeps
from ade.usecases.removal import clear_aside                                 # what was set aside of one deleted
from ade.usecases.record import Recorder                                     # the reader of past conversations
from ade.usecases.start_held import start_held                               # a start on such a CLI

FAMILY = "run"                                                               # this file's name in a stub's message
SESSION = Arg("session", "session", help="a session's id, a unique prefix of it, or its exact name")
CONVERSATION = Arg("session_id", "str", help="the conversation's id of a hidden session, as the history lists it")
CHOSEN = Arg("folder", "path", help="the folder chosen in the new-session panel")
PAST = Arg("session_id", "str", help="the conversation's id, as `resumable` lists it")
SOURCE = Arg("source", "str", False, help="which account, by its name or its id as `accounts` lists them; left out: "
             "the one the app runs on")
SPECS: tuple[Spec, ...] = (
    Spec("start", Kind.OPEN, (Arg("folder", "path", help="where the session runs; its edits are in place, unless it "
             "is given a worktree"),
         Arg("prompt", "str", False, help="its first prompt"), Arg("select", "bool", False, help="then select it"),
         Arg("model", "choice", False, (AUTO, *MODELS), help="the model it runs; auto: its CLI's own default; left "
             "out: the person's last choice on that account; for another CLI one of those `models` lists", open=True),
         Arg("effort", "choice", False, (AUTO, *EFFORTS), help="its effort; auto: its CLI's own default; left out: "
             "the person's last choice on that account; for another CLI one of those `models` lists with it",
             open=True), SOURCE,                                             # both judged by the source
         Arg("worktree", "bool", False, help="give it a Git worktree of its own, which its CLI makes, so that its edits "
             "are not in the folder; the folder must be in a repository, and the CLI must know how"),
         Arg("unsigned", "bool", False, help="start though its CLI says that nobody is signed in, for an account that "
             "works with a key of your own; kept with the account, which is then asked for no sign-in"),
         Arg("beside", "str", False, help="a session of the list: when it is in a group, the new one joins it, right "
             "under that one")),
         "start a background session", view_if="select"),                    # what is new comes last: read by place
    Spec("stop", Kind.OPEN, (SESSION,), "stop a session's process; its conversation is kept"),
    Spec("restart", Kind.OPEN, (SESSION,), "restart a session, running or not", twice="restart"),
    Spec("delete", Kind.PERSON, (SESSION,), "delete a session; a refusal is shown as its CLI wrote it",
         twice="delete"),
    Spec("hide", Kind.OPEN, (SESSION,), "take a session out of the list, stopping it when the app runs it; the history "
         "brings it back", changes_view=True, twice="hide"),                 # the key `d` pressed twice
    Spec("hide-all", Kind.PERSON, (), "take every session the list draws out of it, as `hide` takes one: all of them "
         "first, then those the app runs are stopped; one whose stop fails is kept and said", changes_view=True,
         twice="hide all"),
    Spec("restore", Kind.OPEN, (CONVERSATION,), "bring a hidden session back into the list and select it; one that "
         "does not run is woken for a person alone", changes_view=True),  # the history's ↵
    Spec("adopt", Kind.OPEN, (SESSION,), "open in the app a listed session that runs outside it (`elsewhere` lists "
         "them): it joins the list for good and is selected as an arrow selects", changes_view=True),  # made own
    Spec("first-offer", Kind.PERSON, (Arg("answer", "choice", choices=(ADD, LATER), help="add: all of them join the list; "
         "not-now: none does"),), "answer the first start's one offer to bring in the sessions that run outside the app; the "
         "selection stays, and it is never offered again"),                  # the line in the bar
    Spec("forget", Kind.PERSON, (CONVERSATION,), "forget a hidden session for good: its CLI's own delete first when "
         "it lists it; no conversation's file is deleted", twice="forget"),  # the history's control
    Spec("forget-all", Kind.PERSON, (Arg("session_ids", "names", False, help="those of them to forget, as the history "
         "named them; left out: as many as it lists now"),), "forget for good every hidden session the history lists, "
         "one after the other, "
         "as `forget` does; one its CLI refuses to delete is kept and said, the rest go on",
         twice="forget all"),                                                # the history's head
    Spec("resumable", Kind.PERSON, (CHOSEN, SOURCE), "the folder's past conversations on an account, newest first (fifty "
         "at most), each with its first prompt's opening words, and what was not searched or could not be read"),
    Spec("resume", Kind.PERSON, (PAST, CHOSEN), "continue a past conversation of the folder in the background, made "
         "the app's own and selected; one the app hides is restored as the history restores it", changes_view=True),
    Spec("trust", Kind.PERSON, (PAST, CHOSEN), "after a resume Claude Code refused for its folder («Workspace not "
         "trusted»): run that resume in the pane, where Claude Code asks whether to trust the folder and the person "
         "answers; then it is made the app's own and selected", changes_view=True),  # the offer's press, never ↵
    Spec("agent-view", Kind.PERSON, (CHOSEN, Arg("model", "choice", False, MODELS, help="the model of the sessions it "
         "dispatches; left out: no flag"), Arg("effort", "choice", False, EFFORTS, help="their effort; left out: no "
         "flag")), "open Claude Code's agent view in the pane, in the folder: every background session, in Claude "
         "Code's own list"),                                                 # the panel's last row
    Spec("agent-view-close", Kind.PERSON, (), "remove Claude Code's agent view's row from the list: the view closes "
         "when the pane runs it, and the pane goes to the selected session", twice="remove"),  # the row's trash, pressed twice
)
STAGE: Mapping[str, str] = {spec.name: "3" for spec in SPECS}                # one build label for the family


def register(table: Table, deps: Deps) -> None:
    """Enter this family's commands. `start` from `Via.PAGE` is `deps.lifecycle.start_for_person` (it runs in the
    pane and is never refused by the cap); from `Via.CONTROL` it is `start_for_caller` with the caller's label.
    `stop`, `restart`, `delete` call the same `deps.lifecycle` method for both; a person's delete was confirmed
    by the page before it was sent."""
    handlers = {"start": _start, "stop": _stop, "restart": _restart, "delete": _delete,  # one each
                "hide": _hide, "restore": _restore, "forget": _forget,       # the history's three
                "hide-all": _hide_all,                                       # the edit mode's head control
                "forget-all": _forget_all,                                   # the history cleared in one go
                "adopt": _adopt,                                             # a session from outside made own
                "first-offer": _first_offer,                                 # all of those, at the first start
                "resumable": _resumable, "resume": _resume,                  # the panel's past conversations
                "trust": _trust,                                             # a refused resume's offer
                "agent-view": _agent_view,                                   # the panel's last row
                "agent-view-close": _agent_view_close}                       # its row's trash
    for spec in SPECS:                                                       # every command of the family
        table.register(spec, handlers[spec.name](deps))                      # bound to its collaborators


def _started(started: Started) -> object:
    """A start's answer: the new session's id and sessionId; several: their keys; none: its text as an error."""
    if started.row is not None:                                              # the one new session
        r = started.row                                                      # its fields
        return {"key": r.key, "id": r.id, "session_id": conversation_of(r), "name": r.name, "cwd": r.cwd,
                "selected": started.selected, "note": started.note}          # whether it was selected, and why not
    if started.several:                                                      # several at once: none selected
        return {"key": None, "several": [r.key for r in started.several]}    # the caller tells them apart
    if started.trust is not None:                                            # refused for its folder
        raise NotTrusted(started.error or "not resumed", started.trust)      # its words; the offer apart
    raise RuntimeError(started.error or "not started")                       # the launch's own text, as written


def _whose(deps: Deps, named: object, caller: Caller) -> str:
    """The key of the source a start runs on: the one it names. With none named the person's own runs on the default
    account they chose, and a session's on the one the app runs on, as ever."""
    if named is not None:                                                    # "" is the first account
        return deps.sources.named(str(named))                                # or no such name
    return DEFAULT if caller.is_session or deps.last_starts is None else deps.last_starts.default()


def _closed(source: SessionSource, choice: Mapping[str, object]) -> None:
    """Refused in the table's own words, before anything runs, when the model or the effort is not in the list of a
    source whose sessions open by a line (`Capabilities`). One that has said none yet judges its CLI's words itself."""
    can = source.source.can                                                  # what it declares
    for name, words in (("model", can.models), ("effort", can.efforts)):     # `auto` with each
        if choice[name] is not None and can.models:                          # None: left out
            one_of("start", name, (AUTO, *words), choice[name])              # or `ArgError`


def _start(deps: Deps) -> Handler:
    """`start folder [prompt] [select] [model] [effort] [source] [worktree] [unsigned] [beside]`: a person's in the
    pane, a caller's without a pty; a model or an effort left out is the person's last choice there; `auto` reaches the
    use case as the word, which `model.settings.start_choice` turns into no value; `source` names the account, left out
    as `_whose` says."""
    async def started(args: Mapping[str, object], caller: Caller) -> object:
        """The same launch line either way; only a caller is capped, only a caller's start may not select."""
        folder, prompt = str(args["folder"]), args.get("prompt")             # where, and the first prompt
        choice = {"model": args.get("model"), "effort": args.get("effort")}  # None: left out; `auto` as it is
        key, person = _whose(deps, args.get("source"), caller), caller.via is Via.PAGE  # the account, or no such name
        select, tree = bool(args.get("select", False)), bool(args.get("worktree", False))  # a caller's wish; anyone's
        if tree:                                                             # or refused, before anything runs
            await _with_tree(deps, key, folder)
        if args.get("unsigned"):                                             # the person's word on the account
            await _unsigned(deps, key)                                       # kept first, or refused
        near = _beside(deps, args.get("beside"))                             # the one it is asked from, or None
        if is_held(deps.sources.of(key)):                                    # in a terminal of its own, not in the pane
            return _started(await start_held(
                source_of(key), folder, prompt, sources=deps.sources, lifecycle=deps.lifecycle, sessions=deps.sessions,
                settings=deps.settings, hub=deps.hub, log=deps.log, caller=None if person else caller.label,
                select=select, **choice, trees=deps.own_trees if tree else None, beside=near))  # with the CLI's own words for a model
        _closed(deps.sources.of(key), choice)                                # a word of its list, or refused
        if person:                                                           # in the pane
            return _started(await deps.lifecycle.start_for_person(folder, prompt, **choice, key=key, own_tree=tree,
                                                                  beside=near))
        return _started(await deps.lifecycle.start_for_caller(folder, prompt, select, caller.label, **choice, key=key,
                                                              own_tree=tree, beside=near))

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """A start of the session that leads is an order; any other is what it was."""
        if _leads(deps, caller):
            return await lead_starts(deps, args, lambda given: started(given, caller))
        return await started(args, caller)
    return handler                                                           # registered


def _beside(deps: Deps, named: object) -> str | None:
    """The conversation of the session a start is asked from; None for none, or one that is not in the list any more: the
    start goes on, in no group."""
    try:
        return conversation_of(find_row(deps.sessions.shown_rows(), str(named))) if named else None  # as groups name it
    except SessionNameError:                                                 # gone meanwhile
        return None                                                          # nothing to say


async def _unsigned(deps: Deps, key: str) -> None:
    """The account that `key` names is used with nobody signed in from now on (`Accounts.use_unsigned`), or refused."""
    if deps.accounts is None:                                                # built without the list
        raise RuntimeError("start: this backend keeps no list of accounts")  # said
    await deps.accounts.use_unsigned(source_of(key), True)                   # once: said again, nothing is written


async def _with_tree(deps: Deps, key: str, folder: str) -> None:
    """Refused in words, before anything runs, unless a session of the source `key` names can have a worktree of its own
    in `folder` (`OwnTrees.checked`)."""
    if deps.own_trees is None:                                               # built without them
        raise RuntimeError("start: this backend gives no session a worktree")  # said
    where = await deps.lifecycle.resolve_path(folder_path(folder, deps.hub.host))  # links followed
    await deps.own_trees.checked(deps.sources.of(key).source, where)


def _result(result: CliResult) -> object:
    """A command's outcome, as written; a failure (a code other than 0, or no answer in time) is an error with
    Claude Code's own words, never `ok: true`."""
    if result.code != 0:                                                     # refused, failed or silent
        raise RuntimeError(said(result))                                     # its text, as written
    return {"code": result.code, "stdout": result.stdout, "stderr": result.stderr}  # never rephrased


def _stop(deps: Deps) -> Handler:
    """`stop session`: only while its process lives."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`claude stop <id>` in its folder."""
        refuse_acts(deps.sessions, str(args["session"]))                     # own rows only, and none that moves
        row = actionable(named_row(deps.sessions.rows(), str(args["session"])), STOP, deps.sources)  # a live one
        await _asks(deps, caller, "stop it again", row, shells=False)        # its shells stay
        # The person's: the lead asks them before it wakes it, from this moment on. The lead's own is no word of theirs.
        with (deps.stopped.by_lead if _leads(deps, caller) else deps.stopped.by_person)(row.key):
            return _result(await deps.lifecycle.stop(row))
    return handler                                                           # registered


def _restart(deps: Deps) -> Handler:
    """`restart session`: running or not."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`claude respawn <id>` in its folder."""
        refuse_acts(deps.sessions, str(args["session"]))                     # own rows only, and none that moves
        if _leads(deps, caller) and (asleep := _asleep(deps, str(args["session"]))) is not None:
            deps.wake.wake(asleep)                                           # as a click on it does
            return {"text": f"{asleep.key} wakes up. Give it work with `haides tell {asleep.key}`"}
        row = actionable(named_row(deps.sessions.rows(), str(args["session"])), RESTART, deps.sources)  # background
        await _asks(deps, caller, "restart it again", row, shells=False)     # its shells stay
        if not _leads(deps, caller):                                         # the person's word: orders wake it again
            deps.stopped.wakes(row.key)
        if deps.carrying is not None and deps.carrying.renews(row, restart=True):  # its CLI has nothing of it yet
            return {"key": (await deps.carrying.again(row)).key}             # begun anew: the row in its place
        person = deps.lead is None or not deps.lead.is_lead(caller)          # a second press is a person's word alone
        return _result(await deps.lifecycle.restart(row, person))            # as written
    return handler                                                           # registered


async def _asks(deps: Deps, caller: Caller, again: str, *rows: Row, **what: bool) -> None:
    """Refused in words, the first time a person asks and each time another session does, where the act would throw away
    what nothing brings back (`usecases/thrown_away`)."""
    if deps.thrown is not None:
        await deps.thrown.refuse(again, rows, person=not caller.is_session, **what)


def _leads(deps: Deps, caller: Caller) -> bool:
    """Whether the session that leads the others calls."""
    return deps.lead is not None and deps.lead.is_lead(caller)


def _asleep(deps: Deps, name: str) -> Row | None:
    """The session of that name, when it stands in the app's record alone and can be taken up again."""
    row = next((one for one in deps.sessions.shown_rows() if one.recorded and name in (one.key, shown_name(one))), None)
    return row if row is not None and deps.wake is not None and deps.lifecycle.offers(row, "resume") else None


def _delete(deps: Deps) -> Handler:
    """`delete session`: Claude Code's safe delete; a refusal is answered as Claude Code wrote it."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`claude rm <id>` and one read of the list; nothing further, whatever it says."""
        refuse_acts(deps.sessions, str(args["session"]))                     # own rows only, and none that moves
        row = actionable(named_row(deps.sessions.rows(), str(args["session"])), DELETE, deps.sources)  # background
        await _asks(deps, caller, "delete it again", row)
        async with nullcontext(row.key) if deps.carrying is None else deps.carrying.deleting(row.key) as key:
            if key != row.key:                                               # it went to another account just before
                row = actionable(named_row(deps.sessions.rows(), key), DELETE, deps.sources)
            done = await deps.lifecycle.delete(row)                          # one command, one read
        if not done.deleted:                                                 # refused, or not known to be gone
            raise RuntimeError(done.message)                                 # its message, as written
        left = await clear_aside(deps.sources.of(row.key), own_row(row).session_id)  # and what was set aside of it
        return {"deleted": True, "message": done.message + left}             # gone from the list
    return handler                                                           # registered


def _hiding(deps: Deps) -> Hiding:
    """The hiding use case over the table's collaborators (it keeps no state of its own)."""
    return Hiding(deps.sessions, deps.lifecycle, deps.terminal, deps.hub, deps.wake)  # one per handler


def _hide(deps: Deps) -> Handler:
    """`hide session` (the key `d` pressed twice): named in what is drawn, an asleep row included."""
    hiding = _hiding(deps)                                                   # the use case

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Stopped when the app runs it, marked hidden first; refused in Claude Code's words when the stop fails."""
        refuse_acts(deps.sessions, str(args["session"]))                     # own rows only, and none that moves
        row = named_row(deps.sessions.shown_rows(), str(args["session"]))    # a drawn row too
        await _asks(deps, caller, "hide it again", row)
        if not _leads(deps, caller):
            return await hiding.hide(row)
        with deps.stopped.by_lead(row.key):                                  # the lead may bring it back and wake it
            return await hiding.hide(row)
    return handler                                                           # registered


def _hide_all(deps: Deps) -> Handler:
    """`hide-all` (the edit mode's head control pressed twice): a person's; the rows the list draws, read once."""
    hiding = _hiding(deps)                                                   # one per backend: one run at a time

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Every drawn session row hidden; what was hidden and what was refused or failed, by key."""
        await _asks(deps, caller, "hide all again", *hiding.takes())         # one question for all of them
        return await hiding.hide_all()                                       # marked, then stopped
    return handler                                                           # registered


def _restore(deps: Deps) -> Handler:
    """`restore session_id` (the history's ↵): an asleep one is woken by a person only."""
    hiding = _hiding(deps)                                                   # the use case

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Back in the list, selected, opened as a click opens it; the view as pushed."""
        return view_state(await hiding.restore(str(args["session_id"]), outside=caller.via is Via.CONTROL))
    return handler                                                           # registered


def _adopt(deps: Deps) -> Handler:
    """`adopt session`: a listed session outside the app made the app's own
    (`usecases.own.adopt`); open to any caller (every function reachable from another session), refused to one inside
    the quiet period by the table (`changes_view`)."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Own, drawn at its place, selected as an arrow selects; the view as pushed."""
        return view_state(await adopt(deps.sessions, deps.hub, deps.terminal, str(args["session"])))
    return handler                                                           # registered


def _first_offer(deps: Deps) -> Handler:
    """`first-offer answer`: the person's answer to the first start's offer (`usecases.first_offer`)."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """How many joined the list, and what the line says after it."""
        if deps.first_offer is None:                                         # built without it
            raise ValueError(GONE)                                           # as when nothing is offered
        return await deps.first_offer.answer(args["answer"] == ADD)          # all of them, or none
    return handler                                                           # registered


def _forget(deps: Deps) -> Handler:
    """`forget session_id` (the history's control pressed twice): a person's."""
    hiding = _hiding(deps)                                                   # the use case

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Dropped from the record; Claude Code's delete first when it lists it."""
        return await hiding.forget(str(args["session_id"]))                  # what was done
    return handler                                                           # registered


def _forget_all(deps: Deps) -> Handler:
    """`forget-all` (the history's head control pressed twice): a person's."""
    hiding = _hiding(deps)                                                   # the use case

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The hidden entries the panel listed, forgotten; what was forgotten, what Claude Code refused, how many stay."""
        return await hiding.forget_all(args.get("session_ids"))              # one after the other
    return handler                                                           # registered


def _record(deps: Deps, name: str, conversation: str = DEFAULT) -> Recorder:
    """The app's record of the source `conversation` names (none given: the default one), which holds the reader of its
    history; a refusal in words when the backend keeps none."""
    record = deps.sessions.record_of(conversation)                           # built by the launcher
    if record is None:                                                       # nothing to read through
        raise RuntimeError(f"{name}: this backend keeps no record of sessions: nothing was done")  # said
    return record                                                            # to ask


def _resumable(deps: Deps) -> Handler:
    """`resumable folder [source]` (the new-session panel, once a folder is chosen): `Recorder.resumable` of that
    account, the folder and the home resolved by `Lifecycle.resolve_path`; the conversations that a row holds, of any
    account of its CLI, left out (`usecases.one_alive`).
    Nothing is resumed."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The rows, newest first, and the dim line."""
        whose = deps.sources.named(args.get("source"))                       # the account, or no such name
        record = _record(deps, "resumable", whose)                           # the reader's holder
        held = await deps.lifecycle.one_alive.held(whose)                    # its rows open those
        return await record.resumable(str(args["folder"]), held, deps.lifecycle.resolve_path, deps.hub.host)
    return handler                                                           # registered


def _resume(deps: Deps) -> Handler:
    """`resume session_id folder` (↵ or a press on a row of the panel's past conversations): one the app hides goes
    through the history's restore (one path to one conversation); a conversation a row holds is refused; any other
    is `Lifecycle.resume_for_person` in the folder, with the app's label for it when it keeps one."""
    hiding = _hiding(deps)                                                   # the history's restore

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Restored, or resumed and selected; refused in words."""
        session_id, folder = str(args["session_id"]), str(args["folder"])    # which, and where
        entry = _record(deps, "resume", session_id).entry(split_key(session_id)[1])  # the app's entry for it, if any
        if entry is not None and entry.state == HIDDEN:                      # the history holds it
            view = await hiding.restore(session_id, outside=caller.via is Via.CONTROL)  # exactly as the history does
            return {"key": view.selected, "session_id": session_id, "restored": True}  # back in the list, selected
        if split_key(session_id)[1] in await deps.lifecycle.one_alive.held(session_id):  # listed, or drawn asleep
            raise ValueError(f"resume: {session_id} is in the list now: its row opens it; nothing was resumed")
        label = entry.label if entry is not None else None                   # `--name`, as a wake passes it
        return _started(await deps.lifecycle.resume_for_person(session_id, folder, label))  # the row, or its words
    return handler                                                           # registered


def _trust(deps: Deps) -> Handler:
    """`trust session_id folder` (a press on the offer of a resume refused for its folder, in the new-session panel
    or on a bring's or a wake's card; never ↵): a conversation its CLI lists now is refused; any other, the one of a
    row that sleeps included (its own card offers this), is `Lifecycle.trust_and_resume` in the folder, with the app's
    label for it when it keeps one."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Resumed and selected; refused in words (a «no» to Claude Code's question included)."""
        session_id, folder = str(args["session_id"]), str(args["folder"])    # which, and where
        native = split_key(session_id)[1]                                    # as its CLI calls it
        if any(row.session_id == native for row in deps.sessions.rows_of(session_id)):  # running, here or elsewhere
            raise ValueError(f"trust: {session_id} is in the list now: its row opens it; nothing was resumed")
        entry = _record(deps, "trust", session_id).entry(split_key(session_id)[1])  # the app's entry for it, if any
        label = entry.label if entry is not None else None                   # `--name`, as a resume passes it
        return _started(await deps.lifecycle.trust_and_resume(session_id, folder, label))  # the row, or its words
    return handler                                                           # registered


def _agent_view(deps: Deps) -> Handler:
    """`agent-view folder [model] [effort]` (↵ or a press on the new-session panel's last row, or on the view's row):
    `usecases.agent_view.open_agent_view` over the table's collaborators; a model or an effort left out: no flag.
    Built once per backend: the view's own end is followed from here (`follow_ends`), its row cleared by it."""
    follow_ends(deps.hub, deps.clock)                                        # the place goes with the program's end
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Open in the pane once its pty is open; refused in words."""
        return await open_agent_view(str(args["folder"]), args.get("model"), args.get("effort"),  # where, and what
                                     terminal=deps.terminal, sources=deps.sources, lifecycle=deps.lifecycle,
                                     settings=deps.settings, sessions=deps.sessions, hub=deps.hub)  # the table's
    return handler                                                           # registered


def _agent_view_close(deps: Deps) -> Handler:
    """`agent-view-close` (the view's row's trash, pressed twice in the edit mode): `close_agent_view`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`{"closed": true}` when a row was removed, `{"closed": false}` with none."""
        return await close_agent_view(terminal=deps.terminal, sessions=deps.sessions, hub=deps.hub)  # the table's
    return handler                                                           # registered
