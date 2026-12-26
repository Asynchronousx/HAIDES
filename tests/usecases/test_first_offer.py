"""The first start's one offer to bring in the sessions that run outside the app (`usecases/first_offer`,
`usecases/own.adopt_all`), over the real wiring with the real claim policy, with Claude Code alone and with an account
beside it. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # a CLI that lists what runs elsewhere

import pytest                                                                # one case for each count

from ade.model.own import claimed                                            # the real policy
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page; an outside caller
from tests.fakes.first_offer_file import FakeFirstOfferFile                  # `first_offer.json` for two starts
from tests.fakes.record_store import FakeRecordStore                         # `record.json` for two starts
from tests.start_choice import CHOICE                                        # a start's model and effort
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes
from tests.usecases import two_rig                                           # a source beside Claude Code
from tests.usecases.test_readiness import scripted                           # what the CLI says of itself

A, B = "0000000a", "000000b7"                                                # two of the background
FOLDER = "/home/user/project-1"                                              # where the window starts one
PLAIN = "sid:00000000-0000-4000-8000-0000000000b1"                           # a plain terminal's
THREE = [entry(A), entry(B, state="blocked", status="waiting", waitingFor="input needed"), interactive()]
GONE = {"ok": False, "error": "first-offer: nothing is offered now: nothing was done"}


async def begun(tmp_path, entries, file, record=None, before=None) -> Rig:
    """A start of the app as the launcher starts it, its first check of the CLI ended, then one more read."""
    rig = Rig(tmp_path, entries, claim=claimed, record=record)
    rig.backend.first_offer._file = file                                     # the case's own
    if before is not None:
        before(rig)                                                          # what is wrong with the CLI
    await rig.backend.first_offer.load()                                     # first of all, as `serving.start`
    rig.settings.load()
    rig.join()
    await rig.sessions.load_record()
    await rig.sessions.poll_once()
    await rig.backend.readiness.now()                                        # checked
    await rig.sessions.poll_once()                                           # the next read
    return rig


def line(rig) -> "tuple | None":
    """The line as a page draws it; None: none."""
    said = rig.hub.state().get("first_offer")
    return said and (said["count"], said["words"], said["add"], said["later"])


def rows(rig) -> list:
    """The keys of the list as pushed."""
    return [row["key"] for row in rig.hub.state()["rows"]]


async def answers(rig, word: str, caller=PAGE_CALLER) -> dict:
    """The line's answer, as the page sends it."""
    return await rig.table.call("first-offer", {"answer": word}, caller)


@pytest.mark.parametrize("entries, said", [
    ([], None),
    ([interactive()], (1, "1 session runs outside HAIDES", "add it", "not now")),
    (THREE, (3, "3 sessions run outside HAIDES", "add them", "not now"))])
def test_a_first_start_says_how_many_run_outside(tmp_path, entries, said):
    # Catches: a line for nothing; «1 sessions»; a count that is not what New session lists.
    async def body():
        rig = await begun(tmp_path, entries, file := FakeFirstOfferFile("new"))
        listed = (await rig.table.call("elsewhere", {}, PAGE_CALLER))["result"]
        return line(rig), len(listed), rows(rig), file.writes, "first_offer" in rig.hub.state()
    seen, listed, shown, kept, there = asyncio.run(body())
    assert seen == said and listed == len(entries) and shown == [] and kept == ["open"]
    assert there is (said is not None)                                       # no key for a person it does not concern


def test_adding_them_brings_all_in_with_one_mark_and_leaves_the_selection_alone(tmp_path):
    # Catches: each selected in turn, one attached, woken or started; a write for each; the question that one has at that
    # moment told as if it had just asked; the line still there.
    async def body():
        store = FakeRecordStore()
        rig = await begun(tmp_path, THREE, file := FakeFirstOfferFile("new"), store)
        moved, writes = [], len(store.writes)
        rig.sessions.on_moved(moved.append)
        answer = await answers(rig, "add")
        await rig.clock.advance(5)
        await rig.settle()
        return rig, answer, moved, len(store.writes) - writes, file
    rig, answer, moved, writes, file = asyncio.run(body())
    assert answer == {"ok": True, "result": {"added": 3, "words":
        "3 sessions added. One that is open in a terminal opens here once it is closed there."}}
    assert rows(rig) == [PLAIN, B, A] and rig.hub.view.selected is None and moved == [] and rig.ptys == []
    assert writes == 1 and rig.hub.state()["events"] == [] and rig.hub.state()["need_you"] == 1
    assert line(rig) is None and file.offer == "over"
    assert {n for n, _ in rig.cli.calls} <= {"list_raw", "version", "auth_status", "logged_in"}  # nothing is started


