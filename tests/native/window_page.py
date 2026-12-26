"""The page in the packaged app's own window, reached through its debugging port (Chromium's own switch, given at that
one start): the automatic person of the browser checks, over a page that is there already. Its pictures are of the page
as the window draws it, never of the window's own controls: those are in the pictures of the screen."""
from __future__ import annotations

import asyncio                                                               # one loop
import time                                                                  # the bound
from pathlib import Path                                                     # the pictures' folder

import aiohttp                                                               # the port's list, the page's socket

from tests.e2e.cdp import Target                                             # one page
from tests.e2e.person import AutoPerson                                      # a person's actions on it

SERVED = "http://127.0.0.1:"                                                 # the backend's page; the launch page is a file
APART = "?apart="                                                            # in the address of a session's own window
SWITCH = "--remote-debugging-port="                                          # Chromium's own


class InWindow(AutoPerson):
    """A person at the packaged app's one page."""

    def __init__(self, port: int, pictures: Path, apart: bool = False):
        """`port`: the one the app was started with. `apart`: the page of the one session that has a window of its own,
        not the app's main one. No browser is started."""
        super().__init__("", pictures, pictures)                             # its actions; its browser is never started
        self.apart = apart                                                   # which of the pages
        self.port, self.http = port, None                                    # not connected yet

    async def start(self, bound_s: float = 60.0) -> None:
        """Wait for the page that the backend serves, and connect to it."""
        self.dir.mkdir(parents=True, exist_ok=True)                          # the pictures' folder
        self.http = aiohttp.ClientSession()                                  # one client
        found = await self._served(bound_s)                                  # the window loaded it
        self.page = Target(self.http, found["webSocketDebuggerUrl"], found["id"])  # that page
        await self.page.connect()                                            # connected
        self.chrome.front = self.page                                        # a window's one page: always in front

    async def stop(self) -> None:
        """Leave the page; the window stays as it is."""
        if self.page is not None:                                            # connected
            await self.page.close_socket()                                   # our side
        if self.http is not None:                                            # the client
            await self.http.close()                                          # closed

    def _ours(self, address: str) -> bool:
        """Whether a page at this address is the one this person is for."""
        return address.startswith(SERVED) and (APART in address) == self.apart  # the backend's; which window's

    async def _served(self, bound_s: float) -> dict:
        """The port's entry of the backend's page."""
        end, seen = time.monotonic() + bound_s, "nothing answers at the port"  # bounded; what was there
        while time.monotonic() < end:                                        # until it is loaded
            try:
                async with self.http.get(f"http://127.0.0.1:{self.port}/json/list") as answer:  # every page
                    seen = await answer.json(content_type=None)              # as Chromium lists them
                for entry in seen:                                           # the window's, and nothing else
                    if entry.get("type") == "page" and self._ours(entry.get("url", "")):  # the backend's, and the one meant
                        return entry                                         # with its socket's address
            except (aiohttp.ClientError, ValueError):                        # not up yet
                pass                                                         # asked again
            await asyncio.sleep(0.25)                                        # a pause
        raise AssertionError(f"the window never loaded the app's page: {seen}")  # said whole
