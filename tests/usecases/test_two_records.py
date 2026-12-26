"""What a person puts away, takes back, names and pins, with two sources that each keep a record. Their sessions bear
the same short ids and the same conversations, as when one account's folder was copied to make another's. Would catch: a
session put away in one account because its copy was in the other, or an entry of the history brought back, forgotten or
gone on with by the wrong CLI: a conversation deleted for good that nobody asked to delete.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # a transcript's line
from dataclasses import replace                                              # an ability more

import pytest                                                                # one case a source

from ade.model.resumable import Opening                                      # how a conversation began
from ade.model.source import LINE, Capabilities                              # what a CLI offers
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.fakes.source import FakeConversations                             # the second one's history
from tests.usecases.two_rig import A, ALL, B, OTHER, both, drawn, elsewhere, entry, interactive, its, read, there

SAID = {"type": "user", "message": {"role": "user", "content": "made-up here"}}  # a first message, in a transcript


def sid(key: str) -> str:
    """The conversation of the row `key` in either list (the rig's own rule)."""
    return f"00000000-0000-4000-8000-{int(key, 16):012x}"                    # the same id in both


async def do(rig, name: str, **args) -> object:
    """One command of the page, which must work; what it answers."""
    answer = await rig.table.call(name, args, PAGE_CALLER)                   # as the page sends it
    assert answer["ok"] is True, (name, args, answer)                        # not refused
    return answer["result"]


async def refused(rig, name: str, **args) -> str:
    """One command of the page, which must be refused; its words."""
    answer = await rig.table.call(name, args, PAGE_CALLER)                   # as the page sends it
    assert answer["ok"] is False, (name, args, answer)                       # nothing done
    return answer["error"]


async def history(rig) -> "list[str]":
    """The history as the panel lists it: each entry's conversation, by its name across the sources."""
    return [row["session_id"] for row in await do(rig, "history")]           # the last hidden first


def asked(rig) -> "list[str]":
    """What was asked of Claude Code but its list, by name."""
    return [name for name, _ in rig.cli.calls if name != "list_raw"]         # stop, remove, resume…


async def begun(rig) -> None:
    """A start: both records, then both lists."""
    await rig.sessions.load_record()                                         # as the last run left them
    await read(rig)                                                          # each its own


@pytest.mark.parametrize("mine, copy, name, program", [
    (A, its(A), sid(A), "claude"), (its(A), A, its(sid(A)), OTHER)])
def test_a_session_put_away_leaves_its_copy_and_comes_back_by_its_own_cli(tmp_path, mine, copy, name, program):
    """Stopped by its own CLI, in the history under a name that says whose it is, restored by that name."""
    async def case():
        rig, other = both(tmp_path, [entry(A)], there(A))
        await begun(rig)
        rig.join()                                                           # a page shows the pane
        answer = await do(rig, "hide", session=mine)                         # a live background row: stopped too
        away, stops, listed = drawn(rig), [bool(asked(rig)), bool(other.acts)], await history(rig)
        await do(rig, "restore", session_id=listed[0])                       # its row in the history, pressed
        await rig.clock.advance(1)                                           # the attach rule's rest
        now = drawn(rig), rig.hub.view.selected, rig.pty.opened.argv[0]      # the list, and what the pane runs
        return (answer, away, stops, listed), now, await history(rig)
    gone, back, after = asyncio.run(case())
    assert gone == ({"hidden": mine, "session_id": name}, [copy], [mine == A, mine != A], [name])
    assert back == ([A, its(A)], mine, program) and after == []              # opened, never resumed: it is listed


def test_an_entry_is_forgotten_in_its_own_record_after_its_own_clis_delete(tmp_path):
    """Both copies are in the history; the second account's is deleted for good. The first one's stays."""
    async def case():
        rig, other = both(tmp_path, [entry(A)], there(A))
        await begun(rig)
        for key in (A, its(A)):                                              # one after the other
            await do(rig, "hide", session=key)
            await rig.clock.advance(1)
        both_away = await history(rig)
        other.outcomes["delete"] = (1, "", "made-up refusal\n")              # its CLI keeps it
        no, kept = await refused(rig, "forget", session_id=its(sid(A))), await history(rig)
        other.outcomes["delete"], other.rows = (0, "", ""), ()               # now it does not
        done = await do(rig, "forget", session_id=its(sid(A)))
        return both_away, no, kept, done["forgotten"], await history(rig), asked(rig), other.acts, rig.adapters.record
    both_away, no, kept, done, left, here, acts, store = asyncio.run(case())
    assert both_away == kept == [its(sid(A)), sid(A)] and "made-up refusal" in no  # refused: nothing dropped
    assert done == its(sid(A)) and left == [sid(A)]                          # that one, by its name
    assert store.of(OTHER).record.entries == {} and list(store.record.entries) == [sid(A)]  # each in its own file
    assert here == ["stop"] and acts == [("stop", A), ("delete", A), ("delete", A)]  # Claude Code: no delete asked


def test_the_history_is_one_and_is_forgotten_as_one(tmp_path):
    """The last hidden first whoever holds it, each with its own first words; one its CLI keeps is said by its name."""
    async def case():
        past = FakeConversations()
        past.openings[sid(A)] = Opening(sid(A), None, "made-up there", None)
        stopped = {"pid": None}                                              # hidden with no stop
        rig, other = both(tmp_path, [entry(A, **stopped), entry(B, **stopped)], there(A, **stopped),
                          there(B, **stopped), past=past)
        await begun(rig)
        rig.transcripts_reader.write(sid(A), json.dumps(SAID).encode() + b"\n")
        for key in (A, its(A), its(B), B):
            await do(rig, "hide", session=key)
            await rig.clock.advance(1)
        rows = await do(rig, "history")
        rig.cli.entries, rig.cli.outcomes["remove"] = [entry(B, **stopped)], (1, "", "made-up: no\n")  # one it keeps
        await rig.sessions.poll_once()
        other.rows = ()
        await rig.sessions.poll_once(its(A))
        return rows, await do(rig, "forget-all"), await history(rig)
    rows, done, left = asyncio.run(case())
    assert [row["session_id"] for row in rows] == [sid(B), its(sid(B)), its(sid(A)), sid(A)]
    assert [row["prompt"] for row in rows] == [None, None, "made-up there", "made-up here"]  # each its own reader's
    assert done["forgotten"] == [its(sid(B)), its(sid(A)), sid(A)] and left == [sid(B)]
    assert [(one["session_id"], "made-up: no" in one["error"]) for one in done["failed"]] == [(sid(B), True)]


def test_everything_is_put_away_at_once_and_each_is_stopped_by_its_own_cli(tmp_path):
    """`hide-all` with two lists: one press, both empty, one stop each; one that fails is back in its own list."""
    async def case():
        rig, other = both(tmp_path, [entry(A), entry(B)], there(A), there(B))
        await begun(rig)
        other.outcomes["stop"] = (1, "", "made-up refusal\n")                # its sessions go on
        done = await do(rig, "hide-all")
        return done, drawn(rig), asked(rig), other.acts, await history(rig)
    done, left, here, acts, away = asyncio.run(case())
    assert sorted(done["hidden"]) == [A, B] and left == [its(B), its(A)]     # Claude Code's away; the others back
    assert here == ["stop", "stop"] and sorted(acts) == [("stop", A), ("stop", B)] and sorted(away) == [sid(A), sid(B)]


def test_a_name_and_a_pin_are_of_one_copy_alone(tmp_path):
    """Two pinned, one in each account: the pinned ones first by their own start; a name given to one of two copies."""
    async def case():
        rig, _other = both(tmp_path, [entry(A), entry(B)], there(A), there(B))
        await begun(rig)
        await do(rig, "rename", session=its(A), label="made-up label")
        await do(rig, "pin", session=its(A))
        await do(rig, "pin", session=A)
        state = rig.hub.state()["rows"]
        await do(rig, "pin", session=its(A))                                 # and off again
        return [(row["key"], row["pinned"], row["name"]) for row in state], drawn(rig), rig.adapters.record
    rows, after, store = asyncio.run(case())
    assert rows == [(A, True, f"made-up text {A}"), (its(A), True, "made-up label"),
                    (B, False, f"made-up text {B}"), (its(B), False, f"made-up text {B}")]
    assert after == [A, B, its(B), its(A)]                                   # back at its start's place
    assert (store.of(OTHER).record.entries[sid(A)].label, store.record.entries[sid(A)].label) == ("made-up label", None)


def test_a_cli_that_offers_no_stop_and_no_delete_keeps_its_session_out_of_sight(tmp_path):
    """Hidden while it runs, with nothing asked of it, and it stays hidden; not forgotten while it is listed (it would
    be back as the app's own at the next read); forgotten once it is not."""
    async def case():
        rig, other = both(tmp_path, [entry(A)], there(B), can=Capabilities(LINE))
        await begun(rig)
        await do(rig, "hide", session=its(B))
        await rig.sessions.poll_once(its(B))                                 # it runs on
        away = drawn(rig), await history(rig)
        no = await refused(rig, "forget", session_id=its(sid(B)))
        kept = await history(rig)
        other.rows = ()                                                      # it ended
        await rig.sessions.poll_once(its(B))
        await do(rig, "forget", session_id=its(sid(B)))
        return away, no, kept, await history(rig), other.acts
    away, no, kept, left, acts = asyncio.run(case())
    assert away == ([A], [its(sid(B))]) and "offers no delete: nothing was forgotten" in no
    assert kept == [its(sid(B))] and left == [] and acts == []               # nothing it would refuse was asked


def test_the_filter_finds_what_either_source_put_away(tmp_path):
    """Typed in the list's filter: the hidden ones of both, under the names `restore` takes."""
    async def case():
        rig, _other = both(tmp_path, [entry(A, pid=None)], there(B, pid=None))
        await begun(rig)
        await do(rig, "hide", session=A)
        await rig.clock.advance(1)
        await do(rig, "hide", session=its(B))
        await do(rig, "filter", text="made-up text")
        return [row["session_id"] for row in rig.hub.state()["search"]["hidden"]]
    assert asyncio.run(case()) == [its(sid(B)), sid(A)]                      # the last hidden first


def test_a_session_of_another_terminal_is_opened_into_the_app_in_its_own_record(tmp_path):
    """Both accounts list one from outside the app: `adopt` makes one of them the app's own, and that one alone."""
    async def case():
        can = replace(ALL, elsewhere=True)                                   # it lists what was started outside
        rig, _other = both(tmp_path, [interactive()], elsewhere(), can=can, claim=lambda *_: frozenset())  # nobody's
        await begun(rig)
        first, key = drawn(rig), its(f"sid:{interactive()['sessionId']}")
        offered = [row["key"] for row in await do(rig, "elsewhere")]
        await do(rig, "adopt", session=key)
        return first, sorted(offered), key, drawn(rig), rig.adapters.record
    first, offered, key, after, store = asyncio.run(case())
    assert first == [] and offered == sorted([key, key.removeprefix(f"{OTHER}/")]) and after == [key]
    assert list(store.of(OTHER).record.entries) == [interactive()["sessionId"]] and store.record.entries == {}


def test_one_that_is_not_listed_any_more_comes_back_asleep_and_is_woken_by_its_own_cli(tmp_path):
    """The restore of an ended session: its row, then its own CLI's resume."""
    async def case():
        rig, other = both(tmp_path, [entry(A)], there(A))
        await begun(rig)
        await do(rig, "hide", session=its(A))
        other.rows = ()                                                      # deleted there, or ended
        await rig.sessions.poll_once(its(A))
        await do(rig, "restore", session_id=its(sid(A)))
        row = next(row for row in rig.hub.state()["rows"] if row["key"] == its(A))  # drawn
        await rig.settle()
        return row["recorded"], [line.argv for line in other.lines], asked(rig)
    assert asyncio.run(case()) == (True, [(OTHER, "resume", sid(A), "--name", "made-up text 0000000a")], [])  # and its name


def test_a_restore_whose_row_runs_another_conversation_now_is_refused(tmp_path):
    """`/clear` in the hidden session: its short id is listed with a new conversation, and one row cannot draw both."""
    async def case():
        rig, other = both(tmp_path, [entry(A)], there(A, pid=None))
        await begun(rig)
        await do(rig, "hide", session=its(A))
        other.rows = (there(A, sessionId=sid("000000c1")),)                  # the same row
        await rig.sessions.poll_once(its(A))
        return await refused(rig, "restore", session_id=its(sid(A))), await history(rig)
    no, left = asyncio.run(case())
    assert "restore" in no and "another conversation" in no and left == [its(sid(A))]  # nothing written
