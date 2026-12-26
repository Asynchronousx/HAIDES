"""A served start says in the log what it waited for: the milliseconds from its first line to the list, to the whole
state, and to the first page's socket. Served over the fakes, with a page's socket of the test's own."""
import asyncio                                                               # the backend and its page, side by side
import os                                                                    # this process
import signal                                                                # the end, as Ctrl+C

import aiohttp                                                               # the page's socket

from ade import launcher                                                     # under test
from ade.model.start_lines import HOST                                       # the loopback
from tests.desktop_rig import own_folders                                    # the test's own folders
from tests.fakes.app import fake_adapters                                    # a fake for every adapter


def test_a_start_says_when_the_list_the_state_and_the_page_were_there(tmp_path, monkeypatch):
    # Catches: a slow start that leaves nobody a trace of what was slow; or a line at every page after the first.
    own_folders(monkeypatch, tmp_path)                                       # never the person's

    async def body():
        adapters = fake_adapters(tmp_path / "app")
        backend = launcher.build(adapters)
        served = asyncio.create_task(launcher.serve(backend))
        while not any(kind == "start.state_pushed" for kind, _ in adapters.log.events):
            assert not served.done()                                         # it runs
            await asyncio.sleep(0.01)
        await adapters.clock.advance(0.25)                                   # the window takes its time
        address = f"http://{HOST}:{backend.access.port}"
        async with aiohttp.ClientSession(headers={"Origin": address}) as web:
            for _page in range(2):                                           # two pages, one after the other
                async with web.ws_connect(f"{address}/{backend.access.secret}/state") as page:
                    assert (await page.receive_json())["type"] == "state"
        os.kill(os.getpid(), signal.SIGTERM)                                 # held by the backend's own handler
        assert await served == 0
        return [(kind, fields) for kind, fields in adapters.log.events
                if kind in ("start.environment", "start.list_read", "start.state_pushed", "start.page_joined")]
    first, *lines = asyncio.run(body())
    assert first[0] == "start.environment"                                   # what they are counted from
    assert lines == [("start.list_read", {"ms": 0}), ("start.state_pushed", {"ms": 0}), ("start.page_joined", {"ms": 250})]
