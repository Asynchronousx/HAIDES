"""`hide-all` through the table over the fakes (the edit mode's head control, pressed twice): every session row the list
draws taken out of it as `hide` takes one, all marked before any stop, the list published without them before the
first stop, the live background rows stopped one after the other; a refusal and a failed stop said, the rest going on;
a row restored meanwhile left alone; a run ended from outside takes its marks back; one run at a time; a person's
command only. The stop is held by `HeldCli` (a `FakeClaudeCli` whose `stop` waits for the test), so that what happens
while a stop runs can be seen. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async
from unittest import mock                                                    # the rig's `claude`, swapped at its build

import pytest                                                                # a run cancelled

from ade.model import own as rules                                           # the real claim policy
from ade.model.record import HIDDEN, OPEN                                    # the entries' states
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who calls
from ade.usecases.sessions import Sessions                                   # a backend with no record
from tests.fakes.claude_cli import FakeClaudeCli                             # the fake `claude`
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes
from tests.usecases.test_recorded_rows import KEY_I, L, SID_L, after, before, restarted  # an asleep row

TOP, MID, LOW, BOTTOM = "0000000d", "0000000c", "0000000b", "0000000a"       # the list's order, newest first
OUTSIDE = Caller(Via.CONTROL, None, "a script")                              # an outside caller
REFUSED = "made-up: the session refused to stop"                             # Claude Code's words for a refusal


class HeldCli(FakeClaudeCli):
    """`claude stop` held until `go` is set: each call records the rows pushed and the selection at that moment, then
    waits; a session in `raises` raises its error after the wait (nothing recorded as run)."""

    def __init__(self, entries=None):
        """Nothing held yet: `go` and `reached` are made in the test's loop."""
        super().__init__(entries)                                            # the fixture's, or the case's
        self.hub = None                                                      # the view whose rows are read
        self.go = self.reached = None                                        # set by `held_rig`
        self.at_stop: list[tuple[list, object]] = []                         # (rows pushed, selected) per call
        self.raises: dict[str, Exception] = {}                               # session → what its stop raises

    async def stop(self, session: str, cwd: str):
        """Recorded, then held; raised when scripted; else the fake's own answer."""
        self.at_stop.append(([r["key"] for r in self.hub.state()["rows"]], self.hub.view.selected))  # at the call
        self.reached.set()                                                   # a stop is under way
        await self.go.wait()                                                 # until the test lets it go
        if session in self.raises:                                           # this one fails
            raise self.raises[session]                                       # as written
        return await super().stop(session, cwd)                              # recorded, answered


def held_rig(tmp_path, entries, claim=None) -> Rig:
    """A rig whose `claude` is a `HeldCli` (built by the real wiring: `fake_adapters` makes it), held until let go."""
    with mock.patch("tests.fakes.app.FakeClaudeCli", HeldCli):               # the one the adapters are given
        rig = Rig(tmp_path, entries, claim=claim)                            # the real composition
    rig.cli.hub, rig.cli.go, rig.cli.reached = rig.hub, asyncio.Event(), asyncio.Event()  # in this loop
    return rig


async def until_held(rig, task) -> None:
    """Until a stop is under way, or the run ended with none (the test then fails on what it reads, never hangs)."""
    reached = asyncio.ensure_future(rig.cli.reached.wait())                  # the first stop's call
    await asyncio.wait({task, reached}, return_when=asyncio.FIRST_COMPLETED)  # whichever comes first
    reached.cancel()                                                         # no task left behind


def sid(key: str) -> str:
    """A key's made-up conversation id (the rig's own rule)."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # as `rig.entry` writes it


def drawn(rig) -> list:
    """The keys of the pushed rows."""
    return [r["key"] for r in rig.hub.state()["rows"]]                       # what the person sees


def stops(rig) -> list:
    """The ids `claude stop` was run with."""
    return [line.argv[2] for line in rig.cli.lines if line.argv[1] == "stop"]  # in order


def state(rig, key: str) -> str:
    """The state of the key's conversation in the fake `record.json`."""
    return rig.adapters.record.record.entries[sid(key)].state                # open, lost or hidden


