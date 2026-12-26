"""The command `folders` is of the person's kind: the page is answered
the folders under what was typed, and the control endpoint refuses it before any handler runs, so another session
can never list folders through it. Through the real application.
"""
import asyncio                                                               # the in-process server

from ade.api.control import ROUTE                                            # `/control`
from tests.api.served import served                                          # the real application, on a free port
from tests.fakes.app import fake_adapters                                    # the fakes, one folder added


def test_folders_answered_to_the_page_refused_at_the_control_endpoint(tmp_path):
    # Catches: folder names (a read outside any checkout) reachable by an outside caller, or the page's own
    # completion refused.
    adapters = fake_adapters(tmp_path)                                       # the fakes
    home = str(adapters.env.home())                                          # the fake environment's home
    adapters.fs.add_dir(f"{home}/made-up-folder")                            # one folder there

    async def body():
        async with served(tmp_path, adapters) as (backend, client):
            payload = {"name": "folders", "args": {"typed": "~/"}}           # as the page sends it
            page = await (await client.post(f"/{backend.access.secret}/command", json=payload)).json()
            bearer = {"Authorization": f"Bearer {backend.access.token}"}     # the right token
            outside = await (await client.post(ROUTE, headers=bearer, json={"command": "folders",
                                                                           "args": {"typed": "~/"}})).json()
            return page, outside
    page, outside = asyncio.run(body())
    assert page["ok"] is True and page["result"]["names"] == ["made-up-folder"]
    assert page["result"]["said"] == "choose one of your folders, or ~ for all of your home"                # the rule's own words
    assert outside == {"ok": False, "error": "folders: only the person does this, in HAIDES's window"}
