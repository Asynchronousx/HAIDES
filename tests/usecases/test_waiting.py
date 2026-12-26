"""«waiting» through the real wiring over the fakes: a session of Claude Code whose turn ends while a program that it
started runs on is «ready», then «waiting» once it was looked at, and «working» again with its next turn; the list says
`working` and `busy` all the while. A session of a CLI that says itself what it does is judged by its own word alone.
"""
import asyncio                                                               # the use cases are async

from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.fakes.scenes.ready_mark import sid                                # a conversation's id
from tests.fakes.scenes.waiting import ASKED, OVER, SAID, STOPPED            # a transcript's lines
from tests.unit.model.test_claude_turn_closed import written                 # them in a file
from tests.usecases.held_app_rig import HeldApp                              # a CLI whose terminals the app keeps
from tests.usecases.rig import Rig, entry                                    # Claude Code's sessions

A, B = "0000000a", "0000000b"                                                # the one that is told of; one in front
BEGAN = 1795000000000                                                        # both, before the transcript's lines
WORKS = dict(state="working", status="busy", startedAt=BEGAN)                # listed so in the turn and after it


def test_a_turn_that_ends_with_a_program_under_way_is_ready_then_waits_then_works_again(tmp_path):
    # Catches: «working» until the program ends; an answer that is never «ready»; a notice for it, or none at the end of
    # it all; «waiting» that stays while the next turn is under way.
    async def body():
        rig, path = Rig(tmp_path, []), tmp_path / "projects" / "-home-user-project-1" / f"{sid(A)}.jsonl"
        path.parent.mkdir(parents=True)
        rig.join()
        seen = []

        async def reads(*lines, **state) -> None:
            written(path, *lines)
            rig.transcripts_reader.files[path] = path.read_bytes()
            rig.cli.entries = [entry(A, sessionId=sid(A), **{**WORKS, **state}), entry(B, startedAt=BEGAN)]
            await rig.sessions.poll_once()
            look()

        def look() -> None:
            one = next(r for r in rig.hub.state()["rows"] if r["key"] == A)
            seen.append((one["tone"], one["words"], one["group"], [e["kind"] for e in rig.hub.state()["events"]]))

        async def opens(key: str) -> None:
            await rig.table.call("select", {"session": key, "open": True}, PAGE_CALLER)
            await rig.settle()

        await reads(ASKED)
        await opens(B)
        await reads(ASKED, SAID)                                             # a hook may still run
        await reads(ASKED, SAID, OVER)                                       # it stands at one read, then at two
        await reads(ASKED, SAID, OVER)
        await opens(A)
        look()
        await opens(B)
        await reads(ASKED, SAID, OVER)
        await reads(ASKED, SAID, OVER, ASKED)                                # the next turn, its person's hand
        await reads(ASKED, SAID, OVER, ASKED, STOPPED)
        await reads(ASKED, SAID, OVER, ASKED, STOPPED)
        await reads(ASKED, SAID, OVER, ASKED, STOPPED, state="done", status="idle")
        return seen
    works, waits = ("alive", "working", "working", []), ("waits", "waiting", "done", [])
    assert asyncio.run(body()) == [works, works, works, ("ready", "ready", "done", []), waits, waits, works, works,
                                   waits, ("dim", "", "done", ["finished"])]


def test_a_turn_that_begins_is_never_told_as_the_end_of_the_one_before(tmp_path):
    # Catches: «waiting» for two seconds at the start of a turn: Claude Code lists `busy` some 60 ms before the prompt
    # stands in its record, which ends with the last turn until then; or a session that waits when the app starts drawn
    # at work, and «ready» after it.
    async def body(*reads):
        rig, path = Rig(tmp_path, []), tmp_path / "projects" / "-home-user-project-1" / f"{sid(A)}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        seen = []
        for lines, state in reads:
            written(path, *lines)
            rig.transcripts_reader.files[path] = path.read_bytes()
            rig.cli.entries = [entry(A, sessionId=sid(A), **{**WORKS, **state})]
            await rig.sessions.poll_once()
            seen.append(next(r["words"] for r in rig.hub.state()["rows"] if r["key"] == A))
        return seen
    over, begun = (ASKED, SAID, OVER), (ASKED, SAID, OVER, ASKED)            # the last turn; the next one's prompt
    rests, works = dict(state="done", status="idle"), {}
    assert asyncio.run(body((over, rests), (over, works), (begun, works))) == ["", "working", "working"]
    assert asyncio.run(body(((ASKED,), works), (over, works), (begun, works))) == ["working"] * 3  # queued
    assert asyncio.run(body((over, works), (over, works))) == ["waiting", "waiting"]  # as the app starts


def test_another_cli_says_itself_when_its_turn_is_over(tmp_path):
    # Catches: a rule of Claude Code's record put to a CLI that has none.
    async def body():
        app = await HeldApp(tmp_path).begin()
        app.join()
        key = await app.started()
        app.says("state=working")
        await app.passes(1)
        row = next(one for one in app.rows() if one["key"] == key)
        await app.end()
        return row["state"], row["status"], row["words"], row["tone"]
    assert asyncio.run(body()) == ("working", "busy", "working", "alive")