async def three(tmp_path, held: bool = False, selected: str = MID) -> Rig:
    """TOP, MID, LOW listed and running, `selected` selected, the record loaded; the stops let go unless `held`."""
    rig = held_rig(tmp_path, [entry(TOP), entry(MID), entry(LOW)])           # three live background rows
    await rig.sessions.load_record()                                         # a first start: written from here on
    await rig.sessions.poll_once()                                           # all three recorded
    await rig.table.call("select", {"session": selected}, PAGE_CALLER)       # the person's selection
    if not held:                                                             # nothing waits
        rig.cli.go.set()                                                     # every stop answers at once
    return rig


def test_every_drawn_row_is_hidden_only_live_background_rows_are_stopped_and_the_history_lists_them(tmp_path):
    # Catches: a row left in the list, a stop sent to an asleep row or another terminal's (or twice to one), a hide that
    # the history does not list, or an answer of another shape.
    async def body():
        rig = await restarted(tmp_path, before(), [*after(), interactive(startedAt=1794508000500)])  # L asleep
        rig.join()                                                           # a page
        shown = [r.key for r in rig.sessions.shown_rows()]                   # A, B, L, I as drawn
        answer = await rig.table.call("hide-all", {}, PAGE_CALLER)           # the control, pressed twice
        history = await rig.table.call("history", {}, PAGE_CALLER)           # the panel's list
        listed = sorted(h["session_id"] for h in history["result"])          # by conversation
        return shown, answer, stops(rig), drawn(rig), listed, rig.adapters.record.record.entries
    shown, answer, stopped, keys, listed, entries = asyncio.run(body())
    a, b = "0000000a", "0000000b"                                            # the two live background rows
    assert sorted(shown) == sorted([a, b, L, KEY_I])                         # four rows drawn before
    assert answer == {"ok": True, "result": {"hidden": shown, "failed": []}}  # each by key, in the list's order
    assert stopped == [a, b] and keys == []                                  # each live one once; none drawn
    assert listed == sorted(entries) and all(e.state == HIDDEN for e in entries.values())  # every one in the history
    assert listed == sorted([sid(a), sid(b), SID_L, "00000000-0000-4000-8000-0000000000b1"])


def test_the_list_is_published_without_the_rows_before_the_first_stop_and_the_selection_has_moved(tmp_path):
    # Catches: a list drawn empty only after every stop (the person waits for N stops to see it), or a selection left
    # on a row no longer drawn while the stops run.
    async def body():
        rig = await three(tmp_path, held=True)                               # MID selected
        task = asyncio.create_task(rig.table.call("hide-all", {}, PAGE_CALLER))
        await until_held(rig, task)                                         # the first stop is under way
        during = (rig.cli.at_stop[0], [state(rig, k) for k in (TOP, MID, LOW)], stops(rig))
        rig.cli.go.set()                                                     # the stops go on
        return during, await task, stops(rig), rig.hub.view.selected
    (at_first, states, ran), answer, stopped, selected = asyncio.run(body())
    assert at_first == ([], None) and states == [HIDDEN, HIDDEN, HIDDEN] and ran == []  # empty, all marked, none run
    assert answer == {"ok": True, "result": {"hidden": [TOP, MID, LOW], "failed": []}}
    assert stopped == [TOP, MID, LOW] and selected is None                   # one after the other; none left


