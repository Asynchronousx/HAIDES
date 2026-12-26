"""Groups through the table over the fakes: made, joined, left, named, folded, pinned, moved whole and ended, at once and
with no read of the list; kept in one file through a restart, a `/clear`, a hide and its restore; dropped with a
conversation nothing is known of; two accounts in one group; what an older build finds; refusals in words; an outside
caller. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # cases

from ade import serving                                                      # what the start says in the window
from ade.model.groups import Group                                           # what a last run kept
from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.usecases.rig import Rig, Sink, entry, interactive                 # the real wiring over the fakes
from tests.usecases.test_hide import LOW, MID, OUTSIDE, TOP, sid, three      # three listed rows, MID selected
from tests.usecases.test_move_two_sources import A, B, C, D, its, started, two  # two accounts' lists
from tests.usecases.two_rig import OTHER                                     # the other account's id

G = "group:1"                                                                # the first group's id


def drawn(rig) -> list:
    """The pushed rows' keys, in order, a pinned one with a `*`, one of a group behind the group's number."""
    return [(r["in_group"][6:] + "/" if "in_group" in r else "") + r["key"] + "*" * r["pinned"]
            for r in rig.hub.state()["rows"]]                                # as drawn


def groups(rig) -> list:
    """The pushed groups, in order: number, name, `-` when folded, `*` when pinned."""
    return [g["id"][6:] + " " + g["name"] + "-" * g["folded"] + "*" * g["pinned"]
            for g in rig.hub.state().get("groups", [])]                      # as pushed


async def do(rig, command: str, caller=PAGE_CALLER, **args):
    """One command: its result, or its words."""
    answer = await rig.table.call(command, args, caller)                     # through the table
    return answer["result"] if answer["ok"] else answer["error"]


def test_a_list_with_no_group_is_pushed_and_written_as_it_was(tmp_path):
    # Catches: a new part of the tree, a field of a row, or a file, for a person who groups nothing.
    async def body():
        rig = await three(tmp_path)
        await do(rig, "move", session=LOW, before=TOP)
        return "groups" in rig.hub.state(), [r for r in rig.hub.state()["rows"] if "in_group" in r], \
            rig.adapters.groups.writes
    assert asyncio.run(body()) == (False, [], [])


def test_a_group_is_made_with_no_read_no_selection_moved_and_nothing_said(tmp_path):
    # Catches: a group that asks Claude Code for its list, moves the selection or notifies.
    async def body():
        rig = await three(tmp_path)
        was = (len(rig.cli.lines), rig.hub.view.selected, rig.hub.state()["events"], len(rig.ptys), rig.fed())
        done = await do(rig, "group", session=LOW, **{"with": TOP})
        now = (len(rig.cli.lines), rig.hub.view.selected, rig.hub.state()["events"], len(rig.ptys), rig.fed())
        return done, was == now, drawn(rig), groups(rig), [r["number"] for r in rig.hub.state()["rows"]], \
            rig.adapters.groups.groups
    done, still, rows, there, numbers, kept = asyncio.run(body())
    assert done == {"key": LOW, "place": 2, "of": 3, "pinned": False, "group": G, "made": True} and still
    assert rows == ["1/" + TOP, "1/" + LOW, MID] and there == ["1 project-1"] and numbers == [1, 2, 3]
    assert [(g.id, g.members) for g in kept] == [(G, (sid(TOP), sid(LOW)))]  # written at once


def test_a_pin_and_a_place_are_given_up_and_the_group_has_the_pin(tmp_path):
    # Catches: a session of a group that keeps a pin or a number in its record.
    async def body():
        rig = await three(tmp_path)
        await do(rig, "pin", session=MID)
        await do(rig, "move", session=LOW, before=TOP)
        await do(rig, "group", session=LOW, name="Shop", **{"with": MID})
        kept = rig.adapters.record.record.entries                            # as written
        seen = [drawn(rig), groups(rig), [(kept[sid(k)].pinned_at, kept[sid(k)].place) for k in (MID, LOW)]]
        await do(rig, "group-set", group=G, pinned=False)
        return seen + [drawn(rig), groups(rig)]
    assert asyncio.run(body()) == [["1/" + MID, "1/" + LOW, TOP], ["1 Shop*"], [(None, None)] * 2,
                                   [TOP, "1/" + MID, "1/" + LOW], ["1 Shop"]]


def test_a_session_joins_leaves_and_moves_through_a_group(tmp_path):
    # Catches: `into` that does not hold, a session left behind, or a group that outlives its last session.
    async def body():
        rig = await three(tmp_path)
        seen = [(await do(rig, "group", session=MID))["made"], drawn(rig)]   # a group of one
        for command, args in (("move", {"session": TOP, "after": MID}), ("move", {"session": LOW, "into": G}),
                              ("move", {"session": LOW, "after": TOP, "into": "none"}), ("ungroup", {"session": MID}),
                              ("group", {"session": LOW, "with": TOP}), ("ungroup", {"group": G})):
            done = await do(rig, command, **args)
            assert isinstance(done, dict), done
            seen.append(drawn(rig))
        return seen, groups(rig), rig.adapters.groups.groups
    seen, there, kept = asyncio.run(body())
    assert seen == [True, [TOP, "1/" + MID, LOW], ["1/" + MID, "1/" + TOP, LOW], ["1/" + LOW, "1/" + MID, "1/" + TOP],
                    ["1/" + MID, "1/" + TOP, LOW], ["1/" + TOP, MID, LOW], ["1/" + TOP, "1/" + LOW, MID],
                    [TOP, LOW, MID]]
    assert there == [] and kept == ()


def test_a_pin_on_a_session_of_a_group_takes_it_out_and_on_top(tmp_path):
    # Catches: a pin that is kept and never seen, because the group's place wins.
    async def body():
        rig = await three(tmp_path)
        await do(rig, "group", session=LOW, **{"with": MID})
        seen = [await do(rig, "pin", session=LOW), drawn(rig)]
        await do(rig, "group", session=LOW, **{"with": MID})
        return seen + [await do(rig, "move", session=LOW, before=TOP, pinned=True), drawn(rig)]
    assert asyncio.run(body()) == [{"key": LOW, "pinned": True}, [LOW + "*", TOP, "1/" + MID],
                                   {"key": LOW, "place": 1, "of": 3, "pinned": True}, [LOW + "*", TOP, "1/" + MID]]


def test_named_folded_and_carried_whole(tmp_path):
    # Catches: a name emptied, a fold not kept, or a group carried a session at a time.
    async def body():
        rig = await three(tmp_path)
        await do(rig, "group", session=LOW, **{"with": MID})
        seen = [await do(rig, "group-set", group=G, name="  Release\n1.2 ", folded=True),
                await do(rig, "group-set", group="Release 1.2", name=" "), groups(rig)]
        seen += [await do(rig, "group-move", group=G, before=TOP), drawn(rig), rig.adapters.groups.groups[0].folded]
        return seen + [await do(rig, "group-move", group=G, after=TOP), drawn(rig)]
    named = {"group": G, "name": "Release 1.2", "folded": True, "pinned": False}
    assert asyncio.run(body()) == [named, named, ["1 Release 1.2-"], {"group": G, "place": 1, "of": 3, "pinned": False},
                                   ["1/" + MID, "1/" + LOW, TOP], True, {"group": G, "place": 2, "of": 3, "pinned": False},
                                   [TOP, "1/" + MID, "1/" + LOW]]


def test_all_of_it_is_there_after_a_restart_and_a_poll_writes_nothing(tmp_path):
    # Catches: groups lost by a start, or a file written at every read.
    async def body():
        rig = await three(tmp_path)
        await do(rig, "group", session=LOW, name="Shop", **{"with": TOP})
        await do(rig, "group-set", group=G, folded=True, pinned=True)
        written = len(rig.adapters.groups.writes)
        await rig.sessions.poll_once()
        assert len(rig.adapters.groups.writes) == written == 2
        two = Rig(tmp_path / "2", [entry(TOP), entry(MID), entry(LOW)], record=rig.adapters.record)  # the same files
        two.adapters.groups.groups = rig.adapters.groups.groups
        await two.sessions.load_record(); await two.sessions.poll_once()
        return drawn(two), groups(two)
    assert asyncio.run(body()) == (["1/" + TOP, "1/" + LOW, MID], ["1 Shop-*"])


def test_a_clear_a_hide_and_its_restore_keep_the_place_and_a_forgotten_one_leaves(tmp_path):
    # Catches: a session out of its group because its conversation changed, or was away; a name of nobody kept.
    async def body():
        rig = await three(tmp_path)
        await do(rig, "group", session=LOW, **{"with": MID})
        cleared = "00000000-0000-4000-8000-0000000000ee"                     # `/clear`: a new conversation
        rig.cli.entries = [entry(TOP), entry(MID, sessionId=cleared), entry(LOW)]
        await rig.sessions.poll_once()
        seen = [drawn(rig), rig.adapters.groups.groups[0].members]
        await do(rig, "hide", session=LOW)
        seen += [drawn(rig)]
        await do(rig, "restore", session_id=sid(LOW)); await rig.sessions.poll_once()
        seen += [drawn(rig)]
        await do(rig, "hide", session=LOW); rig.cli.entries = [entry(TOP), entry(MID, sessionId=cleared)]
        await rig.sessions.poll_once(); await do(rig, "forget", session_id=sid(LOW)); await rig.sessions.poll_once()
        return seen, cleared, rig.adapters.groups.groups[0].members
    seen, cleared, left = asyncio.run(body())
    whole = [TOP, "1/" + MID, "1/" + LOW]
    assert seen == [whole, (cleared, sid(LOW)), [TOP, "1/" + MID], whole] and left == (cleared,)


def test_a_group_with_nothing_to_draw_is_not_pushed_and_is_kept(tmp_path):
    # Catches: a line with nothing under it, or a group lost with its last session hidden.
    async def body():
        rig = await three(tmp_path)
        await do(rig, "group", session=LOW)
        await do(rig, "hide", session=LOW)
        return groups(rig), len(rig.adapters.groups.groups)
    assert asyncio.run(body()) == ([], 1)


def test_newest_first_puts_the_group_where_its_newest_session_started(tmp_path):
    # Catches: `move newest` that leaves a group where a hand put it; a list that does not say that one stands so.
    async def body():
        rig = await three(tmp_path)
        await do(rig, "group", session=MID, **{"with": LOW})                 # TOP [LOW MID]
        by_hand = ["placed" in rig.hub.state()["groups"][0]]                 # LOW stands over a newer one
        await do(rig, "move", newest=True)
        by_hand.append("placed" in rig.hub.state()["groups"][0])             # both by their starts
        await do(rig, "group-move", group=G, before=TOP)
        by_hand.append("placed" in rig.hub.state()["groups"][0])             # the group itself moved
        await do(rig, "move", newest=True)
        return drawn(rig), [*by_hand, "placed" in rig.hub.state()["groups"][0]]
    assert asyncio.run(body()) == ([TOP, "1/" + MID, "1/" + LOW], [True, False, True, False])


def test_two_accounts_share_a_group_and_each_record_gives_up_its_own(tmp_path):
    # Catches: a group of one account only, a session dropped because the other account's record does not know it, or a
    # group emptied by an account that was not read yet.
    async def body():
        rig = await started(two(tmp_path))                                   # D' C B' A
        await do(rig, "group", session=A, **{"with": its(D)})
        seen = [drawn(rig)]
        for key in ("", its(D), ""):
            await rig.sessions.poll_once(key); seen.append(drawn(rig))
        rig.backend.sources.remove(OTHER)                                    # that account leaves the app
        await rig.sessions.poll_once()
        return seen, drawn(rig), len(rig.adapters.groups.groups[0].members)
    seen, alone, kept = asyncio.run(body())
    assert seen == [["1/" + its(D), "1/" + A, C, its(B)]] * 4 and alone == ["1/" + A, C] and kept == 2


def test_a_damaged_file_costs_the_groups_alone_and_a_disk_that_refuses_is_said(tmp_path):
    # Catches: a start that fails for `groups.json`, or a name or an id in the log.
    async def body():
        rig = Rig(tmp_path, [entry(TOP), entry(MID)])
        rig.adapters.groups.damaged = "not JSON"
        await rig.sessions.load_record(); await rig.sessions.poll_once()
        rig.adapters.groups.unwritable = "no room"
        done = await do(rig, "group", session=MID, name="Secret", **{"with": TOP})
        return done["group"], drawn(rig), [e for e in rig.log.events if e[0].startswith("groups.")]
    id, rows, said = asyncio.run(body())
    assert id == G and rows == ["1/" + TOP, "1/" + MID]
    assert [e[0] for e in said] == ["groups.unreadable", "groups.unwritten"] and "Secret" not in str(said)


def test_a_file_with_one_wrong_group_keeps_the_others_and_the_window_says_it_once(tmp_path):
    # Catches: a damage that only the log knows; the groups kept in memory alone, gone at the next start.
    async def body():
        rig = Rig(tmp_path, [entry(TOP), entry(MID)])
        rig.adapters.groups.groups, rig.adapters.groups.lost = (Group(G, "Shop", (sid(TOP), sid(MID)), 1.0),), 1
        await rig.sessions.load_record(); await rig.sessions.poll_once()
        said = []
        for _start_and_a_read in range(2):                                   # as the start says it, then every read
            await serving._troubles(rig.backend); said.append(rig.hub.state()["settings"]["problems"])
        return drawn(rig), said, [[g.name for g in one] for one in rig.adapters.groups.writes]
    rows, (first, again), written = asyncio.run(body())
    assert rows == ["1/" + TOP, "1/" + MID] and written == [["Shop"]] and first == again and len(first) == 1
    words = first[0]["message"]
    assert words.startswith("One group of the list could not be read") and "groups.json.unreadable-" in words


def test_what_an_older_build_gave_a_session_meanwhile_does_not_show(tmp_path):
    # Catches: a pin put by 0.1 on a session of a group, drawn in the middle of the group or sending it elsewhere.
    async def body():
        rig = await three(tmp_path)
        await do(rig, "pin", session=LOW)                                    # as 0.1 would leave the record
        rig.sessions.groups.change([Group(G, "Shop", (sid(MID), sid(LOW)), 1.0)])
        rig.sessions.order_again()
        seen = [drawn(rig)]
        await do(rig, "ungroup", session=LOW)
        return seen + [drawn(rig)]
    assert asyncio.run(body()) == [[TOP, "1/" + MID, "1/" + LOW], [TOP, "1/" + MID, LOW]]


@pytest.mark.parametrize("command, args, words", [
    ("group", {"session": LOW, "with": LOW}, f"group: {LOW} cannot be its own neighbour: nothing was moved"),
    ("group", {"session": "0000000f"}, "no single session is named '0000000f'"),
    ("ungroup", {}, "ungroup: name a session, or a group, not both: nothing was done"),
    ("ungroup", {"session": LOW, "group": G}, "ungroup: name a session, or a group, not both: nothing was done"),
    ("ungroup", {"session": LOW}, f"ungroup: {LOW} is in no group: nothing was done"),
    ("ungroup", {"group": "x"}, "no group is named 'x'"),
    ("group-set", {"group": G}, "group-set: name a new name, `folded` or `pinned`: nothing was done"),
    ("group-move", {"group": G}, "group-move: name the group and one neighbour (`before` or `after`): nothing was moved"),
    ("group-move", {"group": G, "before": MID},
     "group-move: a session of the group cannot be its neighbour: nothing was moved"),
    ("move", {"session": LOW, "into": "none"},
     "move: name the session and one neighbour (`before` or `after`), or `newest` alone: nothing was moved"),
    ("move", {"session": LOW, "into": "group:9"}, "no group is named 'group:9'"),
    ("move", {"session": LOW, "into": G, "pinned": True},
     "move: a session in a group is not pinned; pin the group: nothing was moved")])
def test_refused_in_words_and_nothing_changes(tmp_path, command, args, words):
    # Catches: an act that guesses, or that leaves half of itself behind.
    async def body():
        rig = await three(tmp_path)
        await do(rig, "group", session=MID)
        was = (drawn(rig), groups(rig), len(rig.adapters.groups.writes))
        said = await do(rig, command, **args)
        return said, was == (drawn(rig), groups(rig), len(rig.adapters.groups.writes))
    said, same = asyncio.run(body())
    assert words in str(said) and same


def test_a_process_row_and_a_session_with_no_entry_yet_are_refused(tmp_path):
    # Catches: a row that names no conversation in a group, or a member no record knows.
    async def body():
        rig = Rig(tmp_path, [entry(TOP), interactive(sessionId=None)])
        await rig.sessions.load_record(); await rig.sessions.poll_once()
        said = [await do(rig, "group", session="pid:5151"), await do(rig, "group", session=TOP, **{"with": "pid:5151"})]
        await rig.sessions.record.forget(sid(TOP))                           # as before its first merge
        rig.sessions.record._record = rig.sessions.record._record.__class__(None, {}, frozenset({TOP}))
        return said + [await do(rig, "group", session=TOP), groups(rig)]
    first, second, third, there = asyncio.run(body())
    assert first == second == "group: pid:5151 names no conversation (a row known by its process only): nothing was moved"
    assert third.startswith(f"group: {TOP} has no entry in the app's record yet") and there == []


@pytest.mark.parametrize("command, args", [
    ("group", {"session": LOW, "with": TOP}), ("ungroup", {"session": MID}), ("group-set", {"group": G, "folded": True}),
    ("group-move", {"group": G, "before": TOP}), ("move", {"session": LOW, "into": G})])
def test_an_outside_caller_may_and_is_held_by_the_quiet_period(tmp_path, command, args):
    # Catches: a command closed to callers, or one that moves the list under the person's keys.
    async def body():
        rig = await three(tmp_path)
        await do(rig, "group", session=MID)
        free = await do(rig, command, OUTSIDE, **args)                       # no key pressed yet
        page = rig.terminal.join(Sink())                                     # one page
        rig.terminal.report(page, "input", False)                            # the person pressed a key
        return free, await do(rig, command, OUTSIDE, **args)
    free, held = asyncio.run(body())
    assert isinstance(free, dict) and held == "the person is at the keys of HAIDES now: try again in a few seconds"
