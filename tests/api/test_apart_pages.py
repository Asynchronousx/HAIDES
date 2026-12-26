"""The page of a session's own window over the real server: its terminal socket, its few commands, and everything else
refused; the fakes behind it."""
import asyncio                                                               # the in-process server
import json                                                                  # text frames

from aiohttp import WSServerHandshakeError                                   # a refused handshake

from ade.model.view import select                                            # the selection
from tests.api.served import served                                          # the served backend
from tests.api.test_shell_socket import recording, until                     # the fakes, every pty kept
from tests.fakes.parent_link import FakeParentLink                           # who makes the windows



async def say(ws, **frame) -> None:
    """One text frame of a page."""
    await ws.send_str(json.dumps(frame))


async def asked(client, base: str, command: str, of: "str | None" = None, **args) -> dict:
    """A command's answer; `of`: from that window's page."""
    said = await client.post(f"{base}/command" + (f"?of={of}" if of else ""), json={"name": command, "args": args})
    return await said.json()


async def status_of(client, address: str) -> int:
    """What a socket that must not open is refused with."""
    try:
        await client.ws_connect(address)
    except WSServerHandshakeError as error:
        return error.status
    raise AssertionError(f"{address} opened")


def test_its_page_has_its_own_terminal_and_the_few_commands_of_its_session(tmp_path):
    # Catches: a page that types into the main pane when its session is not out; a command on another session, or one of
    # the main window's, sent from a session's own window.
    async def body():
        adapters, ptys = recording(tmp_path)
        adapters.parent = FakeParentLink()
        async with served(tmp_path, adapters) as (backend, client):
            base = f"/{backend.access.secret}"
            await backend.sessions.poll_once()
            rows = [row.key for row in backend.sessions.rows() if row.kind == "background" and row.pid]
            here, other = rows[0], rows[1]
            backend.hub.apply(lambda view: select(view, other))
            assert await status_of(client, f"{base}/term?of={here}") == 404  # not out yet: never the main pane
            assert "not in a window" in (await asked(client, base, "redraw", of=here, session=here))["error"]
            assert (await asked(client, base, "out", session=here))["ok"]
            ws = await client.ws_connect(f"{base}/term?of={here}")
            await say(ws, type="resize", cols=91, rows=31)
            for report in ("visible", "on_screen", "front", "input"):
                await say(ws, type=report, value=True)
            await until(lambda: backend.hub.state()["apart"][0]["front"])
            await adapters.clock.advance(1)
            await until(lambda: ptys and ptys[-1].opened)
            assert ptys[-1].opened.argv[-1] == here and (ptys[-1].opened.cols, ptys[-1].opened.rows) == (91, 31)
            number = backend.apart._out[here].pane._run.gen                  # the reset it has to answer
            await say(ws, type="ack", n=number)
            await ws.send_bytes(b"made-up")
            await until(lambda: ptys[-1].fed == [b"made-up"])
            for name, args in (("select", {"session": other}), ("stop", {"session": here}), ("out", {"session": other}),
                               ("dropped", {"paths": ["/tmp/x"]}), ("dropped", {"paths": ["/tmp/x"], "session": other}),
                               ("setting", {"name": "cap", "value": "1"})):
                answer = await asked(client, base, name, of=here, **args)
                assert answer["ok"] is False and "own window" in answer["error"], (name, args, answer)
            assert backend.hub.view.selected == other and ptys[-1].fed == [b"made-up"]
            assert (await asked(client, base, "redraw", of=here, session=here))["ok"]
            assert (await asked(client, base, "back", of=here, session=here))["ok"]  # as its «back» sends it
            assert await status_of(client, f"{base}/term?of={here}") == 404
            await ws.send_bytes(b"late")                                     # that old socket is over nothing
            await ws.close()
            assert all(pty.fed in ([], [b"made-up"]) for pty in ptys)
    asyncio.run(body())