def test_the_sessions_of_another_cli_are_counted_and_added_too(tmp_path):
    # Catches: an offer that knows Claude Code alone; a session of one source marked in the record of the other, or left
    # outside because its key is the same.
    async def body():
        rig, other = two_rig.both(tmp_path, THREE, two_rig.there(A), two_rig.elsewhere(), claim=claimed,
                                  can=replace(two_rig.ALL, elsewhere=True))
        rig.backend.first_offer._file = file = FakeFirstOfferFile("new")
        await rig.backend.first_offer.load()
        await two_rig.read(rig)
        await rig.backend.readiness.now()
        await two_rig.read(rig)
        before = line(rig)[:2]
        answer = await answers(rig, "add")
        await two_rig.read(rig)
        return before, answer["result"]["added"], sorted(rows(rig)), other.acts, line(rig), file.offer, \
            [record.entry(f"00000000-0000-4000-8000-{int(B, 16):012x}") is not None for _id, record in rig.sessions.records()]
    its = two_rig.its
    assert asyncio.run(body()) == ((5, "5 sessions run outside HAIDES"), 5, sorted([A, B, PLAIN, its(A), its(PLAIN)]), [], None,
                                   "over", [True, False])                   # B stands in the record of its own CLI alone


@pytest.mark.parametrize("entries, words", [
    ([entry(A)], "1 session added"), ([entry(A), entry(B)], "2 sessions added"),
    ([interactive()], "1 session added. It is open in a terminal, and opens here once it is closed there.")])
def test_what_is_said_after_it(tmp_path, entries, words):
    # Catches: the word about a terminal where none is open in one; «one that is open» of the only one.
    async def body():
        return await answers(await begun(tmp_path, entries, FakeFirstOfferFile("new")), "add")
    assert asyncio.run(body())["result"] == {"added": len(entries), "words": words}


@pytest.mark.parametrize("word, shown", [("add", [PLAIN, B, A]), ("not-now", [])])
def test_the_answer_holds_over_a_restart(tmp_path, word, shown):
    # Catches: a person asked at every start; a «not now» that adds them; an answer given twice.
    async def body():
        file, store = FakeFirstOfferFile("new"), FakeRecordStore()
        first = await begun(tmp_path / "1", THREE, file, store)
        await answers(first, word)
        twice = await answers(first, "add")
        await first.sessions.poll_once()
        second = await begun(tmp_path / "2", THREE, file, store)
        return twice, line(first), line(second), rows(second), file.writes
    assert asyncio.run(body()) == (GONE, None, None, shown, ["open", "over"])


def test_with_no_answer_it_stands_at_the_next_start(tmp_path):
    # Catches: an offer lost because the person closed the window to look at something else.
    async def body():
        file, store = FakeFirstOfferFile("new"), FakeRecordStore()
        await begun(tmp_path / "1", THREE, file, store)
        return line(await begun(tmp_path / "2", THREE, file, store)), file.writes
    seen, writes = asyncio.run(body())
    assert seen[0] == 3 and writes == ["open"]


def test_somebody_who_updates_is_never_asked(tmp_path):
    # Catches: the sessions that a person of 0.1.1 left outside offered again.
    async def body():
        rig = await begun(tmp_path, THREE, file := FakeFirstOfferFile("over"))
        return "first_offer" in rig.hub.state(), file.writes, await answers(rig, "add"), rows(rig)
    assert asyncio.run(body()) == (False, [], GONE, [])


@pytest.mark.parametrize("how", ["started", "adopted"])
def test_a_session_of_its_own_ends_the_offer(tmp_path, how):
    # Catches: a line that still asks somebody who has begun, or that comes back when that session is hidden.
    async def body():
        rig = await begun(tmp_path, THREE, file := FakeFirstOfferFile("new"))
        if how == "started":                                                 # a launch marks its new row own
            await rig.sessions.record.mark([rig.row(A)])
            await rig.sessions.poll_once()
        else:                                                                # from New session
            await rig.table.call("adopt", {"session": A}, PAGE_CALLER)
        after = line(rig)
        await rig.table.call("hide", {"session": A}, PAGE_CALLER)
        await rig.sessions.poll_once()
        return after, line(rig), file.offer, rows(rig)
    assert asyncio.run(body()) == (None, None, "over", [])


