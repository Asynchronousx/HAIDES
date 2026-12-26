"""The commands of leading: the person's five (`lead-on`, `lead-off`, `lead-yes`, `lead-no`, `lead-words`), and the lead's three
(`lead`, `tell`, `read`), which answer with a text to read (`model.may` says who may call which). `lead-off` is the
lead's as well, for itself. What ends a leading by the person's hand answers with what goes on and what was dropped.
"""
from __future__ import annotations

from typing import Awaitable, Callable, Mapping                              # the arguments; a start

from ade.model.command import Arg, Kind, Spec                                # the entries
from ade.model.control import PICKED, by_itself                              # what the setting says
from ade.model.lead_end import gave_back                                     # what one that gives it back reads
from ade.model.lead_need import WORDS                                        # the kinds of question
from ade.model.orders import Order, State, title                             # what became of one; a session's name
from ade.model.source import source_of                                       # the lead's account
from ade.usecases.answers import answer_of                                   # what `read` prints
from ade.usecases.commands.table import Caller, Deps, Handler, Table, Via, named_row  # the collaborators
from ade.usecases.hiding import Hiding                                       # the app's own name for a session
from ade.usecases.input_text import InputText                                # a text for a session's input
from ade.usecases.lead import Lead                                           # who leads
from ade.usecases.lead_over import Ending                                    # the end of a leading
from ade.usecases.order_desk import OVER                                     # why nothing more is typed
from ade.usecases.own import refuse_outside                                  # own rows only
from ade.usecases.wanted_start import wanted_while                           # until its CLI is asked
from ade.usecases.which_started import which_started                         # one of several

FAMILY = "lead"                                                              # this file's name in a stub's message
SESSION = Arg("session", "session", help="a session's id, a unique prefix of it, or its exact name")
SPECS: tuple[Spec, ...] = (
    Spec("lead-on", Kind.PERSON, (SESSION,), "let a session lead the others, unless the setting `control` is off: it "
         "gives them work, reads their answers, starts more and does with the list what the person does, but deletes "
         "nothing; another one that leads ends"),
    Spec("lead-off", Kind.PERSON, (), "no session leads the others any more; those at work go on. The session that "
         "leads may give it back by this, when its person says so"),
    Spec("lead-yes", Kind.PERSON, (SESSION, Arg("kind", "choice", choices=tuple(WORDS), help="the question that was shown")),
         "yes to what is asked before the session that leads goes on with this one; refused when that is not asked now"),
    Spec("lead-words", Kind.PERSON, (SESSION,), "the first words for the session in front, which leads: the page puts "
         "them in its input and never sends them; refused as reference is", changes_view=True),
    Spec("lead-no", Kind.PERSON, (SESSION, Arg("kind", "choice", choices=tuple(WORDS), help="the question that was shown")),
         "no to it: what waited for that yes is dropped, and the session that leads is told"),
    Spec("lead", Kind.LEAD, (), "the other sessions, the commands and how the work goes round"),
    Spec("tell", Kind.LEAD, (Arg("session", "session", False, help="the session the order is for"),
                             Arg("text", "text", False, help="the order")),
         "give a session one order, its text on standard input or in a file of UTF-8 (`--file <path>`); it is typed when "
         "that session is at rest"),
    Spec("read", Kind.LEAD, (Arg("what", "str", False, help="an order's number, or a session"),),
         "the answer to an order, or the last answer of a session, whole, and what it changed"),
)
STAGE: Mapping[str, str] = {spec.name: "3" for spec in SPECS}                # one build label for the family
TELL_HELP = "tell: name a session and give the order on standard input, or with --file <path>. Nothing was typed."
EMPTY = "tell: the order for {name} has no words. Give it on standard input, or with --file <path>. Nothing was typed."
WHICH = ("start: {keys} began in that folder at the same moment, and HAIDES cannot tell which one has your task: read each "
         "with `haides read <session>`, then go on with the right one with `haides tell <session>`")
