"""`pin` through the table over the fakes (a session can be pinned: it stays at the top of the list, above every
session that is not): pin, unpin and the toggle; refusals; the order pushed at once with no read of the list, after a
fresh start over the same record and with a row asleep; a new session and a fork under the pinned rows; the pin ended
by a hide and given back by a take back; the selection, the events and the filter; an outside caller and the quiet
period; the pin when the conversation changes under its row (it follows the row, as the label does). Every expected
value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model import own as rules                                           # the real claim policy
from ade.model.record import HIDDEN                                          # a hidden entry
from ade.usecases import own                                                 # a resume's copy, marked as the wake does
from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.fakes.fork_source import FakeForkSource                           # the forks' job files
from tests.usecases.rig import Rig, Sink, entry, interactive                 # the real wiring over the fakes
from tests.usecases.test_hide import LOW, MID, OUTSIDE, TOP, sid, three      # three listed rows, MID selected
from tests.usecases.test_record_fork import P, F, arrives, forked, owned, parent  # a fork of an own session
from tests.usecases.test_recorded_rows import L, SID_L, after, before        # a row asleep after a restart

NEW = "0000000d"                                                             # a session started after the three


def drawn(rig) -> list:
    """The pushed rows: (key, pinned), in order."""
    return [(r["key"], r["pinned"]) for r in rig.hub.state()["rows"]]       # as the page draws them


async def pin(rig, key: str, caller=PAGE_CALLER, **args) -> dict:
    """`pin` of `key` (with `pinned` when given)."""
    return await rig.table.call("pin", {"session": key, **args}, caller)     # through the table


def test_pin_puts_the_row_first_unpin_puts_it_back_and_the_toggle_goes_the_other_way(tmp_path):
    # Catches: a pinned row left at its place, an unpin that leaves it on top, a second `p` that pins again.
    async def body():
        rig = await three(tmp_path)                                          # TOP, MID, LOW; MID selected
        seen = [await pin(rig, LOW)]                                         # left out: the other way
        seen.append(drawn(rig))                                              # LOW first
        seen.append(await pin(rig, LOW))                                     # the other way: unpinned
        seen.append(drawn(rig))                                              # back at its place
        seen.append(await pin(rig, MID, pinned=True))                        # asked
        seen.append(await pin(rig, MID, pinned=True))                        # asked again: stays pinned
        seen.append(drawn(rig))                                              # MID first
        seen.append(await pin(rig, MID, pinned=False))                       # asked off
        return seen, rig.adapters.record.record.entries[sid(MID)].pinned_at
    seen, kept = asyncio.run(body())
    assert seen[0] == {"ok": True, "result": {"key": LOW, "pinned": True}}
    assert seen[1] == [(LOW, True), (TOP, False), (MID, False)]
    assert seen[2] == {"ok": True, "result": {"key": LOW, "pinned": False}}
    assert seen[3] == [(TOP, False), (MID, False), (LOW, False)]
    assert seen[4]["result"]["pinned"] is True and seen[5]["result"]["pinned"] is True
    assert seen[6] == [(MID, True), (TOP, False), (LOW, False)]
    assert seen[7]["result"]["pinned"] is False and kept is None             # written: unpinned


def test_the_last_pinned_is_first_and_the_numbers_stay_positions(tmp_path):
    # Catches: the pinned rows ordered by their start, or a row keeping its old number on top.
    async def body():
        rig = await three(tmp_path)
        await pin(rig, LOW)                                                  # first pinned
        await rig.clock.advance(1)                                           # a second later
        await pin(rig, MID)                                                  # last pinned
        return drawn(rig), [r["number"] for r in rig.hub.state()["rows"]], [r.key for r in rig.sessions.shown_rows()]
    assert asyncio.run(body()) == ([(MID, True), (LOW, True), (TOP, False)], [1, 2, 3], [MID, LOW, TOP])


def test_a_pin_reads_no_list_moves_no_selection_and_raises_no_event(tmp_path):
    # Catches: a pin that asks Claude Code for the list (which can fail), selects or opens its row, or notifies.
    async def body():
        rig = await three(tmp_path)
        before = (len(rig.cli.lines), rig.hub.view.selected, rig.hub.state()["events"], len(rig.ptys), rig.fed())
        done = await pin(rig, LOW)                                           # LOW on top
        return done, before, (len(rig.cli.lines), rig.hub.view.selected, rig.hub.state()["events"], len(rig.ptys),
                              rig.fed())
    done, before, after_pin = asyncio.run(body())
    assert done["ok"] is True, done                                          # the pin was taken
    assert after_pin == before and before[1] == MID                          # nothing read, selected, sent or said


def test_a_pid_row_and_a_session_not_own_are_refused_in_words(tmp_path):
    # Catches: a row with no conversation pinned in silence, or a session the person never opened pinned.
    async def body():
        rig = Rig(tmp_path, [entry(MID), entry("000000b7", pid=4343), interactive(sessionId=None, pid=5353)],
                  claim=rules.claimed)                                       # the real policy: none own yet
        await rig.sessions.load_record()
        await rig.sessions.poll_once()
        await rig.sessions.record.mark([rig.row(MID), rig.row("pid:5353")])  # MID and the pid row own
        await rig.sessions.poll_once()
        return await pin(rig, "pid:5353"), await pin(rig, "000000b7"), drawn(rig)
    pid_row, stranger, rows = asyncio.run(body())
    assert pid_row == {"ok": False, "error": "pin: pid:5353 names no conversation (a row known by its process only): "
                                             "nothing was pinned"}
    assert stranger == {"ok": False, "error": "made-up text 000000b7 runs outside the app: `adopt` it first, or open "
                                              "it from the new-session panel"}
    assert rows == [("pid:5353", False), (MID, False)]


async def two_starts(tmp_path, first: list, then: list, pinned: str) -> Rig:
    """The app run over `first` with `pinned` pinned, then started again over the same record with `then` listed."""
    one = Rig(tmp_path / "1", first)                                         # the first start
    await one.sessions.load_record()                                         # no file yet
    await one.sessions.poll_once()                                           # everything recorded
    await pin(one, pinned)                                                   # pinned, written
    two = Rig(tmp_path / "2", then)                                          # the app started again
    two.adapters.record.record = one.adapters.record.record                  # the same file
    two.settings.load()                                                      # the defaults, pushed
    await two.sessions.load_record()                                         # what was kept
    await two.sessions.poll_once()                                           # the first read
    return two


def test_a_pin_survives_a_fresh_start_and_an_asleep_pinned_row_stays_first(tmp_path):
    # Catches: a pin lost at a restart of the app, or an asleep row drawn at its place in spite of its pin.
    listed = asyncio.run(two_starts(tmp_path / "a", [entry(TOP), entry(MID), entry(LOW)],
                                    [entry(TOP), entry(MID), entry(LOW)], LOW))
    asleep = asyncio.run(two_starts(tmp_path / "b", before(), after(), L))   # L not listed after the restart
    assert drawn(listed)[0] == (LOW, True) and [k for k, _ in drawn(listed)] == [LOW, TOP, MID]
    assert drawn(asleep)[0] == (L, True) and next(r for r in asleep.hub.state()["rows"] if r["key"] == L)["recorded"]


def test_a_wake_of_the_same_conversation_keeps_the_pin_and_a_copy_is_not_pinned(tmp_path):
    # Catches: a woken row that loses its pin (the entry rebuilt at the read), or a resume's copy taken for it.
    async def body():
        rig = await two_starts(tmp_path, before(), after(), L)               # L asleep, pinned
        rig.cli.entries = [*after(), entry(L, cwd="/home/user/project-9", startedAt=1794508000990)]  # woken: listed
        await rig.sessions.poll_once()                                       # its conversation listed again
        woken = drawn(rig)[0]                                                # L, listed now
        copy = entry("000000e1", cwd="/home/user/project-9")                 # a copy under another conversation
        rig.cli.entries = [*after(), copy]                                   # L gone again; the copy listed
        await rig.sessions.poll_once()
        await own.mark(rig.sessions, [rig.row("000000e1")])                  # marked own, as the wake marks it
        return woken, drawn(rig)
    woken, rows = asyncio.run(body())
    assert woken == (L, True)
    assert (L, True) not in rows and ("000000e1", False) in rows             # L ended while watched; copy not pinned


def test_a_copy_beside_the_asleep_row_leaves_the_asleep_row_pinned(tmp_path):
    # Catches: the pin moved to a resume's copy, or taken from the asleep row it came from.
    async def body():
        rig = await two_starts(tmp_path, before(), after(), L)               # L asleep, pinned
        copy = entry("000000e1", cwd="/home/user/project-9")                 # a copy under another conversation
        rig.cli.entries = [*after(), copy]                                   # listed beside the asleep L
        await rig.sessions.poll_once()
        await own.mark(rig.sessions, [rig.row("000000e1")])                  # marked own, as the wake marks it
        return drawn(rig)
    rows = asyncio.run(body())
    assert rows[0] == (L, True) and ("000000e1", False) in rows


def test_a_clear_on_the_row_keeps_the_row_pinned_and_named_as_the_label_and_pin_follow_the_row(tmp_path):
    # Catches: a pin or a name that a `/clear` takes from the row (the row is the person's unit: both follow it), or
    # a pin left on the conversation that went to the history.
    async def body():
        rig = await three(tmp_path)
        await pin(rig, LOW)                                                  # LOW on top
        await rig.table.call("rename", {"session": LOW, "label": "my parser"}, PAGE_CALLER)  # and named
        cleared = "00000000-0000-4000-8000-0000000000ee"                     # `/clear`: a new conversation
        rig.cli.entries = [entry(TOP), entry(MID), entry(LOW, sessionId=cleared)]  # the same row, a new id
        await rig.sessions.poll_once()
        row = next(r for r in rig.hub.state()["rows"] if r["key"] == LOW)    # the same key
        return drawn(rig), (row["name"], row["listed_name"]), rig.adapters.record.record.entries[sid(LOW)]
    rows, names, old = asyncio.run(body())
    assert rows == [(LOW, True), (TOP, False), (MID, False)]                 # still pinned, on top
    assert names == ("my parser", "made-up text 0000000a")                   # its label; Claude Code's name as listed
    assert old.state == HIDDEN and old.pinned_at is None                     # the history's entry holds no pin


def test_a_new_session_and_a_fork_land_under_the_pinned_rows(tmp_path):
    # Catches: a new session or a fork drawn above a pinned row, or a fork that inherits its parent's pin.
    async def body():
        rig = await three(tmp_path)
        await pin(rig, LOW)                                                  # LOW on top
        rig.cli.entries = [entry(NEW), entry(TOP), entry(MID), entry(LOW)]   # a session started now
        await rig.sessions.poll_once()
        forks = FakeForkSource()                                             # no job file yet
        other = await owned(tmp_path / "f", forks)                           # P own
        await pin(other, P)                                                  # P pinned
        forks.parents[F] = sid(P)                                            # `/fork` typed in P
        await arrives(other, parent(), forked())                             # the fork shows
        return drawn(rig), drawn(other)
    rows, forked_rows = asyncio.run(body())
    assert rows == [(LOW, True), (NEW, False), (TOP, False), (MID, False)]
    assert forked_rows == [(P, True), (F, False)]


def test_a_hide_ends_the_pin_a_restore_brings_the_row_back_not_pinned_and_a_failed_stop_keeps_it(tmp_path):
    # Catches: a restored row back on top, or a hide whose stop failed that leaves its row unpinned.
    async def body():
        rig = await three(tmp_path)
        await pin(rig, MID)                                                  # MID on top (running)
        rig.cli.outcomes["stop"] = (1, "", "made-up: refused\n")             # its stop fails
        failed = await rig.table.call("hide", {"session": MID}, PAGE_CALLER)  # taken back
        kept = drawn(rig)
        await pin(rig, LOW)                                                  # LOW pinned last
        rig.cli.outcomes["stop"] = (0, "", "")                               # the stop works
        await rig.table.call("hide", {"session": LOW}, PAGE_CALLER)          # hidden
        hidden = rig.adapters.record.record.entries[sid(LOW)].pinned_at      # its pin ended
        await rig.table.call("restore", {"session_id": sid(LOW)}, PAGE_CALLER)  # back from the history
        await rig.sessions.poll_once()
        return failed["ok"], kept, hidden, drawn(rig)
    failed, kept, hidden, rows = asyncio.run(body())
    assert failed is False and kept == [(MID, True), (TOP, False), (LOW, False)]
    assert hidden is None and rows == [(MID, True), (TOP, False), (LOW, False)]


def test_hide_all_ends_every_pin_and_a_failed_stop_gives_its_pin_back(tmp_path):
    # Catches: a row hidden by `hide-all` that keeps its pin, or one whose stop failed that comes back unpinned.
    async def body():
        rig = await three(tmp_path)
        await pin(rig, MID)
        await pin(rig, TOP)                                                  # both pinned
        stop = rig.cli.stop                                                  # MID's stop refused, TOP's done

        async def one_refused(session, cwd):
            """MID refused, the others stopped."""
            rig.cli.outcomes["stop"] = (1, "", "made-up: refused\n") if session == MID else (0, "", "")
            return await stop(session, cwd)
        rig.cli.stop = one_refused
        await rig.table.call("hide-all", {}, PAGE_CALLER)
        record = rig.adapters.record.record                                  # as written
        return drawn(rig), record.entries[sid(TOP)].pinned_at, record.entries[sid(MID)].pinned_at is not None
    rows, top_pin, mid_pinned = asyncio.run(body())
    assert rows == [(MID, True)] and top_pin is None and mid_pinned is True


def test_the_filter_s_rows_follow_a_pin_at_once(tmp_path):
    # Catches: the filter's results left in the old order until the next read of the list.
    async def body():
        rig = await three(tmp_path)
        await rig.table.call("filter", {"text": "made-up"}, PAGE_CALLER)     # every row matches
        await pin(rig, LOW)                                                  # LOW on top
        return rig.hub.state()["search"]["keys"]
    assert asyncio.run(body()) == [LOW, TOP, MID]


def test_an_outside_caller_may_pin_and_is_held_by_the_quiet_period(tmp_path):
    # Catches: a pin closed to callers (unlike `hide` and `rename`), or one that moves the list under the person's keys.
    async def body():
        rig = await three(tmp_path)
        free = await pin(rig, LOW, OUTSIDE)                                  # no key pressed yet
        page = rig.terminal.join(Sink())                                     # one page
        rig.terminal.report(page, "input", False)                            # the person pressed a key
        return free, await pin(rig, MID, OUTSIDE), drawn(rig)
    free, quiet, rows = asyncio.run(body())
    assert free == {"ok": True, "result": {"key": LOW, "pinned": True}}
    assert quiet == {"ok": False, "error": "the person is at the keys of HAIDES now: try again in a few seconds"}
    assert rows == [(LOW, True), (TOP, False), (MID, False)]
