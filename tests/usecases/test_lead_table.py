"""The table caller x command: every command of a whole app over fakes, called by a terminal, by a session that does not
lead and by the one that does, and what the lead's do on another account, to a renamed session and to a hidden one."""
import pytest                                                                # each caller

from ade.model.command import Kind
from ade.model.driving import touch                                          # a key of the person's
from ade.model.may import LISTS, LOOKS, TOUCHES, takes
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the person; a call from outside
from tests.usecases.test_lead_acts import A, B, L, play

TERMINAL = Caller(Via.CONTROL, None, "a script")


def valid(arg):
    """A value that the table takes for `arg`: nothing runs with it."""
    if arg.type == "session":
        return A
    return arg.choices[0] if arg.choices else {"int": 1, "bool": True, "names": ["x"]}.get(arg.type, "x")


NOT_THEIRS = ("only the person does this", "a session may look and show", "only the session that leads", "this is the person's")


@pytest.mark.parametrize("which", ["terminal", "session", "lead"])
def test_every_command_by_every_caller(tmp_path, which):
    # Catches: a command that the rule names and its handler does for somebody else, or does not do for the lead.
    async def scene(rig, who):
        caller = {"terminal": TERMINAL, "session": who[B], "lead": who[L]}[which]
        done = set()

        async def nothing(_args, _caller):
            return {}
        for name, (spec, _handler) in rig.table._entries.items():            # the rule alone: no handler runs
            rig.table._entries[name] = (spec, nothing)
            args = {arg.name: valid(arg) for arg in spec.args if arg.required}
            args.update({"source": "claude"} if name == "carry" else {})
            said = await rig.table.call(name, args, caller)
            if said["ok"]:
                done.add(name)
            else:
                assert any(words in said["error"] for words in NOT_THEIRS) or name == "carry", (name, said)
        return done, {spec.name: spec.kind for spec, _ in rig.table._entries.values()}
    done, kinds = play(tmp_path, scene)
    lead = {name for name, kind in kinds.items() if kind is Kind.LEAD}
    assert len(kinds) == 115 and done | {"carry"} == {
        "terminal": {name for name, kind in kinds.items() if kind is Kind.OPEN} | {"carry"}, "session": LOOKS | {"carry"},
        "lead": LOOKS | lead | {"lead-off"} | set(LISTS) | set(TOUCHES)}[which]
    assert "delete" not in done and "setting" not in done


def test_the_page_has_the_names_that_the_person_gave_and_no_hidden_session(tmp_path):
    # Catches: a page that calls a session by its old name, or tells of one that the person put away.
    async def scene(rig, who):
        assert (await rig.table.call("rename", {"session": A, "label": "the builder"}, PAGE_CALLER))["ok"]
        assert (await rig.table.call("hide", {"session": B}, PAGE_CALLER))["ok"]
        return (await rig.table.call("lead", {}, who[L]))["result"]["text"]
    page = play(tmp_path, scene)
    assert "«the builder»" in page and f"  {B}" not in page


def test_what_takes_the_session_in_front_away_waits_for_the_quiet_period(tmp_path):
    # Catches: one more command, by whomever from outside, that ends a session under the person's hands.
    async def scene(rig, who):
        out = {}
        assert (await rig.table.call("select", {"session": A}, PAGE_CALLER))["ok"]
        for name in rig.table.names():
            async def nothing(_args, _caller):
                return {}
            rig.table._entries[name] = (rig.table._entries[name][0], nothing)
        rig.backend.terminal._keyed(B, b"x")                                 # typed in B; A is in front of them
        rig.hub.drive(lambda now: touch(now, rig.clock.monotonic()))
        for name in rig.table.names():
            if takes(name):
                args = {"session": A, **({"source": "claude"} if name == "carry" else {})}
                out[name] = [(await rig.table.call(name, {**args, "session": key}, caller))["ok"]
                             for key in (A, B) for caller in (TERMINAL, who[L])]
                await rig.clock.advance(6)
                out[name].append((await rig.table.call(name, args, who[L]))["ok"])
                rig.backend.terminal._keyed(B, b"x")
                rig.hub.drive(lambda now: touch(now, rig.clock.monotonic()))
        return out
    out = play(tmp_path, scene)
    assert {"stop", "restart", "hide", "carry", "out", "back"} == set(out)
    assert all(said == [False, False, False, False, True] for said in out.values()), out