def test_a_failed_stop_puts_its_row_back_and_is_said_while_the_rest_are_hidden(tmp_path):
    # Catches: a hide-all that stops at the first failure, a row hidden whose process still runs, or a failure taken
    # for a success.
    async def body():
        rig = await three(tmp_path)                                          # let go
        rig.cli.outcomes["stop"] = (1, "", REFUSED + "\n")                   # every stop refused …
        stop = rig.cli.stop                                                  # … but MID's only:

        async def one_refused(session, cwd):
            """TOP and LOW answer 0; MID Claude Code's refusal."""
            rig.cli.outcomes["stop"] = (1, "", REFUSED + "\n") if session == MID else (0, "", "")
            return await stop(session, cwd)
        rig.cli.stop = one_refused
        answer = await rig.table.call("hide-all", {}, PAGE_CALLER)
        return answer, drawn(rig), [state(rig, k) for k in (TOP, MID, LOW)], rig.hub.view.selected
    answer, keys, states, selected = asyncio.run(body())
    assert answer == {"ok": True, "result": {"hidden": [TOP, LOW], "failed": [{"key": MID, "error": REFUSED}]}}
    assert keys == [MID] and states == [HIDDEN, OPEN, HIDDEN]                # back in the list, in the record
    assert selected is None                                                  # moved before its stop; not back on it


def test_a_stop_that_raises_is_that_row_s_failure_and_the_rows_after_it_are_still_stopped(tmp_path):
    # Catches: a raised error that ends the run with the rows after it hidden and running, or the row hidden for good.
    async def body():
        rig = await three(tmp_path)                                          # let go
        rig.cli.raises[MID] = OSError("made-up: the folder could not be read")  # row 2 of 3
        answer = await rig.table.call("hide-all", {}, PAGE_CALLER)
        return answer, stops(rig), drawn(rig), [state(rig, k) for k in (TOP, MID, LOW)]
    answer, stopped, keys, states = asyncio.run(body())
    assert answer == {"ok": True, "result": {"hidden": [TOP, LOW], "failed": [
        {"key": MID, "error": "made-up: the folder could not be read"}]}}
    assert stopped == [TOP, LOW] and keys == [MID] and states == [HIDDEN, OPEN, HIDDEN]


def test_a_row_restored_while_an_earlier_stop_runs_is_not_stopped_and_stays_open(tmp_path):
    # Catches: the person's restore undone by the run (the restored session stopped, or its entry put back hidden).
    async def body():
        rig = await three(tmp_path, held=True, selected=LOW)
        task = asyncio.create_task(rig.table.call("hide-all", {}, PAGE_CALLER))
        await until_held(rig, task)                                         # TOP's stop is held
        restored = await rig.table.call("restore", {"session_id": sid(MID)}, PAGE_CALLER)  # the history's ↵
        rig.cli.go.set()                                                     # the stops go on
        return restored["ok"], await task, stops(rig), drawn(rig), [state(rig, k) for k in (TOP, MID, LOW)]
    restored, answer, stopped, keys, states = asyncio.run(body())
    assert restored and answer == {"ok": True, "result": {"hidden": [TOP, LOW], "failed": []}}
    assert stopped == [TOP, LOW] and keys == [MID] and states == [HIDDEN, OPEN, HIDDEN]


def test_a_run_cancelled_while_a_stop_is_held_takes_back_the_marks_of_the_rows_not_stopped(tmp_path):
    # Catches: a run ended from outside (the backend's end) that leaves live sessions hidden and running, or a flag
    # left set so that no later hide-all can run.
    async def body():
        rig = await three(tmp_path, held=True)
        task = asyncio.create_task(rig.table.call("hide-all", {}, PAGE_CALLER))
        await until_held(rig, task)                                         # TOP's stop is held
        task.cancel()                                                        # the handler ended from outside
        with pytest.raises(asyncio.CancelledError):                          # the cancellation goes on
            await task
        back = ([state(rig, k) for k in (TOP, MID, LOW)], drawn(rig), stops(rig))
        rig.cli.go.set()                                                     # a later run is not held
        again = await rig.table.call("hide-all", {}, PAGE_CALLER)            # the flag was cleared
        return back, again
    (states, keys, ran), again = asyncio.run(body())
    assert states == [OPEN, OPEN, OPEN] and keys == [TOP, MID, LOW] and ran == []  # none hidden while running
    assert again == {"ok": True, "result": {"hidden": [TOP, MID, LOW], "failed": []}}


