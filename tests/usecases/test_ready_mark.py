"""«ready» through the real wiring of `launcher.build` over the fakes (`usecases/ready_mark`): a background row whose
turn ends while the person is not looking at it is pushed with the tone `ready` and the words `ready`, and the mark
goes in the push a look causes (no poll waited for); the «finished» event and its body read the rows as read; a read
that failed sets and clears nothing; the setting `notify` changes nothing. Across a start (`ready.json`, the fake store
or the real one in the test's folder): a row that worked at the close and reads «your turn» at the next start is
ready, and so is one still ready; no event at a start; the file is written when the kept lists change, never at every
poll; a file that cannot be read, a write that fails, a first read that fails, and no store at all. Every expected
value is written out here.
"""
import asyncio                                                               # the use cases are async
from pathlib import Path                                                     # the test's folders

import pytest                                                                # both stores

from ade import launcher                                                     # the start and the end
from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.ready_store import ReadyFile, ReadyStore                   # what is kept; the real store
from ade.model.claude.entry import row_from_entry                            # a row as read
from ade.model.command_line import CliError, CliResult, CommandLine          # a list that fails
from ade.usecases.commands.table import PAGE_CALLER                          # the page
from ade.usecases.ready_mark import ReadyMarks                               # with no store
from tests.fakes.ready_store import FakeReadyStore                           # `ready.json` in memory
from tests.fakes.record_store import FakeRecordStore                         # `record.json`, shared by two starts
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

A, B, C, D = "0000000a", "0000000b", "0000000c", "0000000d"                  # four background rows
WORKING = {"state": "working", "status": "busy"}                             # «working»
YOUR_TURN = {"state": "done", "status": "idle"}                              # «your turn»
APPROVAL = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # «needs approval»
READY, IDLE, ALIVE, ORANGE = ("ready", "ready"), ("dim", ""), ("alive", "working"), ("orange", "needs approval")
FINISHED_A = {"kind": "finished", "key": A, "name": "made-up text 0000000a",  # the event of A's end:
              "title": "made-up text 0000000a finished", "body": "project-1, your turn"}  # its body reads the row as read


def pushed(rig: Rig, key: str = A) -> tuple:
    """The row `key` as pushed: (tone, words)."""
    row = next(r for r in rig.hub.state()["rows"] if r["key"] == key)        # as a page draws it
    return row["tone"], row["words"]


async def read(rig: Rig, *entries: dict) -> None:
    """The list as given, one poll."""
    rig.cli.entries = list(entries)                                          # what `claude agents` lists now
    await rig.sessions.poll_once()                                           # one read, published


async def poll(rig: Rig, *entries: dict) -> tuple:
    """The list as given, one poll; A as pushed after it."""
    await read(rig, *entries)                                                # one read
    return pushed(rig)                                                       # A as drawn


async def opened(rig: Rig, key: str) -> None:
    """`select` with `open` (↵): the row selected and attached at once, in a page that shows it."""
    await rig.table.call("select", {"session": key, "open": True}, PAGE_CALLER)  # the page's command
    await rig.settle()                                                       # the re-roots it started


def events(rig: Rig) -> list[dict]:
    """The part `events` as pushed, without the numbers."""
    return [{k: v for k, v in e.items() if k != "number"} for e in rig.hub.state()["events"]]


def environ(root: Path) -> dict[str, str]:
    """The app's folders under the test's own folder; nothing of the person's."""
    return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}


def kept(ready: tuple = (), working: tuple = ()) -> FakeReadyStore:
    """The fake `ready.json` as a last run left it."""
    store = FakeReadyStore()                                                 # in memory
    store.ready, store.working = list(ready), list(working)                  # what the last run wrote
    return store


async def writes(rig: Rig) -> list:
    """Every write of the fake store so far, once the writes under way ended (their tasks awaited)."""
    await rig.backend.ready.flush()                                          # what is unwritten, written
    return list(rig.adapters.ready.writes)                                   # in order


