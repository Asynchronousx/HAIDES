"""Two lists read side by side: a source that fails, or does not answer, costs its own rows and nothing of the other's;
a source that knows its sessions at once is read when it says so. Would catch: every session gone from the window
because one CLI is broken or slow, two sessions of the same id taken for one, or a list read again and again.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # each of the two failing in turn

from ade import launcher                                                     # the start and the end
from ade.model.command_line import CliError, CliResult, CommandLine          # a list that fails
from ade.model.source import READ_WITHIN_S                                   # how long a read may take
from ade.model.view import select                                            # a row selected
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.fakes.source import FakeSource                                    # one that joins later
from tests.usecases.test_seen import asks, on_screen, talk                  # a question, and a page that shows it
from tests.usecases.two_rig import (A, APPROVAL, B, OTHER, WORKING, YOUR_TURN, both, drawn, entry, interactive, its,
                                    read, there)                             # the two lists

FAILED = CliError("made-up failure", CliResult(CommandLine(("made-up",), "/"), 1, "", "made-up words"))
UNANSWERED = "Made-up CLI: Made-up CLI did not list its sessions within 45 s"  # as the bar says it


def problem(rig) -> "str | None":
    """What the bar says of the lists, or None."""
    said = rig.hub.state()["rows_problem"]                                   # as pushed
    return None if said is None else said["message"]                         # in words


def test_two_sessions_of_one_id_and_one_conversation_stay_two(tmp_path):
    """The same short id, the same conversation: two rows, each its own source's; what asks for one finds that one."""
    async def case():
        rig, _other = both(tmp_path, [entry(A), entry(B)], there(A, **WORKING))  # a copied folder
        await read(rig)
        await rig.table.call("select", {"session": A}, PAGE_CALLER)          # the short id both have
        return rig, rig.hub.view.selected
    rig, selected = asyncio.run(case())
    assert drawn(rig) == [B, A, its(A)] and selected == A                    # by start, then by key; Claude Code's
    assert {r.key: r.cwd for r in rig.sessions.rows() if r.session_id == rig.row(A).session_id} == {
        A: "/home/user/project-1", its(A): "/home/user/project-2"}           # one conversation, two sessions
    assert [r.key for r in rig.sessions.rows_of(its(A))] == [its(A)] and len(rig.sessions.rows_of()) == 2


@pytest.mark.parametrize("broken, says, left", [
    (OTHER, "Made-up CLI: made-up failure", [B, A]),                         # whose list it is, named
    ("", "made-up failure", [its(B)]),                                       # Claude Code's words, as ever
])
def test_a_list_that_fails_costs_its_own_rows_alone(tmp_path, broken, says, left):
    """Its rows go, as they always did when a list failed; the other's stay, and both are there once it reads again."""
    async def case():
        rig, other = both(tmp_path, [entry(A), entry(B)], there(B))
        await rig.sessions.load_record()                                     # as a start does
        await read(rig)
        fails = other if broken else rig.cli                                 # which one
        setattr(fails, "error" if broken else "list_error", FAILED)          # broken from now on
        await read(rig)
        during, record = (drawn(rig), problem(rig), rig.sessions.unread(its(B)), rig.sessions.unread(A)), dict(
            rig.adapters.record.record.entries)                              # what a page says; what is kept
        setattr(fails, "error" if broken else "list_error", None)            # it answers again
        await read(rig)
        return during, record, drawn(rig), problem(rig), rig.log.events
    during, record, after, said, events = asyncio.run(case())
    assert during == (left, says, bool(broken), not broken) and len(record) == 2  # and nothing of the record
    assert after == [B, its(B), A] and said is None                          # all of them, nothing to say
    logged = [fields.get("name") for kind, fields in events if kind == "list.failed"]
    assert logged == ["Made-up CLI" if broken else None]                     # its label; the first one's line as ever


