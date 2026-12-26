"""What the page's own rules (`js/group_rows`, `js/row_places`) ask for every place of a drag and for every arrow, put to
the rules that keep the order (`model/groups`, `model/by_cli`), over random lists of three accounts with groups, folded
or not, a CLI left out or not, by CLI or not (fixed seeds): the list then stands exactly as it was shown.

The rules are asked in a real page, plain values in and out; the page's own list is not touched.
"""
import json                                                                  # the lists handed over, the answers

import pytest                                                                # the `browser` marker

from ade.model import groups as rules                                        # the rules that keep the order
from ade.model.by_cli import heads_state, moved, under, whole_id             # those of the headings
from ade.model.order import AFTER, BEFORE                                    # a neighbour's side
from ade.model.source import source_of                                       # a row's account
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome
from tests.unit.model.test_list_kept_whole import Hand                       # a random list, and what is done to it

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ASKS = """(async (lists) => {
  const { blocks, every, namesOf } = await import('./js/group_rows.js'), P = await import('./js/row_places.js');
  return lists.map((state) => {
    const all = blocks(state), names = all.flatMap(namesOf), out = [];
    const keys = [...every(all).filter((b) => b.group).map((b) => b.group.id), ...all.flatMap((b) => b.shown).map((r) => r.key)];
    for (const key of keys) {
      const kept = every(all).find((b) => b.group && b.group.id === key), held = kept ? namesOf(kept) : [key];
      const { list, home, from, whole } = P.pieces(all, key), places = P.places(list, whole), now = P.live(list, state, key);
      out.push({ key, home: places.some((p) => p.at === home), places: places.map((to) => ({ into: to.into, pinned: to.pinned,
        own: to.at === home, asked: P.asked(now, to, from),
        shown: [...list.slice(0, to.at).flatMap((p) => p.names), ...held, ...list.slice(to.at).flatMap((p) => p.names)] })),
        steps: [-1, 1].map((by) => P.oneStep(all, key, by)) });
    }
    return { names, out }; }); })(%s)"""


def pushed(hand: Hand, front: str) -> dict:
    """The list as the page receives it."""
    heads, rows = hand.heads(), hand.drawn()
    groups = heads_state(heads, (), rows, hand.groups) if heads else [rules.state_of(g, rows)
                                                                      for g in rules.drawn_groups(rows, hand.groups)]
    member = {name: g.id for g in hand.groups for name in g.members}
    inside = under(rows, heads, hand.groups) if heads else {
        row.key: member[rules.conversation_of(row)] for row in rows if rules.conversation_of(row) in member}
    return {"rows": [{"key": row.key, "session_id": row.session_id, "in_group": inside.get(row.key),
                      "pinned": rules.conversation_of(row) in hand.numbers.pins} for row in rows], "groups": groups,
            "view": {"selected": front, "filter": None, "only_folder": "", "only_working": False,
                     "hidden_sources": sorted(hand.out), "cli_row": bool(hand.out)},
            "search": {"keys": [row.key for row in hand.seen()]}, "settings": {"values": {"by_cli": "on" if hand.by else "off"}}}


def names(hand: Hand, front: str) -> list:
    """The list as drawn, by name: rows' keys, lines' ids, `<id>:end` after what a line holds."""
    state, out, open_ = pushed(hand, front), [], []                          # `open_`: the lines whose end is still to come
    groups, seen = {one["id"]: one for one in state["groups"]}, set(state["search"]["keys"])
    for row in (row for row in state["rows"] if row["key"] in seen):
        line = groups.get(row["in_group"])
        path = [] if line is None else [one for one in (line.get("under"), line["id"]) if one]  # from the outside in
        while open_ and open_ != path[:len(open_)]:                          # it is under another
            out.append(f"{open_.pop()}:end")
        for id in path[len(open_):]:                                         # the lines over it
            out.append(id); open_.append(id)
        if not (line and line["folded"]):                                    # a folded one draws none, the one in front too
            out.append(row["key"])
    out += [f"{id}:end" for id in reversed(open_)]
    return [name for at, name in enumerate(out) if not (name.startswith("group:") and name.endswith(":end")
                                                        and out[at - 1] == name[:-4])]  # nothing under its line: no end