def test_a_row_that_finishes_while_another_is_in_the_pane_is_ready_until_it_is_opened(tmp_path):
    # Catches: a finished unread row drawn grey (the remark), the filter not finding it by its word or finding it by
    # `turn`, or the mark kept once the row is opened (or cleared only at the next poll).
    async def body():
        rig = Rig(tmp_path)                                                  # the fixture's list is replaced below
        rig.join()                                                           # a page, visible, its terminal on screen
        seen = [await poll(rig, entry(A, **WORKING), entry(B, **YOUR_TURN))]  # A works
        await opened(rig, B)                                                 # B in the pane, live
        seen.append(await poll(rig, entry(A, **YOUR_TURN), entry(B, **YOUR_TURN)))  # A ends its turn unseen
        await rig.table.call("filter", {"text": "turn"}, PAGE_CALLER)        # the idle row's word
        turn = rig.hub.state()["search"]["keys"]
        await rig.table.call("filter", {"text": "ready"}, PAGE_CALLER)       # the ready row's word
        ready = rig.hub.state()["search"]["keys"]
        await opened(rig, A)                                                 # A opened: no poll after
        seen.append(pushed(rig))
        after = rig.hub.state()["search"]["keys"]                            # the filter's list, at once
        seen.append(await poll(rig, entry(A, **YOUR_TURN), entry(B, **YOUR_TURN)))  # and at the next poll
        return seen, pushed(rig, B), turn, ready, after
    seen, other, turn, ready, after = asyncio.run(body())
    assert seen == [ALIVE, READY, IDLE, IDLE] and other == IDLE
    assert (turn, ready, after) == ([B], [A], [])


def test_one_finished_event_whose_body_says_your_turn_and_a_mark_at_each_finish(tmp_path):
    # Catches: the event's body or its count changed by the mark (it reads the rows as read), or a row that works
    # again and ends again not marked the second time.
    async def body():
        rig = Rig(tmp_path)
        rig.join()
        seen = [await poll(rig, entry(A, **WORKING), entry(B, **YOUR_TURN))]  # the first read: nothing
        for state in (YOUR_TURN, WORKING, YOUR_TURN):                        # ends, works, ends
            seen.append(await poll(rig, entry(A, **state), entry(B, **YOUR_TURN)))
        return seen, events(rig)
    seen, made = asyncio.run(body())
    assert seen == [ALIVE, READY, ALIVE, READY] and made == [FINISHED_A, FINISHED_A]


def test_a_row_that_finishes_in_sight_is_never_ready(tmp_path):
    # Catches: a row marked while the person watched its turn end in the pane.
    async def body():
        rig = Rig(tmp_path)
        rig.join()
        seen = [await poll(rig, entry(A, **WORKING), entry(B, **YOUR_TURN))]
        await opened(rig, A)                                                 # A in the pane, live, on screen
        for _ in range(2):                                                   # it ends, then a poll more
            seen.append(await poll(rig, entry(A, **YOUR_TURN), entry(B, **YOUR_TURN)))
        return seen
    assert asyncio.run(body()) == [ALIVE, IDLE, IDLE]


def test_one_that_finishes_while_its_page_is_hidden_is_ready_and_cleared_when_the_page_is_shown(tmp_path):
    # Catches: a hidden window taken as a look (the person was away), or the mark kept once the window is back with
    # that terminal in sight (or cleared only at the next poll).
    async def body():
        rig = Rig(tmp_path)
        page, _sink = rig.join()                                             # visible, on screen
        await poll(rig, entry(A, **WORKING), entry(B, **YOUR_TURN))
        await opened(rig, A)                                                 # A in the pane
        rig.terminal.report(page, "visible", False)                          # the window hidden
        seen = [await poll(rig, entry(A, **YOUR_TURN), entry(B, **YOUR_TURN))]  # A ends meanwhile
        rig.terminal.report(page, "visible", True)                           # shown again: no poll after
        seen.append(pushed(rig))
        return seen
    assert asyncio.run(body()) == [READY, IDLE]


