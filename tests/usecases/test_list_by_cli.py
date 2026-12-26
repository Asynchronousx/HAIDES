"""The setting `by_cli` through the table over the fakes: off until a person asks; the pushed rows under one heading for
each CLI, a heading folded, moved and kept with the view; the one order and its groups under them, moved as in one's own
order, a group of two CLIs under both; a look that changes nothing; the row of signs that leaves one CLI, under its heading still.
Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async
from copy import deepcopy                                                    # what the files held

from ade.model.settings import BY_CLI, DEFAULTS, PERSON_ONLY                 # the setting
from ade.model.view import from_layout, to_layout                            # what a restart reads
from tests.usecases.test_groups import do, drawn, groups                     # one command; the rows and groups as pushed
from tests.usecases.test_move_two_sources import A, B, C, D, NATURAL, files, its, started, two  # two accounts' lists
from tests.usecases.two_rig import OTHER, read                               # the other account; each list read again

HERE, THERE = "group:1@cli:", f"group:1@cli:{OTHER}"                         # the parts of the first group
HEADS = [("cli:", False), (f"cli:{OTHER}", False)]                           # both open


async def by_cli(rig, value: str = "on"):
    """The setting changed, as the page does."""
    return await do(rig, "setting", name="by_cli", value=value)


def rows(rig) -> list:
    """The pushed rows: the heading, or the group, each stands under, and its key."""
    return [(row.get("in_group"), row["key"]) for row in rig.hub.state()["rows"]]


def heads(rig) -> list:
    """The pushed groups: id, folded."""
    return [(one["id"], one["folded"]) for one in rig.hub.state().get("groups", [])]


def kept(rig, *records) -> tuple:
    """Every file that holds something of the person's order, as written."""
    return deepcopy((rig.adapters.groups.groups, [record.record.entries for record in records]))


def test_it_is_off_until_asked_for_and_then_each_cli_has_its_heading(tmp_path):
    # Catches: headings nobody asked for; a list asked for again; numbers that are not the drawn ones.
    async def body():
        rig = await started(two(tmp_path))
        before, reads = (rows(rig), "groups" in rig.hub.state()), len(rig.cli.lines)
        said = await by_cli(rig)
        return before, said, rows(rig), heads(rig), [r["number"] for r in rig.hub.state()["rows"]], len(rig.cli.lines) - reads
    before, said, after, there, numbers, read_again = asyncio.run(body())
    assert before == ([(None, key) for key in NATURAL], False) and said == {"name": "by_cli", "value": "on"}
    assert after == [("cli:", C), ("cli:", A), (f"cli:{OTHER}", its(D)), (f"cli:{OTHER}", its(B))]
    assert there == HEADS and numbers == [1, 2, 3, 4] and read_again == 0


def test_a_look_by_cli_changes_nothing_and_its_folds_are_its_own(tmp_path):
    # Catches: a group folded, emptied or lost, a number or a pin changed, by a list that was only looked at another way.
    async def body():
        first, second = files()
        rig = await started(two(tmp_path, kept=first))
        await do(rig, "group", session=A, name="Shop", **{"with": its(B)})
        await do(rig, "group-set", group="Shop", folded=True)
        await do(rig, "move", session=C, before=its(D))
        was, disk, writes = (drawn(rig), groups(rig)), kept(rig, first, second), len(rig.adapters.groups.writes)
        await by_cli(rig)
        folded = await do(rig, "group-set", group="cli:", folded=True)
        await read(rig)                                                      # and polls meanwhile
        inside = (rows(rig), heads(rig), rig.hub.view.folded_clis)
        await by_cli(rig, "off")
        back = (drawn(rig), groups(rig)), kept(rig, first, second), len(rig.adapters.groups.writes)
        await by_cli(rig)
        return (was, disk, writes), folded, inside, back, heads(rig)
    before, folded, inside, back, again = asyncio.run(body())
    assert back == before and before[0][1] == ["1 Shop-"]                    # file by file, as it was
    assert folded == {"group": "cli:", "name": "Claude Code", "folded": True, "pinned": False}
    assert inside == ([("cli:", C), (HERE, A), (f"cli:{OTHER}", its(D)), (THERE, its(B))],
                      [("cli:", True), (HERE, True), (f"cli:{OTHER}", False), (THERE, True)], ("cli:",))
    assert again == [("cli:", True), (HERE, True), (f"cli:{OTHER}", False), (THERE, True)]  # its folds are its own


def test_a_group_of_two_clis_is_one_group_under_both(tmp_path):
    # Catches: a part that is renamed, pinned or folded alone, an id drawn twice, an end that leaves half of it, a part
    # carried without the rest, a place told of the other part.
    async def body():
        rig = await started(two(tmp_path))
        made = await do(rig, "group", session=A, name="Shop", **{"with": its(B)})
        await by_cli(rig)
        seen = [[(one["id"], one.get("under"), one["name"], one["pinned"]) for one in rig.hub.state()["groups"]]]
        named = await do(rig, "group-set", group=THERE, name="Store", folded=True, pinned=True)
        seen.append([(one["name"], one["folded"], one["pinned"]) for one in rig.hub.state()["groups"] if "under" in one])
        await do(rig, "group-set", group=HERE, pinned=False, folded=False)
        up = await do(rig, "group-move", group=THERE, before=its(D)); seen.append(rows(rig))
        await by_cli(rig, "off"); seen.append(rows(rig))
        await by_cli(rig)
        ended = await do(rig, "ungroup", group=HERE)
        return made, seen, named, up, ended, rows(rig), rig.adapters.groups.groups
    made, seen, named, up, ended, after, left = asyncio.run(body())
    assert made["group"] == "group:1" and named["group"] == "group:1" and ended == {"group": "group:1", "sessions": 2}
    assert seen[0] == [("cli:", None, "Claude Code", False), (HERE, "cli:", "Shop", False),
                       (f"cli:{OTHER}", None, "Made-up CLI", False), (THERE, f"cli:{OTHER}", "Shop", False)]
    assert seen[1] == [("Store", True, True)] * 2
    assert up == {"group": THERE, "place": 3, "of": 4, "pinned": False}      # where that part begins
    assert seen[2] == [(HERE, A), ("cli:", C), (THERE, its(B)), (f"cli:{OTHER}", its(D))]
    assert seen[3] == [("group:1", its(B)), ("group:1", A), (None, its(D)), (None, C)]  # the whole of it moved
    assert after == [("cli:", A), ("cli:", C), (f"cli:{OTHER}", its(B)), (f"cli:{OTHER}", its(D))] and left == ()