def test_a_cli_that_does_not_answer_holds_up_nobody_and_is_given_up(tmp_path):
    """The start does not wait for it; the other list goes on; after its time the read is ended and said."""
    async def case():
        rig, other = both(tmp_path, [entry(A)], there(B))
        other.held = asyncio.Event()                                         # it does not answer
        await launcher.start(rig.backend)                                    # with both
        first = drawn(rig), problem(rig)                                     # Claude Code's rows are there
        await rig.settle()                                                   # the other's first read began
        rig.cli.entries = [entry(A), entry(B)]                               # one more session
        await rig.sessions.poll_once()                                       # beside the read that hangs
        beside = drawn(rig), rig.sessions.unread(its(B))
        await rig.clock.advance(READ_WITHIN_S - 1, concurrent=True)          # not yet
        await rig.settle()
        before = problem(rig)
        await rig.clock.advance(1, concurrent=True)                          # its time is up
        await rig.settle()
        late = problem(rig)
        other.held.set()                                                     # it answers after all
        await rig.sessions.poll_once(its(B))
        return first, beside, before, late, drawn(rig), problem(rig)
    first, beside, before, late, after, said = asyncio.run(case())
    assert first == ([A], None) and beside == ([B, A], True)                 # not listed, and not said to be gone
    assert before is None and late == UNANSWERED                             # named, with the time it had
    assert (after, said) == ([B, its(B), A], None)                           # the next read finds it


def test_a_cancelled_read_is_no_answer_and_leaves_no_timer(tmp_path):
    """The backend's end, not the bound: nothing is said, and the bound goes with the read."""
    async def case():
        rig, other = both(tmp_path, [entry(A)], there(B))
        await read(rig)
        other.held = asyncio.Event()                                         # it stops answering
        task = asyncio.ensure_future(rig.sessions.poll_once(its(B)))
        await rig.settle()                                                   # the read began
        waiting = len([t for t in rig.clock._timers if not t.cancelled])     # its bound
        task.cancel()                                                        # from outside
        with pytest.raises(asyncio.CancelledError):
            await task
        return waiting, [t for t in rig.clock._timers if not t.cancelled], problem(rig), drawn(rig)
    assert asyncio.run(case()) == (1, [], None, [its(B), A])


def test_a_source_that_says_it_changed_is_read_then_and_once(tmp_path):
    """Three words before the read began: one read. A word while it reads: one more. After the end: none."""
    async def case():
        rig, other = both(tmp_path, [entry(A)])
        other.push([there(B)])                                               # before the start: heard by nobody
        await rig.settle()
        early = drawn(rig)
        await launcher.start(rig.backend)
        await rig.settle()
        reads, whole = [], type(other).read_rows                             # every read of its list from now on
        async def counted():
            """The fake's own read, counted."""
            reads.append(1)
            return await whole(other)
        other.read_rows = counted
        for rows in ([there(B, **WORKING)], [], [there(B, **APPROVAL)]):     # three words, one after the other
            other.push(rows)
        await rig.settle()
        once = len(reads), rig.hub.state()["need_you"]                       # no time passed
        other.held = asyncio.Event()                                         # the next read is slow
        other.push([]); await rig.settle(); other.push([]); other.push([there(B)])  # words while it reads
        other.held.set(); await rig.settle(); await rig.settle()
        twice = len(reads), drawn(rig)
        await launcher.stop(rig.backend)
        other.push([]); await rig.settle()
        return early, once, twice, len(reads)
    early, once, twice, last = asyncio.run(case())
    assert early == [] and once == (1, 1)                                    # read at once, once
    assert twice == (3, [its(B), A]) and last == 3                           # the last word is the one that counts


def test_a_source_that_joins_while_the_app_runs_is_read_at_once_and_then_on_the_clock(tmp_path):
    """No restart to see its sessions; hidden windows slow it as they slow the first; the end ends it."""
    async def case():
        rig, _other = both(tmp_path, [entry(A)])
        rig.join()                                                           # a visible page
        await launcher.start(rig.backend)
        late = FakeSource("late")                                            # an account added in the settings
        late.rows = (there(B),)
        rig.backend.sources.add(late)
        await rig.settle()
        joined = drawn(rig)                                                  # at once
        late.rows = ()
        await rig.clock.advance(2)                                           # the list's interval, a window visible
        left = drawn(rig)
        late.rows = (there(B),)
        await launcher.stop(rig.backend)
        await rig.clock.advance(60)                                          # nothing reads any more
        return joined, left, drawn(rig)
    assert asyncio.run(case()) == ([f"late/{B}", A], [A], [A])


def test_a_selected_row_is_not_said_to_be_gone_before_its_list_was_read(tmp_path):
    """A row left selected, of a source that answers late: «not read yet» until it is, then what is true."""
    async def case(rows):
        rig, other = both(tmp_path, [entry(A)], *rows)
        rig.hub.apply(lambda view: select(view, its(B)))                     # as the last run left it
        rig.join()
        await rig.sessions.poll_once()                                       # Claude Code's list, read whole
        card = rig.hub.state()["terminal"]["card"]
        await rig.sessions.poll_once(its(B))                                 # its own
        await rig.clock.advance(1)                                           # the attach rule's rest
        return card, rig.hub.state()["terminal"]["card"], rig.pty and rig.pty.opened.argv, rig.hub.view.selected
    first, then, _pty, kept = asyncio.run(case([]))                          # it is not listed any more
    assert (first["kind"], then["kind"], kept) == ("not_read", "not_listed", its(B))
    first, then, opened, _kept = asyncio.run(case([there(B)]))               # it is
    assert first["kind"] == "not_read" and then["kind"] == "attaching" and opened == (OTHER, "open", B)  # its line