def test_a_second_hide_all_while_one_runs_is_refused_and_changes_nothing(tmp_path):
    # Catches: two runs acting on one row (the second hides what the first put back, the first then overwrites it).
    async def body():
        rig = await three(tmp_path, held=True)
        task = asyncio.create_task(rig.table.call("hide-all", {}, PAGE_CALLER))
        await until_held(rig, task)                                         # the first is stopping TOP
        before_second = dict(rig.adapters.record.record.entries)             # as the first left it
        second = await rig.table.call("hide-all", {}, PAGE_CALLER)           # pressed again meanwhile
        unchanged = rig.adapters.record.record.entries == before_second and len(rig.cli.at_stop) == 1
        rig.cli.go.set()
        return second, unchanged, await task
    second, unchanged, first = asyncio.run(body())
    assert second == {"ok": False, "error": "hide-all: one is still running: nothing was done"} and unchanged
    assert first == {"ok": True, "result": {"hidden": [TOP, MID, LOW], "failed": []}}


def test_the_selection_moves_before_the_first_stop_and_stays_where_the_person_put_it_after(tmp_path):
    # Catches: a selection moved only at the end (on no drawn row for the whole run), or pulled off the row the person
    # chose while the stops ran.
    async def body():
        rig = held_rig(tmp_path, [entry(TOP, name="made-up garden one"), entry(MID, name="made-up garden two"),
                                  entry(LOW), entry(BOTTOM)])                # two match the filter
        await rig.sessions.load_record(); await rig.sessions.poll_once()
        await rig.table.call("select", {"session": TOP}, PAGE_CALLER)
        await rig.table.call("filter", {"text": "garden"}, PAGE_CALLER)      # the list draws TOP and MID
        task = asyncio.create_task(rig.table.call("hide-all", {}, PAGE_CALLER))
        await until_held(rig, task)                                         # TOP's stop is held
        at_first = rig.cli.at_stop[0][1]                                     # the selection at the first stop
        await rig.table.call("select", {"session": BOTTOM}, PAGE_CALLER)     # the person moves it
        rig.cli.go.set()
        return at_first, await task, rig.hub.view.selected, stops(rig), [state(rig, k) for k in (LOW, BOTTOM)]
    at_first, answer, selected, stopped, untouched = asyncio.run(body())
    assert at_first == LOW and selected == BOTTOM                            # the row under it still shown; then kept
    assert answer == {"ok": True, "result": {"hidden": [TOP, MID], "failed": []}}
    assert stopped == [TOP, MID] and untouched == [OPEN, OPEN]               # the rows the list did not draw


def test_a_pid_row_and_the_row_whose_wake_runs_stay_and_are_said(tmp_path):
    # Catches: a row hidden while its wake resumes it, or a row known by its pid taken for a conversation.
    async def body():
        rig = await restarted(tmp_path, before(), after())                   # L asleep
        rig.adapters.process_end.cli = rig.cli
        rig.join()
        gate, resume = asyncio.Event(), rig.cli.run_resume                   # the wake held at its resume

        async def held(line):
            """Held until the test lets it go."""
            await gate.wait()
            return await resume(line)
        rig.cli.run_resume = held
        rig.cli.entries = [*after(), interactive(sessionId=None, pid=5353)]  # a row known by its pid only
        await rig.sessions.poll_once()
        await rig.table.call("select", {"session": L, "now": True}, PAGE_CALLER)  # the wake starts
        await rig.settle()
        answer = await rig.table.call("hide-all", {}, PAGE_CALLER)
        keys = drawn(rig)
        gate.set(); await rig.settle()
        return answer, keys
    answer, keys = asyncio.run(body())
    assert answer["ok"] and answer["result"]["hidden"] == ["0000000a", KEY_I, "0000000b"]  # I drawn asleep here
    assert sorted(answer["result"]["failed"], key=lambda f: f["key"]) == [
        {"key": L, "error": "a bring is running: wait for its end"},
        {"key": "pid:5353", "error": "hide: pid:5353 names no conversation (a row known by its process only): "
                                     "nothing was hidden"}]
    assert sorted(keys) == sorted([L, "pid:5353"])                           # both still drawn


