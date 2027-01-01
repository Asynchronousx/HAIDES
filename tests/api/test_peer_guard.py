"""The account check of the page's guard: a loopback connection whose client end belongs to another account of the
machine is refused before anything else, on every route, and a one-time code it offers is not spent.

The real application over the fakes, with the made-up reader of the TCP tables (`tests/fakes/peer.py`) standing for
another account's client, for a table that cannot be read and for an answer that takes a while; every other check of
the API runs the real reader.
Each request that must arrive on a connection of its own is written by hand on a fresh socket, so the client's own
port is known and the guard's one verdict per connection cannot carry over from one request to the next.
"""
import asyncio                                                               # the in-process server, the raw sockets
import socket                                                                # a client that goes in a way of its own
import struct                                                                # how it goes: at once

import aiohttp                                                               # a refused socket handshake
import pytest                                                                # one case a way to go
from aiohttp import web                                                      # the server that the app itself starts
from aiohttp.test_utils import TestServer                                    # an app served as built

from ade import launcher                                                     # the real composition
from ade.adapters import hosted                                              # this host's reader, the real one
from ade.adapters.peer import Owner                                          # the reader's answer
from ade.api import shell_socket, term_socket                                # two socket routes
from ade.api.access import new_code, same_account                            # the code; the account rule
from ade.api.control import ROUTE                                            # `/control`
from ade.api.server import COMMAND_ROUTE, STATE_ROUTE, build_app             # the page's routes; the bare app
from ade.usecases.who_calls import WhoCalls                                  # who calls `/control`
from tests.api.served import served                                          # the served backend
from tests.fakes.app import fake_adapters                                    # the fakes
from tests.fakes.peer import OWN_UID, FakePeerReader                         # the made-up reader

OTHER_UID = OWN_UID + 1                                                      # another account of the same machine
REFUSED = (403, "refused")                                                   # the answer, which says nothing of why


async def raw(port: int, method: str, path: str, headers: "dict | None" = None, body: bytes = b""):
    """One request on a connection of its own, written by hand: (status, headers, text, the client's own port)."""
    reader, writer = await asyncio.open_connection("127.0.0.1", port)        # a fresh connection
    own_port = writer.get_extra_info("sockname")[1]                          # the client's end, as the tables list it
    head = {"Host": f"127.0.0.1:{port}", "Connection": "close", "Content-Length": str(len(body)), **(headers or {})}
    writer.write(f"{method} {path} HTTP/1.1\r\n".encode() + "".join(f"{k}: {v}\r\n" for k, v in head.items()).encode()
                 + b"\r\n" + body)                                           # the request, whole
    data = await reader.read()                                               # until the server closes
    writer.close()                                                           # this side too
    await writer.wait_closed()                                               # gone
    top, _, text = data.partition(b"\r\n\r\n")                               # the head and the body
    status, *lines = top.decode("latin-1").split("\r\n")                     # `HTTP/1.1 403 Forbidden`, the headers
    found = {k.strip().lower(): v.strip() for k, _, v in (line.partition(":") for line in lines)}
    return int(status.split()[1]), found, text.decode("utf-8", "replace"), own_port


async def status_text(port: int, method: str, path: str, **kw) -> "tuple[int, str]":
    """(status, text) of one request on a connection of its own."""
    status, _headers, text, _port = await raw(port, method, path, **kw)     # the parts a check compares
    return status, text                                                      # as compared


async def handshake(port: int, path: str) -> int:
    """The status of a WebSocket handshake at `path`, on a connection of its own (101 when it opened)."""
    async with aiohttp.ClientSession() as session:                           # its own connections, no proxy
        try:
            async with session.ws_connect(f"http://127.0.0.1:{port}{path}"):  # no Origin, as a script would
                return 101                                                   # opened
        except aiohttp.WSServerHandshakeError as refused:                    # refused before the socket
            return refused.status                                            # its status


def with_reader(root, reader: FakePeerReader) -> "launcher.Adapters":
    """The fakes, with `reader` in place of the real reader of the TCP tables."""
    adapters = fake_adapters(root)                                           # every other adapter faked
    adapters.peer = reader                                                   # the made-up account check
    return adapters                                                          # for `served`