def done(hand: Hand, key: str, asked: dict) -> None:
    """The command the page would send, done by the rules (`usecases/placing`, `usecases/grouping`)."""
    rows = {row.key: row for row in hand.rows}
    side = AFTER if "after" in asked else BEFORE
    beside = rows.get(asked.get(side))
    if key.startswith("cli:"):
        there = under([beside], hand.heads())[beside.key]
        hand.order = moved(hand.order, hand.heads(), hand.out, key, there, side)
    elif key.startswith("group:"):
        group = rules.find(hand.groups, whole_id(key))
        hand.keep(rules.carried(hand.now(), group, beside, side, asked.get("pinned"), 900.0))
    else:
        into = asked.get("into")
        hand.keep(rules.put(hand.now(), rows[key], beside, side, asked.get("pinned"), into and whole_id(into), 900.0))


def lists() -> list:
    """Random lists, each some steps on."""
    out = []
    for seed in range(120):
        hand = Hand(seed)
        for _ in range(8 + seed % 40):
            hand.step()
        out.append(hand)
    return out


def test_wherever_the_page_puts_one_the_list_stands_as_it_was_shown(tmp_path, request):
    # Catches: a place under another CLI's heading; a gap that is not the one asked for with a group in two parts, or with
    # a CLI left out; a heading that lands elsewhere; an arrow that skips one, or leads out of the heading.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        hands, seen, wrong = lists(), {"by": 0, "own": 0, "head": 0, "part": 0, "out": 0}, []
        fronts = [hand.dice.choice(hand.seen()).key for hand in hands]       # a session in front, hidden in a folded group too
        answers = await page.eval(ASKS % json.dumps([pushed(hand, front) for hand, front in zip(hands, fronts)]))
        for seed, (hand, front, answer) in enumerate(zip(hands, fronts, answers)):
            assert answer["names"] == names(hand, front), seed               # both draw the same list
            was = hand.groups, hand.numbers, hand.order
            for one in answer["out"]:
                assert one["home"], (seed, one["key"])                       # it stands in one of its own places
                own = next(at for at, place in enumerate(one["places"]) if place["own"])
                steps = [one["steps"][0] and own - 1, one["steps"][1] and own + 1]
                cases = [(place["asked"], place) for place in one["places"] if not place["own"]] + [
                    (asked, one["places"][at]) for asked, at in zip(one["steps"], steps) if asked]
                for asked, place in cases:
                    if asked is None:                                        # nobody to name: nothing is sent
                        continue
                    hand.groups, hand.numbers, hand.order = was
                    done(hand, one["key"], asked)
                    stands = names(hand, front)
                    shown = [name for name in place["shown"] if name in stands or not name.startswith("group:")]  # the
                                                                             # last one left a group: its line is gone
                    seen["by" if hand.heads() else "own"] += 1
                    seen["head"] += one["key"].startswith("cli:"); seen["out"] += bool(hand.out)
                    seen["part"] += one["key"].startswith("group:") and bool(hand.heads())
                    if one["key"].startswith("group:") and hand.heads():  # # its other part moves too, under its own heading:
                        head = one["key"].partition("@")[2]                  # what is shown is the one it is moved in
                        stands, shown = (run[run.index(head):run.index(f"{head}:end")] for run in (stands, shown))
                    if stands != shown:
                        wrong.append((seed, one["key"], asked, shown, stands))
                hand.groups, hand.numbers, hand.order = was
        print(json.dumps([seen, len(wrong), wrong[:3]]))
        assert not wrong and min(seen.values()) > 100, (seen, wrong[:2])
    run_pair(tmp_path, request, ("whole",), checks)
