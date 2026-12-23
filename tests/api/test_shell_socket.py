"""The shell socket (`api/shell_socket`): behind the same guard as the terminal's, a frame over the
bound closes it, the tail comes first and the page's bytes wait for its acknowledgement, and a page that falls behind
is resynced, never closed. The real server over the fakes; the fake pty records every byte.
"""
import asyncio                                                               # the in-process server
import json                                                                  # text frames

from aiohttp import ClientError, WSMsgType, WSServerHandshakeError          # frame kinds; a refused handshake; a reset

from ade.api.term_socket import MAX_MESSAGE, MAX_QUEUED                      # the bounds it shares
from ade.model.view import select                                            # the selection
from tests.api.served import served                                          # the served backend
from tests.fakes.app import fake_adapters                                    # the fakes
from tests.fakes.pty_bridge import FakePty                                   # records what it is fed

ROW = "00000001"                                                             # the fixture's first row


def recording(root):
    """The fakes, every pty kept, the fixture's folders on the fake disk."""
    adapters, ptys = fake_adapters(root), []                                 # one fake per adapter
    adapters.new_pty = lambda: ptys.append(FakePty()) or ptys[-1]            # kept as made
    for folder in ("/home/user/project-1", "/home/user/project-2", "/home/user/project-3"):  # the fixture's
        adapters.fs.add_dir(folder)                                          # there
    return adapters, ptys                                                    # for the test


async def joined(client, backend):
    """A page's shell socket and the frames it was sent first (owner, size, reset, then the tail's end)."""
    ws = await client.ws_connect(f"/{backend.access.secret}/shell")          # as `js/api.openShell` does
    first = [await asyncio.wait_for(ws.receive_json(), 5) for _ in range(4)]  # owner, size, reset, tail
    return ws, first                                                         # open


async def next_of(ws, kind: str) -> dict:
    """The next text frame of type `kind`, the frames before it passed over."""
    while True:                                                              # until it comes
        message = await asyncio.wait_for(ws.receive(), 5)                    # text or bytes
        if message.type == WSMsgType.TEXT and json.loads(message.data)["type"] == kind:  # the one
            return json.loads(message.data)                                  # its frame


async def show(backend) -> None:
    """The row selected, the drawer shown by the person, the pages shown it (the fake clock's turn)."""
    await backend.sessions.poll_once()                                       # listed
    backend.hub.apply(lambda view: select(view, ROW))                        # selected
    await backend.shells.show(True)                                          # the `shell` command
    await backend.adapters.clock.advance(0)                                  # the shells' turn


async def shown(backend, ws):
    """The row shown; the reset of its shell read, its tail acknowledged; the page owns it. The frames from the reset
    to the tail's end."""
    await show(backend)                                                      # a shell, shown
    frames = [await next_of(ws, "reset")]                                    # the shell shown
    while frames[-1] != {"type": "tail"}:                                    # up to the tail's end
        message = await asyncio.wait_for(ws.receive(), 5)                    # text or bytes
        frames.append(json.loads(message.data) if message.type == WSMsgType.TEXT else message.data)
    await ws.send_str(json.dumps({"type": "ack", "n": frames[0]["n"]}))      # the widget wrote the tail
    await ws.send_str(json.dumps({"type": "input", "value": True}))          # a key in the drawer: the owner
    await next_of(ws, "owner")                                               # told
    return frames                                                            # what came


async def until(predicate, timeout=5.0):
    """Wait until `predicate()` holds (the server handles a frame on its own task)."""
    end = asyncio.get_running_loop().time() + timeout                        # bounded
    while not predicate():                                                   # not yet
        assert asyncio.get_running_loop().time() < end, "timed out"          # a failure, not a hang
        await asyncio.sleep(0.01)                                            # a turn


def test_the_socket_is_refused_without_the_secret(tmp_path):
    # Catches: a shell socket served outside the secret's path, where another origin's page could reach a shell.
    async def body():
        adapters, _ = recording(tmp_path)                                    # the fakes
        async with served(tmp_path, adapters) as (backend, client):
            refused = []                                                     # each refusal's status
            for path in ("/shell", "/made-up-secret/shell"):                 # no secret, a wrong one
                try:
                    await client.ws_connect(path)                            # the handshake
                except WSServerHandshakeError as error:                      # refused before any frame
                    refused.append(error.status)                             # its status
            return refused
    assert asyncio.run(body()) == [404, 404]                                 # as the terminal's