def test_the_head_and_the_new_session_panel_know_every_list(tmp_path):
    """Who needs the person, since when, and the folders in use: of both, whichever was read last."""
    async def case():
        rig, _other = both(tmp_path, [entry(A, **APPROVAL)], there(A, **APPROVAL), there(B, **WORKING))
        await read(rig)
        await rig.clock.advance(180)                                         # three minutes
        await rig.sessions.poll_once()                                       # one of the two
        return rig.hub.state()
    state = asyncio.run(case())
    assert (state["need_you"], state["waited"]) == (2, "3m")                 # each of its own list
    assert {f["path"] for f in state["panels"]["folders"]} == {
        "/home/user/project-2", "/home/user/project-1"}                      # of both lists


def test_a_conversation_moved_to_the_background_is_followed_in_its_own_list_only(tmp_path):
    """The selected session is open in a terminal of the first account; the second lists its copy in the background."""
    async def case():
        rig, other = both(tmp_path, [interactive()], there(B))
        key = f"sid:{interactive()['sessionId']}"                            # its row's key
        rig.hub.apply(lambda view: select(view, key))
        await read(rig)
        other.rows = (there(B, sessionId=interactive()["sessionId"]),)       # the same conversation, there
        await rig.sessions.poll_once(its(B))
        beside = rig.hub.view.selected
        rig.cli.entries = [entry("000000b1", sessionId=interactive()["sessionId"])]  # `/bg` typed in the terminal
        await rig.sessions.poll_once()
        return beside, rig.hub.view.selected
    assert asyncio.run(case()) == (f"sid:{interactive()['sessionId']}", "000000b1")


def test_a_look_goes_on_while_another_list_is_read(tmp_path):
    """A question on screen for a second is seen, though the other list was read in that second."""
    async def case():
        rig, _other = both(tmp_path, [asks()], there(B))
        talk(rig)                                                            # its question
        await on_screen(rig)                                                 # in sight
        await rig.sessions.poll_once()                                       # the look begins
        for _ in range(2):                                                   # half a second at a time
            await rig.clock.advance(0.5)
            await rig.sessions.poll_once(its(B))                             # the other list
        await rig.sessions.poll_once()                                       # a second after it began
        return next(row["orange"] for row in rig.hub.state()["rows"] if row["key"] == A)
    assert asyncio.run(case()) is False                                      # calm: it was looked at


def test_the_row_left_selected_is_looked_at_when_its_own_list_is_first_read(tmp_path):
    """It worked when the app closed and is done now: in sight at the start, so never lit; the others are."""
    async def case():
        rig, _other = both(tmp_path, [entry(A, **YOUR_TURN)], there(A, **YOUR_TURN), there(B, **YOUR_TURN))
        rig.adapters.ready.working = [A, its(A), its(B)]                     # as the last run left them
        rig.store.settings, rig.store.layout = {"start": "as_left"}, {"selected": its(A)}  # its row selected
        await launcher.start(rig.backend)
        await rig.settle()                                                   # the second list, after the first
        return {row["key"]: row["tone"] for row in rig.hub.state()["rows"]}
    assert asyncio.run(case()) == {A: "ready", its(A): "dim", its(B): "ready"}


def test_claude_codes_failed_list_asks_its_check_whatever_is_selected(tmp_path):
    """Its CLI may be gone from the PATH while the person is on another CLI's session: the words must come."""
    async def case():
        rig, _other = both(tmp_path, [entry(A)], there(B))
        await read(rig)
        rig.hub.apply(lambda view: select(view, its(B)))                     # another CLI's row
        rig.cli.list_error = rig.cli.outcomes["version"] = CliError(
            "made-up: not found", CliResult(CommandLine(("claude",), "/"), 127, "", ""))  # it cannot run
        await rig.sessions.poll_once()
        await rig.settle()                                                   # the check, in its task
        return rig.hub.state()["rows_problem"]["kind"], drawn(rig)
    assert asyncio.run(case()) == ("claude", [its(B)])                       # the verdict, and the other's row
