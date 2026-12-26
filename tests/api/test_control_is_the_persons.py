"""The control of the other sessions is the person's to give, in the main window alone: every command of the table, called
over the real server by every kind of caller, before a session has it and while one has it. None changes the setting,
gives it to a session or hands it on, and the press that gives it types nothing. The one that has it can give it back,
for itself alone. Where any session may take it: `tests/usecases/test_lead_takes.py`."""
import asyncio                                                               # the in-process server
import json                                                                  # arguments, with other sessions in them

import pytest                                                                # each kind of caller

from ade.adapters.env import CALLER_VARIABLE                                 # Claude Code's own name
from ade.usecases.commands.lead import READ_HELP                             # an error, as it should be
from tests.api.control_served import served_with_control                     # the page and the endpoint, one port
from tests.api.test_apart_pages import asked                                 # a command of a page
from tests.api.test_both_ways import ARGS                                    # valid arguments for each command
from tests.api.test_shell_socket import recording                            # the fakes, every pty kept
from tests.fakes.parent_link import FakeParentLink                           # who makes a session's own window

HAS, OTHER = "00000001", "00000002"                                          # the one in control; the one next to it
ID = {key: f"00000000-0000-4000-8000-0000{key}" for key in (HAS, OTHER)}     # their conversations
CODEX, PI = "CODEX_SESSION_ID", "PI_SESSION_ID"                              # what other CLIs call theirs
CALLERS = {
    "another session": {CALLER_VARIABLE: ID[OTHER]}, "one that no list has": {CALLER_VARIABLE: "made-up"},
    "another CLI's": {CODEX: "made-up"}, "its id under another CLI's name": {CODEX: ID[HAS]},
    "a CLI inside it": {CALLER_VARIABLE: ID[HAS], CODEX: "made-up"},
    "its id twice": {CALLER_VARIABLE: ID[HAS], CODEX: ID[HAS]}, "its id between two": {CALLER_VARIABLE: ID[HAS], PI: "x", CODEX: "y"},
    "its id under a shared name": {"AI_AGENT": ID[HAS]}, "its key for its id": {CALLER_VARIABLE: HAS},
    "its id and more": {CALLER_VARIABLE: f"{ID[HAS]} "}, "an older client": ID[OTHER], "a terminal": None,
    "itself": {CALLER_VARIABLE: ID[HAS]},                                    # the session that has it, or one that lies
}
WINDOWS = {"its own window": HAS, "another's own window": OTHER}             # pages of sessions' own windows
TRIES = [("setting", {"name": "control", "value": value}) for value in ("on", "off", "any")] + \
    [("lead-on", {"session": key}) for key in (OTHER, HAS)] + \
    [("lead", {}), ("lead", {"word": "aaaaa"}), ("tell", {"session": OTHER, "text": "x"}), ("read", {"what": OTHER}),
     ("lead-yes", {"session": OTHER, "kind": "account"}), ("lead-no", {"session": OTHER, "kind": "account"}), ("lead-words", {"session": OTHER}), ("lead-off", {})]                                    # beside each command once


def every_call(table) -> list:
    """Each command with valid arguments, on the other session where it names one, and `TRIES` before and after."""
    there = json.loads(json.dumps(ARGS).replace(HAS, OTHER))                 # what may be stopped or hidden is not it
    return [*TRIES, *((spec["name"], there.get(spec["name"], {})) for spec in table.listing()), *TRIES]