def test_another_account_cannot_redeem_the_code_and_does_not_spend_it(tmp_path):
    # Catches: the race of a code read from the browser's command line (another account redeems it first and takes
    # the secret), a refusal that spends the code (the window's own request then answers 404), or a guard that asks
    # the tables about the wrong end of the connection.
    async def body():
        reader = FakePeerReader(answers=[Owner(uid=OTHER_UID)])              # the first connection: another account
        async with served(tmp_path, with_reader(tmp_path, reader)) as (backend, _client):
            port, code = backend.access.port, new_code(backend.access, backend.adapters.clock.monotonic())  # alive
            status, _headers, text, other_port = await raw(port, "GET", f"/{code}")  # offered first, by the other
            assert (status, text) == REFUSED                                 # 403, nothing said of why
            status, headers, _text, own_port = await raw(port, "GET", f"/{code}")  # the window's own request next
            assert status == 302 and headers["location"] == f"/{backend.access.secret}/"  # the code still works
            assert reader.asked == [("127.0.0.1", other_port, "127.0.0.1", port),  # the client's end, then the server
                                    ("127.0.0.1", own_port, "127.0.0.1", port)]
    asyncio.run(body())


def test_another_account_is_refused_on_every_route_with_the_right_secret_or_token(tmp_path):
    # Catches: a route the account check misses (the page, an asset, a command, the state, terminal or shell socket,
    # the control endpoint with its token), a check that comes after the Host check, or an answer that says why.
    async def body():
        reader = FakePeerReader(uid=OTHER_UID)                               # every connection: another account
        async with served(tmp_path, with_reader(tmp_path, reader)) as (backend, _client):
            port, secret, token = backend.access.port, backend.access.secret, backend.access.token  # all three known
            command = {"headers": {"Content-Type": "application/json"}, "body": b'{"name": "state", "args": {}}'}
            control = {"headers": {"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
                       "body": b'{"command": "state", "args": {}, "caller": null}'}  # as `ade` posts it
            asks = [("GET", f"/{secret}/", {}), ("GET", f"/{secret}/style.css", {}), ("GET", f"/{secret}/js/main.js", {}),
                    ("POST", f"/{secret}/{COMMAND_ROUTE}", command), ("POST", ROUTE, control),
                    ("GET", f"/{secret}/", {"headers": {"Host": f"evil.example:{port}"}})]  # refused before the Host
            for method, path, kw in asks:                                    # each on a connection of its own
                assert await status_text(port, method, path, **kw) == REFUSED, (method, path)
            for route in (STATE_ROUTE, term_socket.ROUTE, shell_socket.ROUTE, f"{shell_socket.ROUTE}?slot=1"):
                assert await handshake(port, f"/{secret}/{route}") == 403, route  # no socket opens
            reader.uid = OWN_UID                                             # now the backend's own account
            assert (await status_text(port, "GET", f"/{secret}/"))[0] == 200  # the same page served
            assert (await status_text(port, "POST", f"/{secret}/{COMMAND_ROUTE}", **command))[0] == 200
            assert (await status_text(port, "POST", ROUTE, **control))[0] == 200  # the same token works
            assert await handshake(port, f"/{secret}/{STATE_ROUTE}") == 101  # and the socket opens
    asyncio.run(body())


def test_an_app_whose_account_check_was_never_stored_refuses_everything(tmp_path):
    # Catches: a rig or a start that forgets to store the check and so serves every account (fail open).
    async def body():
        backend = launcher.build(fake_adapters(tmp_path))                    # the real wiring, then
        app = build_app(backend.access, backend.table, backend.hub, backend.terminal, backend.adapters.clock,
                        who=WhoCalls(backend.sessions))                        # the same routes, no check stored
        server = TestServer(app, host="127.0.0.1")                           # a free port
        await server.start_server()                                          # serving
        backend.access.port = port = server.port                             # the Host check can pass
        try:
            code = new_code(backend.access, backend.adapters.clock.monotonic())  # a live code
            assert await status_text(port, "GET", f"/{code}") == REFUSED     # not redeemed
            assert await status_text(port, "GET", f"/{backend.access.secret}/") == REFUSED  # no page
            control = {"headers": {"Content-Type": "application/json",
                                   "Authorization": f"Bearer {backend.access.token}"}, "body": b'{"command": "state"}'}
            assert await status_text(port, "POST", ROUTE, **control) == REFUSED  # no command either
        finally:
            await server.close()                                             # the port released
    asyncio.run(body())


def test_unreadable_tables_refuse_every_request_and_say_why_once(tmp_path):
    # Catches: a machine whose tables cannot be read served all the same (fail open), its window left empty with no
    # line in the log, a log line per request, or a refusal without the one more read.
    async def body():
        reader = FakePeerReader(uid=None, error="/made/up/tcp: Permission denied")  # every read fails
        async with served(tmp_path, with_reader(tmp_path, reader)) as (backend, client):
            port, secret = backend.access.port, backend.access.secret        # the page's address
            for _ in range(3):                                               # three connections of their own
                assert await status_text(port, "GET", f"/{secret}/") == REFUSED  # refused, nothing said of why
            for _ in range(5):                                               # five requests of one client
                answer = await client.get(f"/{secret}/style.css")            # it would keep its connection
                assert (answer.status, await answer.text()) == REFUSED       # refused all the same
            said = [fields for kind, fields in backend.adapters.log.events if kind == "server.account_refused"]
            assert said == [{"reason": "tables unreadable", "error": "/made/up/tcp: Permission denied"}]  # once
            assert len(reader.asked) == 16                                   # eight connections, two reads each
    asyncio.run(body())


def test_an_answer_that_came_too_late_once_does_not_refuse_the_window_for_good(tmp_path):
    # Catches: a refusal that stays with a connection which the browser keeps and uses again: the window, refused once
    # because the program that was asked took too long, would be lost with every address it loads next.
    async def body():
        late = Owner(error="a program: no answer within 2.0 s")              # as `adapters/macos/peer_lsof` says it
        reader = FakePeerReader(answers=[late, late])                        # at the first request; then this account
        async with served(tmp_path, with_reader(tmp_path, reader)) as (backend, client):
            got = [(await client.get(f"/{backend.access.secret}/")).status for _ in range(3)]  # one client's
            assert got == [403, 200, 200]                                    # refused, asked about anew, and kept
            assert len(reader.asked) == 3                                    # twice, then once for the other two
    asyncio.run(body())


def test_another_error_is_another_line_and_the_log_is_never_filled(tmp_path):
    # Catches: a second reason lost behind the first (a machine whose list is empty and whose other way fails later
    # would show the harmless one alone), or a line for each connection of another account when the words change.
    async def body():
        reader = FakePeerReader(uid=None)                                    # nobody is ever named
        async with served(tmp_path, with_reader(tmp_path, reader)) as (backend, _client):
            for why in (None, "a list: no row", None, "a list: no row", "a program: no answer", *map(str, range(20))):
                reader.error = why                                           # what the tables say this time
                assert await status_text(backend.access.port, "GET", "/") == REFUSED  # a connection of its own
            said = [fields for kind, fields in backend.adapters.log.events if kind == "server.account_refused"]
            assert said[:3] == [{"reason": "not listed"}, {"reason": "tables unreadable", "error": "a list: no row"},
                                {"reason": "tables unreadable", "error": "a program: no answer"}]  # each once
            assert len(said) == 8                                            # and no more in the backend's life
    asyncio.run(body())


@pytest.mark.parametrize("reset", [False, True], ids=["closed", "reset behind a body that nobody reads"])
def test_a_client_that_goes_before_the_answer_is_not_served(tmp_path, reset):
    # Catches: a request of another account served because, when its answer came, its client had gone and a program of
    # the person's had the same port; or a client that merely went taking the one line of the log that says why.
    asked, gone = asyncio.Event(), asyncio.Event()                           # the first question; its client's end

    class Late(FakePeerReader):
        """This account for everybody; the first answer comes only once the client that it is about has gone."""

        async def owner(self, *ends) -> Owner:
            """As whoever has the port by then."""
            if not asked.is_set():                                           # the first connection
                asked.set()                                                  # it is being asked about
                await gone.wait()                                            # as a program that takes a while
            return await super().owner(*ends)                                # this account's

    async def body():
        backend = launcher.build(with_reader(tmp_path, Late()))              # the real wiring
        runner = web.AppRunner(backend.app, access_log=None)                 # as `ade/serving.py` serves: a request
        await runner.setup()                                                 # goes on there when its client has gone
        await web.TCPSite(runner, "127.0.0.1", 0).start()                    # (aiohttp's test server would cut it off)
        try:
            backend.access.port = port = runner.addresses[0][1]              # the Host check can pass
            code = new_code(backend.access, backend.adapters.clock.monotonic())  # alive
            loop, client = asyncio.get_running_loop(), socket.socket()       # by hand, to go as the case says
            client.setblocking(False)                                        # on the loop
            await loop.sock_connect(client, ("127.0.0.1", port))             # its own connection
            sent = 1 << 20 if reset else 0                                   # more than the server takes in unread
            head = f"POST /{code} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nContent-Length: {sent * 2}\r\n\r\n"
            await loop.sock_sendall(client, head.encode() + b"x" * sent)     # the code is offered
            await asked.wait()                                               # whose is it?
            if reset:                                                        # with no farewell
                client.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
            client.close()                                                   # it goes
            await asyncio.sleep(0.05)                                        # what the server's loop can see, it saw
            gone.set()                                                       # now the answer comes: this account
            assert (await raw(port, "GET", f"/{code}"))[0] == 302            # the code was not spent: the window has it
            assert not [k for k, _f in backend.adapters.log.events if k == "server.account_refused"]  # nothing to say
        finally:
            await runner.cleanup()                                           # the port released
    asyncio.run(body())


def test_a_line_that_appears_a_moment_late_is_read_once_more(tmp_path):
    # Catches: a client refused because its line was not yet in the table at the first read.
    async def body():
        reader = FakePeerReader(answers=[Owner()])                           # no line at first, then the own account
        async with served(tmp_path, with_reader(tmp_path, reader)) as (backend, _client):
            assert (await status_text(backend.access.port, "GET", f"/{backend.access.secret}/"))[0] == 200
            assert len(reader.asked) == 2                                    # the one more read
            assert not [k for k, _f in backend.adapters.log.events if k == "server.account_refused"]  # nothing refused
    asyncio.run(body())


def test_eighty_requests_on_one_connection_cost_one_read(tmp_path):
    # Catches: a verdict not kept per connection, so a page's eighty requests each walk the kernel's tables.
    async def body():
        reader = FakePeerReader()                                            # the own account
        async with served(tmp_path, with_reader(tmp_path, reader)) as (backend, client):
            secret = backend.access.secret                                   # the page's prefix
            paths = [f"/{secret}/", f"/{secret}/style.css", f"/{secret}/js/main.js", f"/{secret}/js/api.js"]
            for number in range(80):                                         # a page load's worth
                answer = await client.get(paths[number % len(paths)])        # one keep-alive connection
                assert answer.status == 200 and await answer.read()          # served, read whole
            assert len(reader.asked) == 1                                    # one read for all of them
    asyncio.run(body())


def test_the_rule_alone_and_the_reader_every_rig_runs():
    # Catches: a rule that serves an owner it could not read, or another account; a launcher whose default reader
    # is a stand-in or None (a switch that turns the check off); rigs that never run the real reader.
    assert same_account(4242, 4242) is True                                  # the own account
    assert same_account(4343, 4242) is False                                 # another account
    assert same_account(None, 4242) is False                                 # unreadable, or no line shows it
    assert same_account(0, 4242) is False                                    # the administrator is another account
    assert type(launcher.Adapters.__dataclass_fields__["peer"].default_factory()) is hosted.half("peer")  # this host's