def test_passing_over_with_an_arrow_does_not_clear_resting_on_it_does(tmp_path):
    # Catches: a row cleared while the pane showed its card (an arrow passing over it), or never cleared once the
    # attach rule attached it after its rest.
    async def body():
        rig = Rig(tmp_path)
        rig.join()
        await poll(rig, entry(A, **WORKING), entry(B, **YOUR_TURN))
        await opened(rig, B)
        seen = [await poll(rig, entry(A, **YOUR_TURN), entry(B, **YOUR_TURN))]  # ready
        await rig.table.call("select", {"session": A}, PAGE_CALLER)          # an arrow onto it: its card
        await rig.settle()
        seen.append(pushed(rig))
        await rig.clock.advance(1.0)                                         # it rests: the attach rule attaches
        await rig.settle()
        seen.append(pushed(rig))
        return seen
    assert asyncio.run(body()) == [READY, READY, IDLE]


def test_a_failed_or_misshapen_read_sets_nothing_clears_nothing_and_keeps_the_last_whole_words(tmp_path):
    # Catches: a failed read taken as the last one (A's «working» forgotten, so its end never marks it), or a mark
    # cleared because a misshapen read left its row out.
    async def body():
        rig = Rig(tmp_path)
        rig.join()
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        seen = [await poll(rig, entry(A, **WORKING), entry(B, **WORKING))]
        rig.cli.list_error = CliError("made-up list failure", CliResult(line, 1, "", ""))  # the list fails
        await read(rig, entry(A, **YOUR_TURN), entry(B, **WORKING))          # no row pushed
        rig.cli.list_error = None                                            # it reads again
        seen.append(await poll(rig, entry(A, **YOUR_TURN), entry(B, **WORKING)))  # ready all the same
        broken = {"kind": "background", "cwd": "/home/user/project-1"}       # no id, no start: misshapen
        await read(rig, entry(B, **YOUR_TURN), broken)                       # A missing from a misshapen read
        seen.append(await poll(rig, entry(A, **YOUR_TURN), entry(B, **WORKING)))  # still ready
        return seen
    assert asyncio.run(body()) == [ALIVE, READY, READY]


def test_the_setting_notify_changes_nothing_and_a_question_outranks(tmp_path):
    # Catches: the mark made only when a «finished» notification is let through, or a mark under the orange that
    # comes back when the question is answered.
    async def body():
        rig = Rig(tmp_path)
        rig.join()
        rig.settings.set_person_only("notify", "off")                        # no notification at all
        seen = [await poll(rig, entry(A, **WORKING), entry(C, **YOUR_TURN))]
        for state in (YOUR_TURN, APPROVAL, YOUR_TURN):                       # ends; asks; answered, its turn again
            seen.append(await poll(rig, entry(A, **state), entry(C, **YOUR_TURN)))
        return seen, events(rig)
    seen, made = asyncio.run(body())
    assert seen == [ALIVE, READY, ORANGE, IDLE] and made == []


@pytest.mark.parametrize("side", ["fake", "real"])
def test_a_row_that_finished_while_the_app_was_closed_is_ready_at_the_next_start_until_opened(tmp_path, side):
    # Catches: the marks lost at a restart (every finished row grey after a night), a start that tells nobody of it, or
    # tells of B too, or a mark that stays once the row is opened. Two starts over one store (the real one in the
    # test's folder).
    async def body():
        store = FakeReadyStore() if side == "fake" else ReadyStore(Env(environ(tmp_path / "home")))
        first = Rig(tmp_path / "1", [entry(A, **WORKING), entry(B, **YOUR_TURN)], ready=store)
        await launcher.start(first.backend)                                  # the load, the first read
        first.join()                                                         # a page
        before = pushed(first)                                               # A works
        await launcher.stop(first.backend)                                   # the end: the last write awaited
        second = Rig(tmp_path / "2", [entry(A, **YOUR_TURN), entry(B, **YOUR_TURN)], ready=store)  # A ended meanwhile
        await launcher.start(second.backend)                                 # the next start
        second.join()                                                        # its first page: no press
        at_start = pushed(second), pushed(second, B), [(e["kind"], e["key"]) for e in events(second)]
        await opened(second, A)                                              # a press on it
        after = pushed(second)
        await launcher.stop(second.backend)
        return before, at_start, after, await store.read()
    assert asyncio.run(body()) == (ALIVE, (READY, IDLE, [("finished", A)]), IDLE, ReadyFile([], []))