def test_those_that_end_while_it_stands_are_not_counted(tmp_path):
    # Catches: a count of sessions that are gone; a line with none; an offer over because they ended by themselves.
    async def body():
        rig = await begun(tmp_path, THREE, file := FakeFirstOfferFile("new"))
        seen = []
        for left in (THREE[1:], THREE[:1], [], THREE[:2]):
            rig.cli.entries = list(left)
            await rig.sessions.poll_once()
            seen.append(line(rig) and line(rig)[1])
            if not left:
                seen.append(await answers(rig, "add"))                       # pressed as the last one ended
        return seen, file.offer
    seen, offer = asyncio.run(body())
    assert seen == ["2 sessions run outside HAIDES", "1 session runs outside HAIDES", None, GONE,
                    "2 sessions run outside HAIDES"] and offer == "open"


@pytest.mark.parametrize("kind", ["claude-absent", "claude-not-logged-in", "claude-too-old"])
def test_the_first_steps_come_first(tmp_path, kind):
    # Catches: the offer in the place of «is signed out», or beside the card that says what to install.
    async def body():
        rig = await begun(tmp_path, THREE, file := FakeFirstOfferFile("new"), before=lambda rig: scripted(rig, kind))
        return line(rig), rig.hub.state()["rows_problem"] is not None, file.offer
    assert asyncio.run(body()) == (None, True, "open")


def test_nothing_is_said_before_the_cli_was_checked(tmp_path):
    # Catches: a line that comes and goes when the check ends with «signed out».
    async def body():
        rig = Rig(tmp_path, THREE, claim=claimed)
        rig.backend.first_offer._file = FakeFirstOfferFile("new")
        await rig.backend.first_offer.load()
        await rig.sessions.poll_once()
        return line(rig)
    assert asyncio.run(body()) is None


def test_a_disk_that_refuses_is_logged_and_this_run_goes_on(tmp_path):
    # Catches: a start that fails for a file nobody needs; an answer asked again in the same run.
    async def body():
        unread = await begun(tmp_path / "1", THREE, file := FakeFirstOfferFile("new"))
        file.refuses = True
        done = await answers(unread, "not-now")
        await unread.sessions.poll_once()
        after = line(unread)
        rig = await begun(tmp_path / "2", THREE, file)                       # it cannot be read either
        return done["ok"], after, line(rig), [n for n, _ in (*unread.log.events, *rig.log.events) if "offer" in n]
    assert asyncio.run(body()) == (True, None, None, ["first_offer.unwritten", "first_offer.unreadable"])


def test_an_outside_caller_cannot_answer_for_the_person(tmp_path):
    # Catches: a session that brings every other one into the list.
    async def body():
        rig = await begun(tmp_path, THREE, FakeFirstOfferFile("new"))
        answer = await answers(rig, "add", Caller(Via.CONTROL, None, "a script"))
        return answer["ok"], line(rig)[0], rows(rig)
    assert asyncio.run(body()) == (False, 3, [])


@pytest.mark.parametrize("outside, said", [([], []), ([interactive()], [None])])
def test_the_session_that_the_window_starts_is_never_told_as_one_outside(tmp_path, outside, said):
    """The list has the new session some reads before its start ends and it is the app's own. The line is left as it is
    meanwhile, and goes with the first session, as ever."""
    # Catches: «1 session runs outside HAIDES» for a moment on the start screen, over the very first session of a person.
    async def body():
        rig = await begun(tmp_path, list(outside), file := FakeFirstOfferFile("new"))
        rig.join()
        before, told, put = line(rig), [], rig.hub.put
        rig.hub.put = lambda part, value: (told.append(value) if part == "first_offer" else None, put(part, value))[1]
        start = asyncio.ensure_future(rig.table.call("start", {"folder": FOLDER, **CHOICE}, PAGE_CALLER))
        for _ in range(400):                                                 # its program runs in the pane
            if rig.ptys and rig.ptys[-1].opened:
                break
            await asyncio.sleep(0.001)
        rig.cli.entries.append(entry(A, cwd=FOLDER))                         # its CLI lists it…
        await rig.sessions.poll_once()                                       # …and a read of the app's comes first
        during = line(rig)
        rig.ptys[-1].end(0)                                                  # its launch ends
        answer = await start
        await rig.sessions.poll_once()
        return before, during, told, answer["ok"], line(rig), rows(rig), file.offer
    before, during, told, started, after, listed, kept = asyncio.run(body())
    assert during == before and [value and value["words"] for value in told] == said, (before, during, told)
    assert started and after is None and listed == [A] and kept == "over", (started, after, listed, kept)
