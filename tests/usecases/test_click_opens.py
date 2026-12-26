"""A click gives a live terminal: `select … now` is the explicit
open of a background row, from a fresh read of the list made outside the lock, a session that is not running
included (it is woken). An arrow, or a caller's plain `select`, keeps the attach rule exactly: the rest, the fresh read,
never a restart. An interactive row is never attached; a row gone from the list, or a list that cannot be read, gives
its card and opens nothing.
"""
import asyncio                                                               # the use cases are async

from ade.model.command_line import CliError, CliResult, CommandLine          # a list read that fails
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page; an outside caller
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes

A, B, ASLEEP = "0000000a", "0000000b", "0000000c"                            # two live rows; one with no process
ELSEWHERE = "sid:00000000-0000-4000-8000-0000000000b1"                       # the interactive row's key
CALLER = Caller(Via.CONTROL, None, "a script")                               # an outside caller


def attaches(rig) -> "list[tuple[str, str]]":
    """(id, folder) of each pty attached, in order (`claude attach <id>` in its folder)."""
    return [(p.opened.argv[2], p.opened.cwd) for p in rig.ptys if p.opened and p.opened.argv[1] == "attach"]


def card_kind(rig) -> "str | None":
    """The kind of the pane's card as pushed, or None."""
    card = rig.hub.state()["terminal"]["card"]                               # as a page draws it
    return None if card is None else card["kind"]                            # its kind


async def click(rig, key: str) -> dict:
    """The page's `select … now`, as a click on a row sends it."""
    return await rig.table.call("select", {"session": key, "now": True}, PAGE_CALLER)  # its answer


def test_a_click_wakes_an_asleep_row_in_its_folder_as_listed_now(tmp_path):
    # Catches: a click on a session that is not running giving a card instead of a terminal, or an
    # attach in the folder the last poll held (the session moved with `/cd` since).
    async def body():
        asleep = entry(ASLEEP, pid=None, state="stopped")                    # in project-1 at the poll
        rig = Rig(tmp_path, [entry(A), asleep])                              # listed
        await rig.sessions.poll_once()                                       # the rows
        rig.join()                                                           # a page
        asleep["cwd"] = "/home/user/project-9"                               # it moved since the poll
        answer = await click(rig, ASLEEP)                                    # a click on its row
        assert answer["ok"] and attaches(rig) == [(ASLEEP, "/home/user/project-9")]  # woken, where it is now
        t = rig.hub.state()["terminal"]                                      # the pane, before the pty's first bytes
        assert (t["kind"], t["session"], t["card"]["kind"], t["note"]) == ("attach", ASLEEP, "attaching", None)
        rig.pty.emit(b"\x1b[0m")                                             # its first bytes
        t = rig.hub.state()["terminal"]                                      # the pane
        assert (t["kind"], t["session"], t["card"], t["note"]) == ("attach", ASLEEP, None, None)
    asyncio.run(body())


def test_an_arrow_or_a_callers_select_onto_the_same_row_opens_nothing(tmp_path):
    # Catches: the click's wake leaking into the attach rule (arrows, the rest, a caller's plain select).
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(ASLEEP, pid=None, state="stopped")])  # one live, one asleep
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # a page
        await rig.table.call("select", {"session": ASLEEP}, PAGE_CALLER)     # an arrow onto it
        await rig.clock.advance(1.0)                                         # well past the rest
        assert attaches(rig) == [] and card_kind(rig) == "asleep"            # passed over: its card
        await rig.table.call("select", {"session": A}, PAGE_CALLER)          # away …
        await rig.clock.advance(5.0)                                         # (no press: no quiet period)
        await rig.table.call("select", {"session": ASLEEP}, CALLER)          # … and a caller's select back
        await rig.clock.advance(1.0)                                         # rested
        assert [key for key, _ in attaches(rig)] == [A] and card_kind(rig) == "asleep"  # never woken by it
    asyncio.run(body())


