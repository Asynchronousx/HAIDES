"""the whole app (`tests/contract/test_lead_whole.App`: real adapters, real terminals, a made-up CLI) with a
page that shows its pane and the real program `haides`, run by a shell that has a session's variable or none."""
import asyncio
import json
import os
import shlex

import aiohttp

from tests.contract.test_lead_whole import App
from tests.usecases.held_rig import until

VARIABLE = "TALKER_SESSION"


class Whole(App):
    """The app, one page, and `haides` as each caller runs it."""

    def __init__(self, folder):
        super().__init__(folder)
        self.folder = folder

    async def __aenter__(self):
        await super().__aenter__()
        self.web = aiohttp.ClientSession()
        self.base = f"http://127.0.0.1:{self.backend.access.port}/{self.backend.access.secret}"
        self.page = await self.web.ws_connect(f"{self.base}/term")
        self.screen = bytearray()
        self.reader = asyncio.create_task(self._reads())
        await self.page.send_str(json.dumps({"type": "resize", "cols": 100, "rows": 30}))
        await self.page.send_str(json.dumps({"type": "visible", "value": True}))
        return self

    async def _reads(self):
        async for frame in self.page:
            if frame.type == aiohttp.WSMsgType.BINARY:
                self.screen += frame.data
            elif frame.type == aiohttp.WSMsgType.TEXT and (told := json.loads(frame.data)).get("type") == "reset":
                await self.page.send_str(json.dumps({"type": "ack", "n": told["n"]}))

    async def __aexit__(self, *error):
        self.reader.cancel()
        await self.page.close()
        await self.web.close()
        await super().__aexit__(*error)

    def own(self, key):
        """What its CLI calls it."""
        return next(row.raw["id"] for row in self.backend.sessions.rows() if row.key == key)

    def row(self, key):
        return next((row for row in self.backend.sessions.rows() if row.key == key), None)

    async def haides(self, line, by=None, given=None, **more):
        """`haides <line>` run by the session `by` (its key), or by a terminal of the person's: code, words."""
        env = {"PATH": f"{self.folder / 'bin'}:/usr/bin:/bin", "HOME": str(self.home), "LANG": "C.UTF-8",
               "XDG_RUNTIME_DIR": str(self.folder / "run"), **more}
        if by is not None:
            env[VARIABLE] = self.own(by)
        run = await asyncio.create_subprocess_exec("bash", "-c", f"haides {line}", env=env, cwd=str(self.work),
                                                   stdin=asyncio.subprocess.PIPE if given is not None else asyncio.subprocess.DEVNULL,
                                                   stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        said, _ = await asyncio.wait_for(run.communicate(None if given is None else given.encode()), 30)
        return run.returncode, said.decode("utf-8", "replace").strip()

    async def types(self, key, text):
        """The person's keys in the pane of `key`, through the page's socket."""
        await self.page.send_str(json.dumps({"type": "input", "value": True}))  # this page owns the pane from now on
        await self.page.send_bytes(text.encode())

    def asked(self, key):
        """Every prompt it got."""
        return [text for kind, text in self.record(key) if kind == "asked"]


__all__ = ["Whole", "until", "os", "shlex"]