def test_a_session_that_is_not_own_is_neither_hidden_nor_stopped(tmp_path):
    # Catches: a session started outside the app stopped or recorded by the run.
    async def body():
        rig = held_rig(tmp_path, [entry(TOP), entry(MID), entry(LOW)], claim=rules.claimed)  # all strangers
        rig.cli.go.set()
        await rig.sessions.load_record(); await rig.sessions.poll_once()
        await rig.sessions.record.mark([rig.row(TOP), rig.row(MID)])         # two adopted
        await rig.sessions.poll_once()
        answer = await rig.table.call("hide-all", {}, PAGE_CALLER)
        return answer, stops(rig), sid(LOW) in rig.adapters.record.record.entries, [r.key for r in rig.sessions.rows()]
    answer, stopped, recorded, listed = asyncio.run(body())
    assert answer == {"ok": True, "result": {"hidden": [TOP, MID], "failed": []}}
    assert stopped == [TOP, MID] and recorded is False and LOW in listed     # never touched


def test_hide_all_is_a_person_s_command_and_needs_a_record(tmp_path, monkeypatch):
    # Catches: every session hidden and stopped by a script, or a backend with no record that fails another way.
    async def body():
        rig = await three(tmp_path)
        outside = await rig.table.call("hide-all", {}, OUTSIDE)              # a script
        kept = (drawn(rig), stops(rig))
        monkeypatch.setattr(Sessions, "record", property(lambda self: None))  # a backend that keeps no record
        none = await rig.table.call("hide-all", {}, PAGE_CALLER)
        return outside, kept, none
    outside, kept, none = asyncio.run(body())
    assert outside == {"ok": False, "error": "hide-all: only the person does this, in HAIDES's window"}
    assert kept == ([TOP, MID, LOW], [])
    assert none == {"ok": False, "error": "hide-all: this backend keeps no record of sessions: nothing was done"}


def test_the_poll_and_a_command_are_served_while_the_first_of_twenty_stops_is_held(tmp_path):
    # Catches (K0-3): a handler that blocks the backend while it stops many rows (no read of the list, no command).
    keys = [f"{n:08x}" for n in range(0x20, 0x20 + 20)]                       # twenty made-up rows

    async def body():
        rig = held_rig(tmp_path, [entry(k) for k in keys])                   # twenty live background rows
        await rig.sessions.load_record(); await rig.sessions.poll_once()
        task = asyncio.create_task(rig.table.call("hide-all", {}, PAGE_CALLER))
        await until_held(rig, task)                                         # the first stop is held
        reads = sum(1 for name, _cwd in rig.cli.calls if name == "list_raw")  # reads so far
        await rig.sessions.poll_once()                                       # the 2 s poll's call
        polled = sum(1 for name, _cwd in rig.cli.calls if name == "list_raw") - reads  # served meanwhile
        served = await rig.table.call("state", {}, PAGE_CALLER)              # a command, as the route awaits it
        rig.cli.go.set()
        answer = await task
        return polled, served["ok"], len(rig.cli.at_stop), answer, sorted(stops(rig))
    polled, served, held_calls, answer, stopped = asyncio.run(body())
    print(f"K0-3: while the first stop was held: {polled} read of the list served, a command answered ok={served}")
    assert polled == 1 and served is True and held_calls == 20               # served; each row's stop once
    assert answer["ok"] and sorted(answer["result"]["hidden"]) == keys and stopped == keys