FORMER = f"{OVER}: HAIDES does not write here any more."                     # to one that leads no more
READ_HELP = "read: name an order's number or a session. Nothing was read."


def register(table: Table, deps: Deps) -> None:
    """Enter this family's commands."""
    handlers = {"lead-on": _on, "lead-off": _off, "lead-yes": _yes, "lead-no": _no, "lead-words": _words, "lead": _page, "tell": _tell,
                "read": _read}
    for spec in SPECS:
        table.register(spec, handlers[spec.name](deps))


def _lead(deps: Deps) -> Lead:
    """Who leads; refused in a backend built without it."""
    if deps.lead is None:
        raise RuntimeError("lead: this backend lets no session lead")
    return deps.lead


def _on(deps: Deps) -> Handler:
    """`lead-on session`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """It leads, or why not."""
        refuse_outside(deps.sessions, str(args["session"]))
        row = named_row(deps.sessions.shown_rows(), str(args["session"]))
        return {"lead": row.key, **await what_is_left(_lead(deps), await _lead(deps).lead_on(row))}
    return handler


async def what_is_left(lead: Lead, ending: Ending | None) -> dict[str, object]:
    """What the person is told of a leading that their press ended: `over`, the names of those that go on with what was
    typed (`finish`) and how many orders were `dropped`; nothing when none ended."""
    if ending is None:
        return {}
    left = await ending.left()
    return {"over": {"finish": list(lead.names(left)), "dropped": left.dropped}}


def _off(deps: Deps) -> Handler:
    """`lead-off`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Nobody leads. By the person's press the setting falls from any session to one that they pick, before anything
        else: another one would take it a moment later. A disk that refuses that is said once the leading is over."""
        lead, refused = _lead(deps), None
        if caller.via is not Via.PAGE:                                       # the one that leads, for itself
            ending = await lead.gives_back()
            left = await ending.left()
            return {"text": gave_back(lead.names(left), left.dropped)}
        falls = lead.led and by_itself(deps.settings.get().control)
        try:
            if falls:
                deps.settings.set_person_only("control", PICKED)
        except (ValueError, RuntimeError, OSError) as error:
            refused = error
        ending = await lead.lead_off()
        if refused is not None:
            raise RuntimeError(f"it leads no more, and no session takes it by itself while HAIDES is open, "
                               f"but the setting is not saved: {refused}") from refused
        return {"lead": None, "picked": falls, **await what_is_left(lead, ending)}
    return handler


def _yes(deps: Deps) -> Handler:
    """`lead-yes session kind`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The question of that session is answered, by its key: a name could be another's by now."""
        _lead(deps).yes(str(args["session"]), str(args["kind"]))
        return {"yes": args["session"]}
    return handler


def _no(deps: Deps) -> Handler:
    """`lead-no session kind`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The same question, answered with no."""
        _lead(deps).no(str(args["session"]), str(args["kind"]))
        return {"no": args["session"]}
    return handler


def _words(deps: Deps) -> Handler:
    """`lead-words session`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`{text}`, or why nothing is written there now."""
        inputs = InputText(deps.hub, deps.sources, deps.sessions, deps.changes)
        return await inputs.words(str(args["session"]), _lead(deps).words)
    return handler


def _page(deps: Deps) -> Handler:
    """`lead`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The page, for the one that leads or, where any may, for one that asks: the table has let nobody else in."""
        return {"text": _lead(deps).page_of(caller)}
    return handler


def _tell(deps: Deps) -> Handler:
    """`tell [session]`, its text on standard input."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The order's number, and what happened."""
        name, text = args.get("session"), str(args.get("text") or "")
        if name is None:                                                     # asked once, for the CLI to ask first
            return {"text": TELL_HELP}
        if not text.strip():                                                 # an empty file: told by the code too
            raise ValueError(EMPTY.format(name=name))
        refuse_outside(deps.sessions, str(name))
        row, desk = named_row(deps.sessions.shown_rows(), str(name)), _lead(deps).desk
        if row.key == desk.lead:
            raise ValueError("tell: that is you: name another session")
        order = await desk.give(row.key, text)
        if order.state is State.REFUSED:                                     # nothing was typed: the command failed
            raise ValueError(f"tell: {said_of(order)}")
        return {"text": said_of(order)}
    return handler