@pytest.mark.parametrize("given", [False, True])
@pytest.mark.parametrize("who", [*CALLERS, *WINDOWS])
def test_no_call_but_the_main_windows_changes_who_has_it(tmp_path, who, given):
    # Catches: a command, now or in a later build, by which a session switches the setting, takes the control, gives it
    # on or ends it; a forged or doubled id that passes; a session's own window that is as good as the main one.
    async def body():
        adapters, ptys = recording(tmp_path)
        adapters.parent = FakeParentLink()
        async with served_with_control(tmp_path, adapters) as (backend, client):
            base, bearer = f"/{backend.access.secret}", {"Authorization": f"Bearer {backend.access.token}"}
            await backend.sessions.poll_once()
            if who in WINDOWS:
                assert (await asked(client, base, "out", session=WINDOWS[who]))["ok"]
            if given:
                assert (await asked(client, base, "setting", name="control", value="on"))["ok"]
                assert (await asked(client, base, "lead-on", session=HAS))["ok"]
                assert all(pty.fed == [] for pty in ptys)                    # the press types nothing
            calls = every_call(backend.table)
            assert len(calls) > 110
            for name, args in calls:
                if (who, given, name) == ("itself", True, "lead-off"):       # its own to give back: the test below
                    continue
                if who in WINDOWS:
                    said = await asked(client, base, name, of=WINDOWS[who], **args)
                else:
                    said = await (await client.post("/control", headers=bearer, json={
                        "command": name, "args": args, "caller": CALLERS[who]})).json()
                lead = backend.hub.state().get("lead")
                now = (backend.settings.get().control, lead and lead["session"])
                assert now == (("on", HAS) if given else ("off", None)), (name, args, said)
                if name in ("lead", "tell", "read", "lead-on", "lead-off", "lead-yes", "lead-no", "lead-words", "setting"):
                    works = given and who == "itself" and name in ("lead", "tell", "read") and "word" not in args
                    assert said["ok"] or not works or any(why in said["error"] for why in ("record cannot be read", READ_HELP)), (name, args, said)
                    assert works or not said["ok"], (name, args, said)       # a session that lies about its id is itself
                assert ("before" in said) is False or who == "itself" and given, (name, said)
            if who != "itself":
                assert not [pty for pty in ptys if any(b"HAIDES:" in data for data in pty.fed)]
    asyncio.run(body())


@pytest.mark.parametrize("who", list(CALLERS))
def test_the_one_that_has_it_gives_it_back_and_nobody_else_does(tmp_path, who):
    # Catches: a leading that another session, or a program in a terminal, can end.
    async def body():
        async with served_with_control(tmp_path, recording(tmp_path)[0]) as (backend, client):
            base, bearer = f"/{backend.access.secret}", {"Authorization": f"Bearer {backend.access.token}"}
            await backend.sessions.poll_once()
            assert (await asked(client, base, "setting", name="control", value="on"))["ok"]
            assert (await asked(client, base, "lead-on", session=HAS))["ok"]
            said = await (await client.post("/control", headers=bearer, json={
                "command": "lead-off", "args": {}, "caller": CALLERS[who]})).json()
            assert said["ok"] == (who == "itself") == (backend.hub.state()["lead"] is None), said
            assert backend.settings.get().control == "on"
    asyncio.run(body())


def test_the_main_window_gives_it_only_while_the_setting_is_on(tmp_path):
    # Catches: a press that works without the setting; a setting that goes off and leaves somebody in control.
    async def body():
        async with served_with_control(tmp_path, recording(tmp_path)[0]) as (backend, client):
            base = f"/{backend.access.secret}"
            await backend.sessions.poll_once()
            assert "Settings" in (await asked(client, base, "lead-on", session=HAS))["error"]
            assert (await asked(client, base, "setting", name="control", value="on"))["ok"]
            assert (await asked(client, base, "lead-on", session=HAS))["ok"]
            assert (await asked(client, base, "lead-on", session=OTHER))["ok"]
            assert backend.hub.state()["lead"]["session"] == OTHER           # one at a time
            assert (await asked(client, base, "setting", name="control", value="any"))["ok"]
            assert backend.adapters.lead.pressed() and backend.hub.state()["lead"]["session"] == OTHER  # kept; goes on
            backend.adapters.store.save_settings = refuses                # a disk that is full
            assert not (await asked(client, base, "setting", name="control", value="off"))["ok"]
            assert backend.hub.state()["lead"] is None                       # it ends all the same
    asyncio.run(body())


def refuses(_settings) -> None:
    """Nothing is saved."""
    raise OSError("no space left")