def test_a_start_marks_what_finished_while_closed_keeps_what_is_still_ready_and_never_a_new_row(tmp_path):
    # Catches: a kept mark lost, a row first seen at this start marked by its first read, one told that was ready
    # before, one that ended meanwhile told to nobody, or more than one write for that start.
    async def body():
        store = kept(ready=[A], working=[B])                                 # A ready at the close; B working then
        rig = Rig(tmp_path, [entry(A, **YOUR_TURN), entry(B, **YOUR_TURN), entry(C, **YOUR_TURN)], ready=store)
        await launcher.start(rig.backend)                                    # C is new
        rig.join()
        told = [(event["kind"], event["key"]) for event in events(rig)]
        return [pushed(rig, key) for key in (A, B, C)], told, await writes(rig)
    assert asyncio.run(body()) == ([READY, READY, IDLE], [("finished", B)], [ReadyFile([A, B], [])])


def test_written_when_the_kept_lists_change_never_at_every_poll(tmp_path):
    # Catches: a write at every poll, a flip from «working» to «your turn» written twice or not at all, or a look
    # that clears a mark left unwritten.
    async def body():
        rig = Rig(tmp_path)
        rig.join()
        await poll(rig, entry(A, **WORKING), entry(B, **YOUR_TURN))          # A works: kept
        first = await writes(rig)
        for _ in range(20):                                                  # twenty whole reads, no change
            await poll(rig, entry(A, **WORKING), entry(B, **YOUR_TURN))
        quiet = await writes(rig)
        await poll(rig, entry(A, **YOUR_TURN), entry(B, **YOUR_TURN))        # A's turn ends: ready
        flipped = await writes(rig)
        await opened(rig, A)                                                 # looked at: cleared
        await poll(rig, entry(A, **YOUR_TURN), entry(B, **YOUR_TURN))        # and a read after it
        return first, quiet, flipped, await writes(rig)
    one, two, three = ReadyFile([], [A]), ReadyFile([A], []), ReadyFile([], [])
    assert asyncio.run(body()) == ([one], [one], [one, two], [one, two, three])


def test_a_start_with_unchanged_rows_writes_nothing_and_one_that_drops_gone_rows_writes_once(tmp_path):
    # Catches: a write at every start (a file that is never left alone), an unsorted file taken as a change, or the
    # file growing with past sessions.
    async def body():
        same = kept(ready=[C, A], working=[B])                               # unsorted, as another hand could leave it
        rig = Rig(tmp_path / "1", [entry(A, **YOUR_TURN), entry(B, **WORKING), entry(C, **YOUR_TURN)], ready=same)
        await launcher.start(rig.backend)                                    # nothing changed since
        unchanged = await writes(rig)
        gone = kept(ready=[A, C], working=[B, D])                            # C and D no longer listed
        rig = Rig(tmp_path / "2", [entry(A, **YOUR_TURN), entry(B, **WORKING)], ready=gone)
        await launcher.start(rig.backend)
        return unchanged, await writes(rig)
    assert asyncio.run(body()) == ([], [ReadyFile([A], [B])])


def test_as_left_the_row_put_in_sight_at_the_start_is_never_lit(tmp_path):
    # Catches: the selected row marked by the first read and cleared at the page's first report (a dot that blinks
    # at the window's first picture, and two writes), or the other row that finished meanwhile left grey.
    async def body():
        store = kept(working=[A, B])                                         # both worked at the close
        rig = Rig(tmp_path, [entry(A, **YOUR_TURN), entry(B, **YOUR_TURN)], ready=store)  # both ended since
        rig.store.layout, rig.store.settings = {"selected": A}, {"start": "as_left"}  # «as I left it»: A
        tones = []                                                           # A's tone at every push
        rig.hub.subscribe(lambda state: tones.extend(r["tone"] for r in state["rows"] if r["key"] == A))
        await launcher.start(rig.backend)                                    # the load, the first read, the attach
        rig.join()                                                           # the page
        await rig.clock.advance(0.5)                                         # rested: A attached, in sight
        return "ready" in tones, pushed(rig, B), await writes(rig)
    assert asyncio.run(body()) == (False, READY, [ReadyFile([B], [])])