def test_a_click_on_an_interactive_row_opens_nothing_and_says_elsewhere(tmp_path):
    # Catches: `claude attach` run for a session that lives in another terminal (never attachable).
    async def body():
        rig = Rig(tmp_path, [entry(A), interactive()])                       # a live row; an interactive one
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # a page
        await click(rig, ELSEWHERE)                                          # a click on it
        await rig.clock.advance(1.0)                                         # whatever time passes
        assert attaches(rig) == [] and card_kind(rig) == "elsewhere"         # its card, no pty
    asyncio.run(body())


def test_a_click_on_a_row_gone_from_the_list_or_with_the_list_unread_opens_nothing(tmp_path):
    # Catches: a click attaching on the strength of the last poll when the fresh read no longer lists the row (it
    # was deleted), or when the list cannot be read (attached on a guess).
    async def body():
        rig = Rig(tmp_path, [entry(A), entry(ASLEEP, pid=None, state="stopped")])  # listed at the poll
        await rig.sessions.poll_once()                                       # the rows
        rig.join()                                                           # a page
        rig.cli.entries = [entry(A)]                                         # deleted since the poll
        await click(rig, ASLEEP)                                             # a click on its row
        assert attaches(rig) == [] and card_kind(rig) == "not_listed"        # its card
        assert rig.hub.state()["terminal"]["card"]["title"] == f"{ASLEEP}, left selected, is not listed now"
        rig.cli.entries = [entry(A), entry(ASLEEP, pid=None, state="stopped")]  # listed again
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        rig.cli.list_error = CliError("made-up list failure", CliResult(line, 1, "", ""))  # but it fails
        await click(rig, ASLEEP)                                             # a click again
        assert attaches(rig) == [] and card_kind(rig) == "unread"            # never on a guess
    asyncio.run(body())


def test_a_click_on_an_asleep_row_overtaken_by_another_selection_never_opens_it(tmp_path):
    # Catches (for a wake): the click's fresh read holding the pane while the person moves on, then waking and
    # attaching the row the selection left; the person's next keys reach a session that is not selected.
    async def body():
        rig = Rig(tmp_path, [entry(ASLEEP, pid=None, state="stopped"), entry(B)])  # asleep A; live B
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # a page
        gate, original, slow = asyncio.Event(), rig.cli.list_raw, {"on": True}  # the click's read, held

        async def list_raw(cwd):
            """The click's read waits for the gate; B's are quick."""
            if slow["on"]:                                                   # the first read only
                slow["on"] = False                                           # the next ones are quick
                await gate.wait()                                            # held
            return await original(cwd)                                       # as listed
        rig.cli.list_raw = list_raw                                          # what the reads call
        clicked = asyncio.create_task(click(rig, ASLEEP))                    # a click on the asleep row
        await rig.settle()                                                   # its read under way
        assert rig.hub.view.selected == ASLEEP and card_kind(rig) == "attaching"  # said meanwhile
        await rig.table.call("select", {"session": B}, PAGE_CALLER)          # an arrow onto B
        gate.set()                                                           # the click's read ends
        await clicked                                                        # answered
        assert attaches(rig) == []                                           # the asleep row never opened
        await rig.clock.advance(0.4)                                         # B's rest
        assert [key for key, _ in attaches(rig)] == [B]                      # B's rule decided
    asyncio.run(body())


def test_a_click_on_a_running_row_attaches_at_once_with_no_rest(tmp_path):
    # Catches: a click waiting the rest like an arrow, where a click is the explicit open.
    async def body():
        rig = Rig(tmp_path, [entry(A)])                                      # one live session
        await rig.sessions.poll_once()                                       # listed
        rig.join()                                                           # a page
        await click(rig, A)                                                  # a click
        assert attaches(rig) == [(A, "/home/user/project-1")]                # at once: no clock moved
    asyncio.run(body())
