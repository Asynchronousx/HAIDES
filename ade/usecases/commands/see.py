"""The commands that read («See»): open to any caller, never refused by the quiet period, and none of
them moves the selection.
"""
from __future__ import annotations

from typing import Awaitable, Callable, Mapping                              # who builds what; handlers

from ade.model.about import about_state                                      # the About panel's rows
from ade.model.command import Arg, Kind, Spec                                # an entry
from ade.model.session import Row                                            # the row a command names
from ade.model.source import LOGS                                            # the act asked of a CLI
from ade.model.state import ArtifactState, ItemState, StripState             # the answers' shapes
from ade.usecases.commands.table import Caller, Deps, Handler, Table, actionable, named_row  # the table
from ade.usecases.filepane import folded_file                                # the file a fold put away
from ade.usecases.history import history                                     # what was hidden
from ade.usecases.commands.windows import IN_ITS_WINDOW, links_of            # `link`: what a click would open
from ade.usecases.own import elsewhere, refuse_outside                       # outside the app; its refusal

FAMILY = "see"                                                               # this file's name in a stub's message
SESSION = Arg("session", "session", help="a session's id, a unique prefix of it, or its exact name")
PATH = Arg("path", "path", help="relative to the session's checkout")        # confined after resolving links
SPECS: tuple[Spec, ...] = (
    Spec("state", Kind.OPEN, (), "the whole state: rows, selection, tab, open file, wings, settings, who is driving"),
    Spec("commands", Kind.OPEN, (), "this table: every command with its kind, arguments and help"),
    Spec("diff", Kind.OPEN, (SESSION,), "a session's diff groups, with their counts"),
    Spec("file-diff", Kind.OPEN, (SESSION, PATH), "one file's diff: its lines with their numbers"),
    Spec("ls", Kind.OPEN, (SESSION, Arg("path", "path", False, help="left out: the session's folder")),
         "one directory of a session's folder"),
    Spec("file", Kind.OPEN, (SESSION, PATH), "a file's text, read-only"),
    Spec("artifacts", Kind.OPEN, (SESSION,), "the pages a session published"),
    Spec("subagents", Kind.OPEN, (SESSION,), "a session's subagents, with their marks"),
    Spec("subagent-items", Kind.OPEN, (SESSION, Arg("agent", "str")), "one subagent's transcript, readable"),
    Spec("logs", Kind.OPEN, (SESSION,), "a session's recent terminal output"),
    Spec("themes", Kind.OPEN, (), "the palettes on offer"),
    Spec("profiles", Kind.OPEN, (), "the terminal's colour profiles, and whether each can be imported"),
    Spec("fonts", Kind.OPEN, (), "the installed monospace families"),
    Spec("folded-file", Kind.OPEN, (), "the file the last fold put away, with its mode (diff or text); null when "
         "there is none or a file is open"),                                 # the edge peek's right edge
    Spec("worktrees", Kind.OPEN, (SESSION,), "the git worktrees of a session's repository, read now: its own first, "
         "the one its Files show marked"),                                   # the worktree switch's list
    Spec("history", Kind.OPEN, (), "the hidden sessions, the last hidden first (fifty at most), each with its first "
         "prompt's opening words"),                                          # the new-session panel's lower half
    Spec("link", Kind.OPEN, (Arg("text", "str", help="a string of the terminal's screen, as it stands"),
         IN_ITS_WINDOW),
         "what a click on that string would open (a file of the selected session's checkout, or an http or https "
         "address), or null; nothing is opened"),                            # the page underlines only these
    Spec("elsewhere", Kind.OPEN, (), "the listed sessions that run outside the app (another terminal, or started "
         "elsewhere), as the new-session panel draws them: not in the list until adopted"),  # the panel's last section
    Spec("about", Kind.OPEN, (), "the app's name, version, creator, repository and licence, from its own product "
         "files"),                                                           # the About panel; `ade about`
)
STAGE: Mapping[str, str] = {                                                 # each command's build label, one each
    **{spec.name: "3" for spec in SPECS},                                    # this family's label …
    "diff": "4C", "file-diff": "4C", "ls": "4D", "file": "4D",               # the diff and the files, until then «not built»
    "themes": "4E", "profiles": "4E", "fonts": "4E",                         # the settings
}
Bound = Callable[[Deps, Mapping[str, object]], Awaitable[object]]            # one handler, before `deps` is bound


async def _row(deps: Deps, args: Mapping[str, object]) -> Row:
    """The session the arguments name, from the last poll (the follow rule: never a row held from before)."""
    refuse_outside(deps.sessions, str(args["session"]))                      # own rows only
    return named_row(deps.sessions.shown_rows(), str(args["session"]))       # a drawn row's folder too


async def _artifacts(deps: Deps, args: Mapping[str, object]) -> object:
    """The pages a session published, as the page draws them."""
    pages = await deps.transcripts.artifacts(await _row(deps, args))         # from its transcript
    return [ArtifactState(title=a.title, url=a.url) for a in pages]          # title and link


async def _subagents(deps: Deps, args: Mapping[str, object]) -> object:
    """A session's subagents with their marks."""
    subs = await deps.transcripts.subagents(await _row(deps, args))          # from its files
    return [StripState(agent=s.agent, type=s.type, description=s.description, mark=s.mark.value,
                       elsewhere=s.elsewhere) for s in subs]                 # as the strip draws them