def test_a_move_by_cli_is_the_same_move_of_the_one_order(tmp_path):
    # Catches: a refusal left over; a place under a heading that the own order does not have; a session doubled or lost.
    async def body():
        rig = await started(two(tmp_path))
        await by_cli(rig)
        moved = await do(rig, "move", session=C, after=A); seen = [rows(rig)]
        await by_cli(rig, "off"); seen.append(rows(rig)); await by_cli(rig)
        joined = await do(rig, "group", session=C, name="Shop", **{"with": A}); seen.append(rows(rig))
        out = await do(rig, "ungroup", session=A); seen.append(rows(rig))
        pinned = await do(rig, "pin", session=C); seen.append(rows(rig))
        back = await do(rig, "move", newest=True); await do(rig, "pin", session=C, pinned=False); seen.append(rows(rig))
        return moved, joined, out, pinned, back, seen
    moved, joined, out, pinned, back, seen = asyncio.run(body())
    theirs = [(f"cli:{OTHER}", its(D)), (f"cli:{OTHER}", its(B))]
    assert moved == {"key": C, "place": 2, "of": 4, "pinned": False}         # loose: a heading is no group of its own
    assert seen[0] == [("cli:", A), ("cli:", C), *theirs]
    assert seen[1] == [(None, its(D)), (None, its(B)), (None, A), (None, C)]  # beside the one it was put beside
    assert (joined["group"], joined["made"]) == (HERE, True) and seen[2] == [(HERE, A), (HERE, C), *theirs]
    assert "group" not in out and seen[3] == [(HERE, C), ("cli:", A), *theirs]
    assert pinned["pinned"] and seen[4] == [("cli:", C), ("cli:", A), *theirs]  # out of the group, as in one's own order
    assert "moved" in back and seen[5] == [("cli:", C), ("cli:", A), *theirs]


def test_a_heading_is_moved_and_stands_there_after_a_restart(tmp_path):
    # Catches: an order of headings that a restart forgets, a session's number changed by it, a heading with a pin or a name.
    async def body():
        first, second = files()
        rig = await started(two(tmp_path, kept=first))
        await by_cli(rig); was = kept(rig, first, second)
        moved = await do(rig, "group-move", group=f"cli:{OTHER}", before=C)
        there, same = (rows(rig), heads(rig), rig.hub.state()["view"]["cli_order"]), kept(rig, first, second) == was
        said = [await do(rig, *command, **args) for command, args in (
            (("group-set",), {"group": "cli:", "name": "Mine"}), (("group-set",), {"group": "cli:x", "folded": True}),
            (("group-move",), {"group": "cli:", "after": A}), (("group-move",), {"group": "cli:x", "after": A}),
            (("group-move",), {"group": "cli:", "after": its(B), "pinned": True}))]
        layout = to_layout(rig.hub.view)
        await do(rig, "group-move", group="cli:", before=its(D))
        return moved, there, same, said, from_layout(layout).cli_order, heads(rig)
    moved, there, same, said, kept_order, back = asyncio.run(body())
    assert moved == {"group": f"cli:{OTHER}", "place": 1, "of": 4, "pinned": False} and same
    assert there == ([(f"cli:{OTHER}", its(D)), (f"cli:{OTHER}", its(B)), ("cli:", C), ("cli:", A)], HEADS[::-1],
                     [f"cli:{OTHER}", "cli:"])
    assert kept_order == (f"cli:{OTHER}", "cli:") and back == HEADS
    for words, part in zip(said, ("nothing else", "no group is named", "its own neighbour", "no group is named", "no pin")):
        assert part in words, (part, words)


def test_one_sign_left_in_the_list_keeps_its_heading(tmp_path):
    # Catches: «by CLI» that draws one list once a CLI is left out; a session that cannot be moved there.
    async def body():
        rig = await started(two(tmp_path))
        await by_cli(rig); seen = [heads(rig)]
        await do(rig, "filter-source", source=OTHER, shown=False); seen.append(heads(rig))
        moved = await do(rig, "move", session=C, after=A)                    # under its heading
        await do(rig, "filter-source", source=OTHER, shown=True); seen.append(heads(rig))
        await do(rig, "filter-source", source=OTHER); seen.append(heads(rig))
        await do(rig, "filter-source"); seen.append(heads(rig))
        return seen, moved
    seen, moved = asyncio.run(body())
    assert seen == [HEADS] * 5 and "place" in moved


def test_only_a_person_turns_it_on():
    # Catches: a session, or a program outside, that changes how the person's list stands.
    assert "by_cli" in PERSON_ONLY and DEFAULTS.by_cli == "off" and BY_CLI == ("on", "off")
