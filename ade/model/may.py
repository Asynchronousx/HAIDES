"""Who may call which command: the window, a terminal of the person's own, the session that leads the others, and any
other session. Pure. The table asks here before anything runs (`usecases/commands/table`): a rule that a session is only
told can be forgotten.

A call is a session's when its CLI's own variable stands in the environment it was made from, whichever CLI that is.
This is no wall against a program that runs as the person: it could call itself anything.
"""
from __future__ import annotations

from enum import Enum                                                        # who calls
from typing import Mapping, NamedTuple                                       # the lead's part of the table

from ade.model.command import Kind, Spec                                     # a command, and its kind


class Role(str, Enum):
    """Who calls."""
    WINDOW = "window"                                                        # the person, in HAIDES's window
    TERMINAL = "terminal"                                                    # the person's own shell, or a script
    LEAD = "lead"                                                            # the session that leads the others
    SESSION = "session"                                                      # any other one, of any CLI


LOOKS = frozenset({                                                          # what every session may call: it reads, or
    # it shows something in the window; none of these changes a session, a file, a setting or the list
    "about", "accounts", "artifacts", "commands", "diff", "elsewhere", "file", "file-diff", "file-formatted",
    "file-picture", "folded-file", "fonts", "history", "link", "logs", "ls", "models", "profiles", "start-choice", "state",
    "subagent-items", "subagents", "themes", "worktrees",                    # it reads
    "centre", "close-file", "collapse", "diff-unfold", "filter", "filter-clis", "filter-folder", "filter-source",
    "filter-leading", "filter-working", "fold", "next-waiting", "open-file", "open-link", "open-window", "redraw", "reveal-file",
    "reveal-link", "select", "show-subagent", "tab", "toggle-branch", "unfold", "wing", "worktree"})  # it shows


class Touch(NamedTuple):
    """What a command of the lead's does to the session it names."""
    ends: bool = False                                                       # its process, if only for a moment
    wakes: bool = False                                                      # one that does not run runs after it


LISTS = frozenset({                                                          # the lead's: it puts the list in order, or
    "group", "group-move", "group-set", "move", "pin", "rename", "ungroup",  # shows a session elsewhere: all of it can
    "back"})                                                                 # be taken back
TOUCHES: Mapping[str, Touch] = {                                             # the lead's too, once `usecases/lead_gate`
    "start": Touch(),                                                        # has nothing against it: on any account
    "stop": Touch(ends=True),
    "hide": Touch(ends=True),
    "restart": Touch(ends=True, wakes=True),                                 # and it wakes one that is asleep
    "carry": Touch(ends=True, wakes=True),                                   # to another account
    "restore": Touch(),                                                      # back in the list; it wakes nothing
    "out": Touch(wakes=True),                                                # a window of its own
    "select": Touch(wakes=True),                                             # with `open` or `now`; else it is a look
    "logs": Touch(),                                                         # what stands there, of any account
    "read": Touch(),                                                         # the same (`commands/lead`)
}
CONTENT = frozenset({                                                        # what these print is what stands in the
    "artifacts", "diff", "file", "file-diff", "file-formatted", "file-picture", "logs", "ls", "read", "subagent-items",
    "subagents", "worktrees"})                                               # session they name: `usecases/content_border`
IN_FRONT = frozenset({"folded-file", "link"})                                # and here in the one in front, or in its window
RIGHT = frozenset({"lead", "tell", "read", "lead-off", "start", *LISTS, *TOUCHES}) - {"logs"}  # only one that leads does these;
#                                                                              `select` among them where it opens one
AWAY = frozenset({"back", "out"})                                            # they take a session out of its window
# Never here: deleting and forgetting, who leads (but that the lead gives it back) and the setting for it, signing in and out, an account's own row, an
# answer to what a session asks (`trust`), Settings and how the window looks, shells, and what runs outside HAIDES.
# They are the person's
ONLY_LOOKS = ("a session may look and show. Only the one that leads the others changes them: tell the person, who lets "
              "a session lead with its sign in HAIDES's window")
NOT_ITSELF = "this is for the other sessions, never for yourself: tell the person if it is needed"
NOT_THE_LEAD = "this is the person's, also while you lead: tell them what you would change, and why"
ONLY_LEAD = ("only the session that leads the others does this. The person lets one lead with its sign in HAIDES's "
             "window")
ONLY_PERSON = "only the person does this, in HAIDES's window"
ASK_THEM = ": tell them what you need, and why"                              # what a session reads after it


def takes(name: str) -> bool:
    """Whether the command takes a session away from a person who works in it: it ends it, or moves it out of its window.
    From outside none does that under their hands (`usecases/lead_gate`)."""
    return name in AWAY or TOUCHES.get(name, Touch()).ends


def needs(name: str, args: Mapping[str, object]) -> bool:
    """Whether this call is one that a session needs the right to lead for, and takes it by where any session may: an
    order, an answer, what changes the list or another session. `lead`, and `tell` and `read` with nothing, only say how
    it is done; to give back what one has takes nothing."""
    if name == "tell":
        return args.get("session") is not None and bool(str(args.get("text") or "").strip())
    if name == "read":
        return bool(args.get("what"))
    if name == "select":                                                     # else it is a look
        return bool(args.get("open") or args.get("now"))
    return name in RIGHT and name not in ("lead", "lead-off")


def only_asks(name: str, args: Mapping[str, object]) -> bool:
    """Whether this call only asks how leading is done: `lead`, and `tell` and `read` with nothing."""
    return name in ("lead", "tell", "read") and not needs(name, args)


def refusal(role: Role, spec: Spec, itself: bool = False, told: bool = False) -> str | None:
    """Why the call is refused, or None. `itself`: the lead names itself; `told`: any session may lead, and this call only
    asks how it is done."""
    given = role is Role.LEAD and (spec.name in LISTS or spec.name in TOUCHES)  # its own part of the table
    if spec.kind is Kind.LEAD:                                               # an order, an answer
        return None if role is Role.LEAD or told and role is Role.SESSION else f"{spec.name}: {ONLY_LEAD}"
    if given and itself and TOUCHES.get(spec.name, Touch()).ends:            # it would end its own leading
        return f"{spec.name}: {NOT_ITSELF}"
    if given or role is Role.WINDOW or role is Role.LEAD and spec.name == "lead-off":  # it gives back its own
        return None
    if spec.kind is Kind.PERSON:                                             # deleting, who leads, signing in, settings
        return f"{spec.name}: {ONLY_PERSON}{'' if role is Role.TERMINAL else ASK_THEM}"
    if role is Role.TERMINAL or spec.name in LOOKS:                          # a person's hand, or nothing is changed
        return None
    return f"{spec.name}: {NOT_THE_LEAD if role is Role.LEAD else ONLY_LOOKS}"
