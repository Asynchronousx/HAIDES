"""A session started from one that is in a group (`start … beside`) stands in that group, right under it: a person's and a
caller's on Claude Code, one of another CLI, one of a CLI whose terminal the app keeps open; by CLI too, and after a
restart. A group that is gone meanwhile, a session in none, a start that fails or finds several: as any start, with no
word about it. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # an ability more

from ade.model.source import BACKGROUND                                      # how it starts one
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page; a script
from tests.start_choice import CHOICE                                        # every start's model and effort
from tests.usecases.held_app_rig import FOLDER as HELD_IN, HeldApp           # an app with such a CLI
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.test_groups import do                                    # one command, its answer
from tests.usecases.test_list_by_cli import rows                             # what each row stands in, and its key
from tests.usecases.test_move_two_sources import A, B, C, D, started, two    # two rows on each of two accounts
from tests.usecases.test_own import real                                      # a record that owns what it is told
from tests.usecases.test_start import FOLDER, launches_add                   # what a launch lists
from tests.usecases.two_rig import OTHER, THERE, its, there                  # the other account

NEW, SCRIPT = "0000000e", Caller(Via.CONTROL, label="made-up caller")        # the one started; who asks


async def start(rig, beside: str, who=SCRIPT, folder: str = FOLDER, **more) -> dict:
    """One start asked from the session `beside`, its reads done."""
    asked = asyncio.ensure_future(rig.table.call("start", {"folder": folder, "beside": beside, **CHOICE, **more}, who))
    await rig.settle()                                                       # a person's launch runs in the pane
    if who is PAGE_CALLER:
        rig.cli.entries = [*rig.cli.entries, entry(NEW)]; rig.pty.end(0)     # listed, and it ended
    for _ in range(12):                                                      # the reads after it
        await rig.settle(); await rig.clock.advance(1.0)
    return await asked


async def grouped(tmp_path) -> Rig:
    """The four, A and the other account's B in a group, then C under them."""
    rig = await started(two(tmp_path))
    await do(rig, "group", session=A, name="Shop", **{"with": its(B)}); await do(rig, "move", session=C, after=A)
    return rig


def test_a_start_from_a_session_in_a_group_stands_under_it_there(tmp_path):
    # Catches: the new one on top of the list, at the group's end, in no record of the groups, or drawn elsewhere first.
    async def body(who):
        rig = real(tmp_path, [entry(A), entry(D)])                           # its record has nobody's but its own
        await rig.sessions.load_record(); await rig.sessions.poll_once()
        for key in (A, D):
            await do(rig, "adopt", session=key)
        await do(rig, "group", session=A, name="Shop", **{"with": D}); was = rows(rig)
        rig.join(); seen, put = [], rig.hub.put
        def watched(part, value):
            """Each list pushed with the new one in it."""
            put(part, value)
            if part == "rows":
                seen.extend(row.get("in_group") for row in value if row["key"] == NEW)
        rig.hub.put = watched
        if who is SCRIPT:
            launches_add(rig, [entry(NEW)])
        answer = await start(rig, A, who)
        return was, answer, rows(rig), set(seen), [group.members for group in rig.adapters.groups.groups]
    for who in (SCRIPT, PAGE_CALLER):
        was, answer, now, seen, kept = asyncio.run(body(who))
        at = was.index(("group:1", A)) + 1
        assert answer["ok"] and answer["result"]["key"] == NEW, answer
        assert now == [*was[:at], ("group:1", NEW), *was[at:]] and seen == {"group:1"} and len(kept[0]) == 3


def test_another_cli_s_start_stands_under_its_own_heading_too(tmp_path):
    # Catches: a rule that knows Claude Code alone; by CLI a session under no heading, or a group in two pieces.
    async def body():
        rig = await grouped(tmp_path); run = rig.other.run
        rig.other.source = replace(rig.other.source, can=replace(rig.other.source.can, start=(BACKGROUND,)))  # a CLI that starts
        await rig.table.call("setting", {"name": "by_cli", "value": "on"}, PAGE_CALLER)

        async def launched(line):
            """The launch, then its session is listed."""
            rig.other.rows = (*rig.other.rows, there(NEW))
            return await run(line)
        rig.other.run = launched
        answer = await start(rig, its(B), folder=THERE, source=OTHER)
        return answer, rows(rig)
    answer, now = asyncio.run(body())
    part = f"group:1@cli:{OTHER}"
    assert answer["ok"], answer
    assert [one for one in now if one[0] == part] == [(part, its(B)), (part, its(NEW))]


def test_a_cli_whose_terminal_the_app_keeps_does_the_same(tmp_path):
    # Catches: a rule that stands in the one place where the lines of the other CLIs end.
    async def body():
        rig = await HeldApp(tmp_path).begin()
        try:
            first = await rig.started()
            made = (await rig.table.call("group", {"session": first, "name": "Shop"}, PAGE_CALLER))["result"]
            count = len(rig.terminals)
            asked = asyncio.ensure_future(rig.do("start", folder=HELD_IN, source="madeup", beside=first))
            await rig.until(lambda: len(rig.terminals) > count and rig.terminals[-1].opened)
            rig.says("state=working"); new = (await asked)["key"]
            await rig.passes(0.3)
            return made["group"], first, new, rows(rig), [one.members for one in rig.adapters.groups.groups]
        finally:
            await rig.end()
    group, first, new, now, kept = asyncio.run(body())
    assert now == [(group, first), (group, new)] and [[name[:len(key)] for name, key in zip(kept[0], (first, new))]] == [[first, new]]  # by conversation


def test_with_no_group_to_stand_in_it_is_a_start_as_any_other(tmp_path):
    # Catches: a start refused, or a word said, for a group that is gone; one that joins a group nobody asked for.
    async def body(case):
        rig = await grouped(tmp_path); was = rows(rig)
        launches_add(rig, [entry(NEW), *([entry("0000000f")] if case == "several" else [])] if case != "fails" else [])
        if case == "gone":                                                   # while the launch runs
            run = rig.cli.run_launch

            async def ended(line):
                """The group ended meanwhile."""
                await do(rig, "ungroup", group="Shop")
                return await run(line)
            rig.cli.run_launch = ended
        answer = await start(rig, {"loose": its(D), "unknown": "nobody"}.get(case, A))
        return was, answer, rows(rig)
    for case in ("loose", "unknown", "gone", "several", "fails"):
        was, answer, now = asyncio.run(body(case))
        assert answer["ok"] is (case != "fails"), (case, answer)
        assert dict(map(reversed, now)).get(NEW) is None, (case, now)        # in no group
        if case != "gone":
            assert [one for one in now if one[0]] == [one for one in was if one[0]], case  # the group as it was
