"""What stands in a session is shown to a session of the same account alone, and who calls: over a whole app with two
accounts of the made-up `claude`."""
import asyncio                                                               # every call is awaited
from types import SimpleNamespace                                            # the rows, and nothing else

import pytest                                                                # each command

from ade.model.may import CONTENT, IN_FRONT
from ade.model.source import full_key
from ade.usecases.commands.table import Caller, Via
from ade.usecases.who_calls import WhoCalls
from tests.api.test_both_ways import ARGS                                    # valid arguments for each command
from tests.usecases.lead_rig import row                                      # a session
from tests.contract.test_two_accounts import A, HOME, TALK, WORK, Both

OF_WORK, OF_HOME = full_key(WORK, A), full_key(HOME, A)
SHOWS = ["artifacts", "diff", "file", "file-diff", "file-formatted", "file-picture", "folded-file", "link", "logs", "ls",
         "subagent-items", "subagents", "worktrees"]                         # written out: one taken off the rule's list fails


def test_the_rule_names_every_command_that_shows_what_stands_in_a_session():
    # Catches: a new command of that kind that nobody tries here.
    assert sorted((CONTENT | IN_FRONT) - {"read"}) == SHOWS                  # `read` is the lead's alone


def at_home(app):
    """An ordinary session of the default account: one conversation stands in both, so its row says which."""
    return Caller(Via.CONTROL, TALK, "at home", {"CLAUDE_CODE_SESSION_ID": TALK}, key=OF_HOME)


def args_of(name, key):
    return {**{one: value for one, value in ARGS.get(name, {}).items() if one != "session"},
            **({} if name == "folded-file" else {"text": "work.txt"} if name == "link" else {"session": key})}


def test_an_ordinary_session_reads_its_own_account_alone(tmp_path):
    # Catches: one more command that prints what stands in a session, of an account that is not the caller's.
    async def body():
        async with Both(tmp_path) as app:
            out = {}
            for name in SHOWS:
                for key in (OF_WORK, OF_HOME):
                    await app.does("select", session=key)                    # for those that show what is in front
                    said = await app.backend.table.call(name, args_of(name, key), at_home(app))
                    out[name, key] = str(said.get("error"))
            await app.does("select", session=OF_WORK)
            await app.until(lambda: app.backend.hub.state()["panels"]["artifacts"], "the page of the session in front")
            state = [(await app.backend.table.call("state", {}, who))["result"]["panels"]["artifacts"]
                     for who in (at_home(app), Caller(Via.CONTROL, None, "a script"))]
            stranger = Caller(Via.CONTROL, None, "a session", {"AI_AGENT": "x"})
            unknown = (await app.backend.table.call("logs", {"session": OF_HOME}, stranger))["error"]
            return out, state, unknown
    out, state, unknown = asyncio.run(body())
    assert all(("that session is on another account" in said) is (key == OF_WORK) for (_name, key), said in out.items()), out
    assert state[0] == [] and state[1]                                       # the person's own terminal has it all
    assert "does not know yet on which account" in unknown


@pytest.mark.parametrize("ids, pid, session, label", [
    ({"AI_AGENT": "x"}, 5, True, "a session"), ({}, 5, True, "at work"), ({}, 6, False, "a script"), ({}, None, False, "a script"),
    ({}, 7, True, "a session")])
def test_who_calls(ids, pid, session, label):
    # Catches: a session of a CLI that sets no variable, or one whose process nobody can read, taken for the person.
    class Lines:
        async def of(self, pid):
            return {5: (8, 42), 6: (8,), 7: None}[pid]
    rows = [row("0000000a", pid=42, name="at work")]
    who = asyncio.run(WhoCalls(SimpleNamespace(rows=lambda: rows, shown_rows=lambda: rows), Lines()).caller(ids, pid))
    assert (who.is_session, who.label) == (session, label)
