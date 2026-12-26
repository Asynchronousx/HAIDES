"""The control route in the real application: `build_app` serves
`POST /control` beside the page, and the page's guard hands exactly that request to its handler, whose own check is
the route's only gate. Through the real application here, never through a handler put in front of the guard by a
test.
"""
import asyncio                                                               # the in-process server

import aiohttp                                                               # a refused socket handshake
import pytest                                                                # the expected refusal

from ade.api.control import ROUTE                                            # `/control`
from tests.api.served import served                                          # the real application, on a free port

EVIL = "http://evil.example"                                                 # another page's origin


def test_the_token_opens_the_table_and_nothing_else(tmp_path):
    # Catches: a route that answers without the token, with a wrong one, from a browser page or a foreign host; a
    # token that opens the page, an asset, a socket or `GET /control`; a guard that hands more than `POST /control`
    # to the route.
    async def body():
        async with served(tmp_path) as (backend, client):
            token, port = backend.access.token, backend.access.port          # the control token; the bound port
            bearer = {"Authorization": f"Bearer {token}"}                    # as `ade` sends it
            for path in ("/", f"/{token}/", f"/{token}/style.css", f"/{token}/js/main.js", ROUTE, f"{ROUTE}/"):
                assert (await client.get(path, headers=bearer)).status == 404, path  # nothing else opens
            assert (await client.put(ROUTE, headers=bearer, json={"command": "state"})).status == 404  # POST only
            assert (await client.post(f"{ROUTE}/x", headers=bearer, json={"command": "state"})).status == 404
            for route in ("state", "term"):                                  # the two sockets
                with pytest.raises(aiohttp.WSServerHandshakeError) as refused:
                    await client.ws_connect(f"/{token}/{route}", headers=bearer)  # the token as the secret
                assert refused.value.status == 404, route                    # no socket
            refusals = [({}, 401), ({"Authorization": "Bearer wrong"}, 401), ({**bearer, "Origin": EVIL}, 403),
                        ({**bearer, "Origin": f"http://127.0.0.1:{port}"}, 403),
                        ({**bearer, "Host": f"evil.example:{port}"}, 403)]   # each refused by the route's check
            for headers, status in refusals:                                 # one at a time
                answer = await client.post(ROUTE, headers=headers, json={"command": "state"})
                said = await answer.json()                                   # the refusal's words
                assert answer.status == status and said["ok"] is False and token not in said["error"], headers
            assert backend.hub.state()["driving"]["outside"] is None         # no refused call reached the table
            answer = await client.post(ROUTE, headers=bearer, json={"command": "state"})  # the one way in
            assert answer.status == 200 and (await answer.json())["result"]["version"] == 1  # the table answered
            assert answer.headers["Referrer-Policy"] == "no-referrer" and answer.headers["Cache-Control"] == "no-store"
            page = await client.get(f"/{backend.access.secret}/")            # the page, as before
            assert page.status == 200                                        # untouched
    asyncio.run(body())


def test_a_persons_command_is_refused_there_by_the_table(tmp_path):
    # Catches: a delete or a bounding setting reachable by a caller through the real route.
    async def body():
        async with served(tmp_path) as (backend, client):
            bearer = {"Authorization": f"Bearer {backend.access.token}"}     # the right token
            deleted = await client.post(ROUTE, headers=bearer, json={"command": "delete", "args": {"session": "x"}})
            setting = await client.post(ROUTE, headers=bearer, json={"command": "setting",
                                                                     "args": {"name": "cap", "value": "9"}})
            return await deleted.json(), await setting.json()
    deleted, setting = asyncio.run(body())
    assert deleted == {"ok": False, "error": "delete: only the person does this, in HAIDES's window"}
    assert setting == {"ok": False, "error": "setting: only the person does this, in HAIDES's window"}