def said_of(order: Order) -> str:
    """What the lead reads of an order it has given."""
    if order.why == OVER:                                                    # it ended while the order was typed
        return f"order {order.number} was typed into {order.to}. {FORMER}"
    if order.state is State.WAITS:
        return f"order {order.number} for {order.to} waits: {order.why}\nEnd your turn: HAIDES types it when it can."
    if order.state is State.REFUSED:
        return f"order {order.number} for {order.to} was refused: {order.why}"
    return f"order {order.number} is typed into {order.to}. End your turn: HAIDES writes here when it is answered."


def _read(deps: Deps) -> Handler:
    """`read [order or session]`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The answer, whole."""
        what = str(args.get("what") or "")
        if not what:
            raise ValueError(READ_HELP)
        lead, desk = _lead(deps), _lead(deps).desk
        order = next((one for one in desk.orders() if str(one.number) == what), None) if len(what) < 5 else None
        asked = order is not None
        if not asked:
            refuse_outside(deps.sessions, what)
        row = named_row(deps.sessions.shown_rows(), order.to if asked else what)
        if (why := lead.not_now("read", {"session": row.key})) is not None:  # of another account: the person is asked
            raise ValueError(why)
        order = order or desk.last(row.key)
        text, ours = await answer_of(deps.sources.of(row.key), row, order, order and desk.mark(order.number), asked,
                                     lead.program())
        if ours:
            desk.read(order.number)
        return {"text": text}
    return handler


async def lead_starts(deps: Deps, args: Mapping[str, object],
                      start: Callable[[Mapping[str, object]], Awaitable[object]]) -> object:
    """A start of the session that leads: with an order for its first prompt, in its group, named by the first words of
    the task, on its own account when it names none; the table has asked the person about another one. `start` makes it,
    by the arguments it is given: nothing in them says how freely it works, which is as in the person's New session."""
    desk, task = _lead(deps).desk, str(args.get("prompt") or "")
    if args.get("unsigned"):                                                 # the person's word on an account
        raise ValueError("start: `unsigned` is the person's: start without it, or tell them that nobody is signed in there")
    text = desk.starting(task)                                               # or refused: no task, too many are open
    given = {**args, "prompt": text, "beside": args.get("beside") or desk.lead,
             "source": args.get("source") or source_of(desk.lead) or None}
    try:
        with wanted_while(desk.leads_on):                                    # the person's stop is before the launch
            said = await start(given)
    except BaseException:                                                    # nothing was started
        desk.not_started()
        raise
    key = said.get("key") if isinstance(said, Mapping) else None
    several = tuple(said.get("several") or ()) if isinstance(said, Mapping) else ()
    if several:                                                              # another one began there at that moment
        key = await which_started(several, text, deps.sessions, deps.sources)
    if key is None:                                                          # nobody can tell which
        desk.not_started()
        if several:
            keys = ", ".join(several)
            raise ValueError(f"start: one of {keys} began with your task. {FORMER}" if desk.over else WHICH.format(keys=keys))
        return said
    order = desk.started(str(key), text)
    await _named(deps, str(key), title(task))
    then = FORMER if order.why == OVER else "End your turn: HAIDES writes here when it is answered."
    return {"text": f"order {order.number} started {key}. {then}"}


async def _named(deps: Deps, key: str, name: str) -> None:
    """The new session is called by its task: its CLI would call it by HAIDES's own line."""
    row = next((one for one in deps.sessions.shown_rows() if one.key == key), None)
    try:
        if row is not None:
            await Hiding(deps.sessions, deps.lifecycle, deps.terminal, deps.hub, deps.wake).rename(row, name)
    except (ValueError, RuntimeError, OSError):                              # it runs all the same
        return