def test_a_first_read_that_failed_or_misshaped_keeps_the_restored_marks_and_writes_nothing(tmp_path):
    # Catches: the restored marks dropped by a read that failed or misshaped (a row left out of it), or a file
    # written from a read that did not list every row. Two starts over one record, so that the rows are own.
    async def body():
        record, store = FakeRecordStore(), kept()                            # one `record.json`, one `ready.json`
        first = Rig(tmp_path / "1", [entry(A, **WORKING), entry(B, **WORKING)], record=record, ready=store)
        await launcher.start(first.backend)
        first.join()
        await poll(first, entry(A, **YOUR_TURN), entry(B, **WORKING))        # A ready; B works
        await launcher.stop(first.backend)                                   # kept: A ready, B working
        second = Rig(tmp_path / "2", [entry(A, **YOUR_TURN), entry(B, **YOUR_TURN)], record=record, ready=store)
        line = CommandLine(("claude", "agents", "--json", "--all"), str(tmp_path / "home"))  # the list's line
        second.cli.list_error = CliError("made-up list failure", CliResult(line, 1, "", ""))  # the first read fails
        before = len(store.writes)                                           # the first start's writes
        await launcher.start(second.backend)
        second.join()
        second.cli.list_error = None                                         # it reads again, misshapen
        await read(second, entry(A, **YOUR_TURN), entry(B, **YOUR_TURN), {"kind": "background", "cwd": "/home/user/p"})
        seen, quiet = [pushed(second, A), pushed(second, B)], (await writes(second))[before:]  # stamped from the file
        await poll(second, entry(A, **YOUR_TURN), entry(B, **YOUR_TURN))     # the first whole read
        return seen + [pushed(second, A), pushed(second, B)], quiet, (await writes(second))[before:]
    assert asyncio.run(body()) == ([READY, IDLE, READY, READY], [], [ReadyFile([A, B], [])])


def test_an_unreadable_file_starts_with_no_mark_is_said_once_and_only_a_change_writes(tmp_path):
    # Catches: a damaged file that stops the start, lights rows by a guess, is said at every poll, or is written
    # over at every end with an empty file.
    async def body():
        store = kept(ready=[A], working=[B])
        store.unreadable = "made-up damage"                                  # the file cannot be read
        rig = Rig(tmp_path, [entry(A, **YOUR_TURN), entry(B, **YOUR_TURN)], ready=store)
        await launcher.start(rig.backend)
        rig.join()
        await poll(rig, entry(A, **YOUR_TURN), entry(B, **YOUR_TURN))        # a second read
        seen, quiet = [pushed(rig, A), pushed(rig, B)], await writes(rig)    # no mark; nothing written over it
        await poll(rig, entry(A, **WORKING), entry(B, **YOUR_TURN))          # a change
        said = [fields["error"] for kind, fields in rig.log.events if kind == "ready.unreadable"]
        return seen, quiet, await writes(rig), said
    assert asyncio.run(body()) == ([IDLE, IDLE], [], [ReadyFile([], [A])],
                                   ["ReadyStoreError: ready.json: made-up damage"])


DEEP = "[" * 100_000 + "]" * 100_000                                         # nested past what the parser's stack holds
LONG = '{"ready": [' + "1" * 5000 + '], "working": []}'                      # a number of 5000 digits: past 4300
LARGE = '{"ready": [], "working": []}' + " " * (1024 * 1024)                 # well formed, yet past the 1 MiB bound