def test_a_frame_over_the_bound_closes_the_socket(tmp_path):
    # Catches: a frame larger than `MAX_MESSAGE` taken whole (a paste must be split by the page, as the terminal's).
    async def body():
        adapters, ptys = recording(tmp_path)                                 # the fakes
        async with served(tmp_path, adapters) as (backend, client):
            ws, _ = await joined(client, backend)                            # a page
            await shown(backend, ws)                                         # a shell, owned, acknowledged
            try:
                await ws.send_bytes(b"x" * (MAX_MESSAGE + 1))                # one frame too large
            except (ConnectionError, ClientError):                           # the server shut the socket before the last
                pass                                                         # byte left: macOS resets what is still unread
            message = await asyncio.wait_for(ws.receive(), 5)                # the answer
            return message.type, [p.fed for p in ptys if p.opened.argv[1:] == ("-l",)]
    kind, fed = asyncio.run(body())                                          # one run
    assert kind in (WSMsgType.CLOSE, WSMsgType.CLOSED, WSMsgType.CLOSING) and fed == [[]]  # closed, nothing typed


def test_bytes_before_the_tail_is_acknowledged_are_dropped(tmp_path):
    # Catches: the widget's answers to the queries in the replayed tail reaching the live shell.
    async def body():
        adapters, ptys = recording(tmp_path)                                 # the fakes
        async with served(tmp_path, adapters) as (backend, client):
            ws, first = await joined(client, backend)                        # a page
            await backend.sessions.poll_once()                               # listed
            backend.hub.apply(lambda view: select(view, ROW))                # selected
            await backend.shells.show(True)                                  # started
            shell = [p for p in ptys if p.opened.argv[1:] == ("-l",)][0]     # its pty
            shell.emit(b"made-up prompt \x1b[6n")                            # a query in its output
            await backend.adapters.clock.advance(0)                          # shown to the pages
            await ws.send_str(json.dumps({"type": "input", "value": True}))  # the owner
            reset = await next_of(ws, "reset")                               # the shell shown, its tail next
            await ws.send_bytes(b"\x1b[24;1R")                               # an answer before the ack: dropped
            await asyncio.sleep(0.2)                                         # the server's turn
            await ws.send_str(json.dumps({"type": "ack", "n": reset["n"]}))  # the widget wrote the tail
            await ws.send_bytes(b"made-up keys")                             # typed after it
            await until(lambda: shell.fed)                                   # reached
            return first, reset, shell.fed
    first, reset, fed = asyncio.run(body())                                  # one run
    assert first == [{"type": "owner", "owner": False}, {"type": "size", "cols": 120, "rows": 36},
                     {"type": "reset", "n": 0}, {"type": "tail"}]            # the page's first frames
    assert reset["type"] == "reset" and fed == [b"made-up keys"]             # the answer never arrived


def test_a_page_that_falls_behind_is_resynced_and_keeps_typing(tmp_path):
    # Catches: a command that prints without end closing the drawer's socket for good.
    async def body():
        adapters, ptys = recording(tmp_path)                                 # the fakes
        async with served(tmp_path, adapters) as (backend, client):
            ws, _ = await joined(client, backend)                            # a page
            await shown(backend, ws)                                         # a shell, owned, acknowledged
            shell = [p for p in ptys if p.opened.argv[1:] == ("-l",)][0]     # its pty
            chunk = b"made-up line of a long output\r\n" * 2048              # 64 KiB
            for _ in range((20 << 20) // len(chunk)):                        # 20 MiB, faster than any page reads
                shell.emit(chunk)                                            # queued, then emptied past the bound
            seen, resets = 0, []                                             # bytes read; resets read
            while not resets or seen < 1:                                    # until the resync's reset came
                message = await asyncio.wait_for(ws.receive(), 10)           # the next frame
                assert message.type in (WSMsgType.TEXT, WSMsgType.BINARY), message  # never a close
                if message.type == WSMsgType.TEXT and json.loads(message.data)["type"] == "reset":
                    resets.append(json.loads(message.data)["n"])             # the resync
                seen += 1                                                    # one more frame
            while (message := await asyncio.wait_for(ws.receive(), 10)).type != WSMsgType.TEXT \
                    or json.loads(message.data)["type"] != "tail":           # up to the tail's end
                assert len(message.data) <= 256 * 1024                       # the tail, bounded
            await ws.send_str(json.dumps({"type": "ack", "n": resets[0]}))   # written
            await ws.send_bytes(b"made-up key")                              # typed after it
            await until(lambda: shell.fed)                                   # reached
            return shell.fed, ws.closed
    fed, closed = asyncio.run(body())                                        # one run
    assert fed == [b"made-up key"] and closed is False                       # open, and the key arrived