async def _items(deps: Deps, args: Mapping[str, object]) -> object:
    """One subagent's transcript, readable."""
    found = await deps.transcripts.subagent_items(await _row(deps, args), str(args["agent"]))  # its items
    return [ItemState(kind=i.kind, text=i.text, name=i.name) for i in found]  # as the view draws them


async def _logs(deps: Deps, args: Mapping[str, object]) -> object:
    """`claude logs <id>` of a background session, as written."""
    row = actionable(await _row(deps, args), LOGS, deps.sources)             # an interactive row has none
    result = await deps.sources.act(LOGS, row)                               # in its own folder
    return {"code": result.code, "stdout": result.stdout, "stderr": result.stderr}  # as written


HANDLERS: Mapping[str, Bound] = {                                            # name → one call of a use case
    "state": lambda deps, args: _now(deps.hub.state()),                      # the whole tree
    "diff": lambda deps, args: _then(_row(deps, args), deps.changes.groups),  # the two groups
    "file-diff": lambda deps, args: _then(_row(deps, args), lambda r: deps.changes.file_diff(r, str(args["path"]))),
    "ls": lambda deps, args: _then(_row(deps, args), lambda r: deps.tree.listing(r, str(args.get("path", "")))),
    "file": lambda deps, args: _then(_row(deps, args), lambda r: deps.tree.file_text(r, str(args["path"]))),
    "artifacts": _artifacts, "subagents": _subagents, "subagent-items": _items, "logs": _logs,
    "themes": lambda deps, args: _now(deps.settings.themes()),               # the palettes offered
    "profiles": lambda deps, args: deps.settings.profiles(),                 # the terminal's profiles
    "fonts": lambda deps, args: deps.settings.fonts(),                       # the monospace families
    "folded-file": lambda deps, args: _now(folded_file(deps.hub)),           # a read of the view
    "worktrees": lambda deps, args: _worktrees(deps, args),                  # the worktree switch's list
    "history": lambda deps, args: history(deps.sessions, deps.clock.now()),  # the last hidden first; none: no record
    "link": lambda deps, args: _link(deps, args),                            # what a click would open
    "elsewhere": lambda deps, args: _now(elsewhere(deps.sessions)),          # every listed row minus own
    "about": lambda deps, args: _about(deps),                                # the product's own files, read now
}


async def _now(value: object) -> object:
    """A value already at hand, as a handler's awaitable result."""
    return value                                                             # as it is


async def _then(row: Awaitable[Row], call: Callable[[Row], Awaitable[object]]) -> object:
    """Resolve the session, then make the one call on it."""
    return await call(await row)                                             # one use case, one row


def register(table: Table, deps: Deps) -> None:
    """Enter this family's commands. A handler resolves its session with `model.session.find_row` over
    `deps.sessions.rows()` and answers with a shape of `model.state`: `deps.hub.state()`, `table.listing()`,
    `deps.changes.groups`, `.file_diff`, `deps.tree.listing`, `.file_text`, `deps.transcripts.artifacts`,
    `.subagents`, `.subagent_items`, the source's `LOGS`, `deps.settings.themes`, `.profiles`, `.fonts`,
    `usecases.filepane.folded_file`, `model.about.about_state` of `deps.product.read()`. None of them moves the
    selection."""
    for spec in SPECS:                                                       # every command of the family
        if spec.name == "commands":                                          # the table itself
            table.register(spec, _listing(table))                            # what a managing session reads
        else:                                                                # one call of a use case
            table.register(spec, _bound(HANDLERS[spec.name], deps))          # with its collaborators


def _listing(table: Table) -> Handler:
    """The `commands` handler: the table's own listing."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Every command with its kind, arguments and help."""
        return table.listing()                                               # sorted by name
    return handler                                                           # registered


def _bound(fn: Bound, deps: Deps) -> Handler:
    """A handler of the table from `fn(deps, args)`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """One call of a use case; the caller makes no difference to a read."""
        return await fn(deps, args)                                          # the result, as a shape of model.state
    return handler                                                           # registered


async def _worktrees(deps: Deps, args: Mapping[str, object]) -> object:
    """`worktrees session`: the list read now (`Worktrees.listed`); for the selected session the
    pushed `panels.files` follows. Nothing is selected or changed."""
    if deps.worktrees is None:                                               # a backend built without the switch
        raise RuntimeError("worktrees: this backend reads no worktree list")  # said
    return await deps.worktrees.listed(await _row(deps, args))               # as read now


async def _link(deps: Deps, args: Mapping[str, object]) -> object:
    """`link text`: what a click on the string would do, with its one check (`Links.would_open`), nothing
    opened: a file of the checkout, an address, a path outside it that exists (`outside`), or None when both
    `open-link` and `reveal-link` would refuse it."""
    links = links_of(deps, args)                                             # as `open-link` reads it
    return await links.would_open(str(args["text"]))                         # file, browser, outside, or None


async def _about(deps: Deps) -> object:
    """`about`: the About panel's rows from the product's files, read now (`ProductFiles.read`); a file that cannot
    be read raises `ProductFileError`, which the table answers as a refusal with its text."""
    data = deps.product.read()                                               # both files, now
    return about_state(data.name, data.maintainer, data.repository, data.version, data.licence)  # the rows