@pytest.mark.parametrize("text", [DEEP, LONG, LARGE], ids=["nested", "digits", "large"])
def test_a_file_too_deep_too_long_or_too_large_never_stops_the_start(tmp_path, text):
    # Catches: an error of a damaged file that is not the store's leaving the start (the app does not open), a file
    # far larger than any real one read as marks, or one said at every poll or written over with nothing changed.
    async def body():
        path = tmp_path / "home" / "data" / "haides" / "ready.json"         # the real store's file
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")                              # damaged as the case says
        store = ReadyStore(Env(environ(tmp_path / "home")))                  # the real store over it
        rig = Rig(tmp_path / "1", [entry(A, **YOUR_TURN)], ready=store)
        await launcher.start(rig.backend)                                    # the load, the first read
        rig.join()
        await poll(rig, entry(A, **YOUR_TURN))                               # a second read, nothing changed
        said = [kind for kind, _fields in rig.log.events if kind == "ready.unreadable"]
        return pushed(rig), said, path.read_text(encoding="utf-8") == text
    assert asyncio.run(body()) == (IDLE, ["ready.unreadable"], True)


def test_a_failed_write_is_said_and_the_next_read_writes_again(tmp_path):
    # Catches: a write that failed and is never tried again while nothing changes (the file stale for good), or one
    # tried again at every poll once it worked.
    async def body():
        rig = Rig(tmp_path)
        rig.join()
        rig.adapters.ready.unwritable = "made-up full disk"                  # the disk refuses
        await poll(rig, entry(A, **WORKING))                                 # a change: the write fails
        await rig.settle()                                                   # its task ran (no flush: it would try again)
        failed = list(rig.adapters.ready.writes)
        rig.adapters.ready.unwritable = None                                 # the disk works again
        for _ in range(3):                                                   # the same read, three times
            await poll(rig, entry(A, **WORKING))
        said = [kind for kind, _fields in rig.log.events if kind == "ready.unwritten"]
        return failed, await writes(rig), said
    assert asyncio.run(body()) == ([], [ReadyFile([], [A])], ["ready.unwritten"])


def test_a_write_that_keeps_failing_is_said_once_and_again_after_a_success(tmp_path):
    # Catches: a log that grows by one line a poll for as long as the disk refuses, or a later streak of refusals,
    # after a write that worked, never said.
    def said(rig: Rig) -> int:                                               # the lines said so far
        return sum(1 for kind, _fields in rig.log.events if kind == "ready.unwritten")

    async def body():
        rig = Rig(tmp_path)
        rig.join()
        rig.adapters.ready.unwritable = "made-up full disk"                  # the disk refuses
        for _ in range(3):                                                   # three refused writes in a row
            await poll(rig, entry(A, **WORKING))                             # each read tries again
            await rig.settle()                                               # its task ran
        streak = said(rig)
        rig.adapters.ready.unwritable = None                                 # the disk works again
        await poll(rig, entry(A, **WORKING))                                 # written
        await rig.settle()
        rig.adapters.ready.unwritable = "made-up full disk"                  # and refuses again
        await poll(rig, entry(A, **YOUR_TURN))                               # a change: refused
        await rig.settle()
        return streak, said(rig), list(rig.adapters.ready.writes)
    assert asyncio.run(body()) == (1, 2, [ReadyFile([], [A])])


def test_with_no_store_the_marks_live_in_memory_as_before(tmp_path):
    # Catches: the frozen two-argument constructor broken, or a store of None (none attached, or None given to
    # `use_store`) that loads, writes or schedules a write (no loop runs here: a task would raise).
    rig = Rig(tmp_path)                                                      # a hub and a terminal
    marks = ReadyMarks(rig.hub, rig.terminal)                                # no store, no log
    marks.use_store(None, None)                                              # still none: in memory only
    asyncio.run(marks.load())                                                # nothing to read
    marks.read([row_from_entry(entry(A, **WORKING))], True)                  # outside any loop
    marks.read([row_from_entry(entry(A, **YOUR_TURN))], True)                # its turn ends
    stamped = marks.stamp([row_from_entry(entry(A, **YOUR_TURN))])          # ready
    asyncio.run(marks.flush())                                               # nothing to write
    assert [row.ready for row in stamped] == [True] and marks.look() is False and rig.adapters.ready.writes == []
