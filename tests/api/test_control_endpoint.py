"""The control endpoint's own work: a request is `{command, args, caller}` as JSON, the caller is named by its
row when it passed a listed session's id, else «a script», and the answer is the table's, unchanged. The id it passed
says that a session calls: it may look and show.
"""
import asyncio                                                               # the in-process server

import pytest                                                                # a table of callers

from ade.api.control import ROUTE                                            # `/control`
from ade.usecases.who_calls import SCRIPT, SESSION                           # a caller with no session; one unknown
from ade.usecases.commands.table import Caller, Via                          # the record the table gets
from tests.api.control_served import served_with_control                     # the page and the endpoint, one port
from tests.fakes.app import fake_adapters                                    # the fakes, to list an unnamed row
from tests.usecases.two_rig import B, HERE, there                            # a session of its own; a folder

MALFORMED = "a command is {command, args, caller} as JSON"                   # what a malformed request is told


def test_a_malformed_request_is_refused_before_the_table(tmp_path):
    # Catches: a body that is not JSON, or of another shape, reaching the table (or crashing the endpoint), and a
    # caller that is not a session id taken as one.
    async def body():
        async with served_with_control(tmp_path) as (backend, client):
            bearer = {"Authorization": f"Bearer {backend.access.token}"}     # the right token
            bodies = [{"data": "command=state"}, {"json": ["state"]}, {"json": {"args": {}}},
                      {"json": {"command": 7}}, {"json": {"command": "state", "args": ["x"]}},
                      {"json": {"command": "state", "caller": 12}}]          # a form, a list, no name, …
            for sent in bodies:                                              # each one
                response = await client.post(ROUTE, headers=bearer, **sent)  # posted with the token
                assert response.status == 400, sent                         # refused as malformed
                assert await response.json() == {"ok": False, "error": MALFORMED}, sent
            assert backend.hub.state()["driving"]["outside"] is None         # nothing reached the table
            assert [e for e in backend.adapters.log.events if e[0] == "command"] == []  # nor its log line
            plain = await client.post(ROUTE, headers=bearer, json={"command": "state"})  # args and caller left out
            assert plain.status == 200 and (await plain.json())["ok"] is True  # both are optional
    asyncio.run(body())


def test_the_caller_is_named_by_its_row(tmp_path):
    # Catches: a notice that names the wrong caller (the person cannot tell who moved the view), a caller's id
    # shown raw instead of its row, or an unknown id shown as if it were a session.
    async def body():
        adapters = fake_adapters(tmp_path)                                   # the fixture's three sessions …
        adapters.cli.entries = adapters.cli.entries + [{"pid": 5151, "cwd": "/home/user/project-2",
                                                        "kind": "interactive", "startedAt": 1794508100000,
                                                        "sessionId": "00000000-0000-4000-8000-0000000000b1"}]
        async with served_with_control(tmp_path, adapters) as (backend, client):  # … and an unnamed interactive one
            await backend.sessions.poll_once()                               # listed
            bearer = {"Authorization": f"Bearer {backend.access.token}"}     # the right token
            cases = [("00000000-0000-4000-8000-000000000002", "made-up text 2"),  # a named row: its name
                     ("00000000-0000-4000-8000-0000000000b1", "00000000"),   # none: as the list calls it, by its id
                     ("00000000-0000-4000-8000-00000000ffff", SESSION), ({"CODEX_SESSION_ID": "x"}, SESSION),
                     (None, SCRIPT), ({}, SCRIPT)]                           # in no list; of another CLI; none passed
            for caller, label in cases:                                      # each caller in turn
                await client.post(ROUTE, headers=bearer, json={"command": "state", "args": {}, "caller": caller})
                assert backend.hub.state()["driving"]["outside"]["caller"] == label, caller  # the notice's caller
            assert [e[1]["caller"] for e in backend.adapters.log.events if e[0] == "command"] == [
                "made-up text 2", "00000000", SESSION, SESSION, SCRIPT, SCRIPT]                # one line each
    asyncio.run(body())


@pytest.mark.parametrize("caller", [there(B).session_id, {"CODEX_SESSION_ID": "x"}, {"AI_AGENT": "made-up"}])
def test_a_session_of_any_cli_looks_and_shows_and_does_nothing_else(tmp_path, caller):
    # Catches: a session that starts, stops, hides or deletes another, or renames one, through the real route; and one
    # of a CLI that HAIDES does not know, taken for the person's own hand.
    async def body():
        async with served_with_control(tmp_path, fake_adapters(tmp_path)) as (backend, client):
            await backend.sessions.poll_once()                               # three sessions listed
            bearer = {"Authorization": f"Bearer {backend.access.token}"}     # the right token

            async def asked(command, **args):
                """Whether it was let through."""
                sent = {"command": command, "args": args, "caller": caller}
                return (await (await client.post(ROUTE, headers=bearer, json=sent)).json())
            looks = [(await asked(one))["ok"] for one in ("state", "commands", "history")]
            one = {"session": "00000001"}
            acts = [await asked("start", folder=HERE), await asked("rename", **one, label="x"),
                    *[await asked(verb, **one) for verb in ("stop", "restart", "hide", "delete", "adopt")],
                    await asked("palette", name="dark"), await asked("setting", name="cap", value="1")]
            return looks, acts, [name for name, _where in backend.adapters.cli.calls if name != "list"]
    looks, acts, ran = asyncio.run(body())
    assert looks == [True] * 3 and [one["ok"] for one in acts] == [False] * len(acts)
    assert all("a session may look and show" in one["error"] or "only the person does this" in one["error"] for one in acts)
    assert not {"run_launch", "stop", "respawn", "rm"} & set(ran)            # nothing was run


def test_the_answer_is_the_tables_unchanged(tmp_path):
    # Catches: an endpoint that rewrites, wraps or drops part of the table's answer, or calls it as the page.
    async def body():
        async with served_with_control(tmp_path) as (backend, client):
            await backend.sessions.poll_once()                               # three sessions listed
            bearer = {"Authorization": f"Bearer {backend.access.token}"}     # the right token
            sent = {"command": "subagents", "args": {"session": "made-up"}, "caller": None}  # a refused read
            answer = await (await client.post(ROUTE, headers=bearer, json=sent)).json()  # through the endpoint
            direct = await backend.table.call("subagents", {"session": "made-up"}, Caller(Via.CONTROL, None, SCRIPT))
            assert answer == direct and answer["ok"] is False                # the same words
            listing = await (await client.post(ROUTE, headers=bearer, json={"command": "commands"})).json()
            assert listing == {"ok": True, "result": backend.table.listing()}  # the table as the table lists it
            unknown = await (await client.post(ROUTE, headers=bearer, json={"command": "no-such"})).json()
            assert unknown == {"ok": False, "error": "unknown command: no-such"}  # the table's own refusal
    asyncio.run(body())
