"""A minimal DevTools-protocol client over aiohttp's WebSocket.

It starts headless Chrome with a profile of its own and a remote-debugging port on the loopback, opens pages,
dispatches real input events (`Input.dispatchKeyEvent`, `Input.dispatchMouseEvent`), changes the viewport, reads
values with `Runtime.evaluate`, takes screenshots, and shuts that Chrome down. Headless on purpose: a visible window
on the person's desktop would take their keystrokes. No new dependency: aiohttp's client is enough. This is the one
module that starts the checks' browser.

Which Chrome: the environment variable `ADE_TEST_BROWSER` (`BROWSER_VARIABLE`) names an executable, a name on the
`PATH` or an absolute path, started with the same flags (a CI runner names its own Chrome so). Unset or empty, it is
Chrome from the Flatpak. A variable of the app's own on purpose: a generic one such as `CHROME_BIN` is often set for
other tools and must never move the checks by itself.

The profile folder is the caller's (a test's temporary folder). A named executable keeps it there. The Flatpak does
not: its sandbox maps `/tmp` to `$XDG_RUNTIME_DIR/.flatpak/<app>/tmp`, a memory-backed folder nobody empties, so for
the Flatpak `close()` removes the profile where it really lies (`remove_sandbox_copy`). Left there, the profiles of a
day of runs filled that folder (3 GB) and no Flatpak app could start.
"""
import asyncio                                                               # one loop
import base64                                                                # screenshots
import itertools                                                             # message ids
import json                                                                  # commands and results
import os                                                                    # the process group, the runtime folder
import shutil                                                                # a profile removed where it lies
import signal                                                                # TERM, KILL
import socket                                                                # a free port
import sys                                                                   # which system this is
from pathlib import Path                                                     # the profile folder

import aiohttp                                                               # HTTP and WebSocket client

CHROME = ("flatpak", "run", "com.google.Chrome")                             # the reference browser
BROWSER_VARIABLE = "ADE_TEST_BROWSER"                                        # names another executable, when set
FLAGS = ("--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
         "--mute-audio", "--remote-debugging-address=127.0.0.1",             # no window, no first-run pages, loopback
         "--enable-unsafe-swiftshader")                                      # WebGL drawn in software: asked by name
ALT, CTRL, META, SHIFT = 1, 2, 4, 8                                          # the protocol's modifier bits
NAMED = {"Enter": ("Enter", 13), "Escape": ("Escape", 27), "Backspace": ("Backspace", 8), "Tab": ("Tab", 9),
         "ArrowLeft": ("ArrowLeft", 37), "ArrowUp": ("ArrowUp", 38), "ArrowRight": ("ArrowRight", 39),
         "ArrowDown": ("ArrowDown", 40), "PageUp": ("PageUp", 33), "PageDown": ("PageDown", 34),
         "ContextMenu": ("ContextMenu", 93), "F10": ("F10", 121)}            # key → code, vk; the menu's two keys


def free_port() -> int:
    """A free TCP port on the loopback."""
    with socket.socket() as s:                                               # bound, then released
        s.bind(("127.0.0.1", 0))                                             # any free port
        return s.getsockname()[1]                                            # the port


def key_codes(key: str) -> "tuple[str, int]":
    """(code, virtual key) of a key: a named one, a letter or a digit, the space bar; (\"\", 0) for anything else
    (a virtual key taken from another character's code point would be another key: 45 is Insert)."""
    if key in NAMED:                                                         # Enter, Escape, the arrows, …
        return NAMED[key]                                                    # its code and virtual key
    if len(key) == 1 and key.isascii() and key.isalnum():                    # a letter or a digit
        return (f"Key{key.upper()}" if key.isalpha() else f"Digit{key}"), ord(key.upper())  # its physical key
    return ("Space", 32) if key == " " else ("", 0)                          # the space bar, or no code at all


def native(vk: int) -> dict:
    """The key's number on this system, where the browser is told one. Not on the second host: its keys have other
    numbers, and an event with a number goes on to the application's menus when the page leaves it (Chromium's
    `input_handler.cc`), which would take it for another key."""
    return {} if sys.platform == "darwin" else {"nativeVirtualKeyCode": vk}  # without one it stays in the page


class Target:
    """One page (a DevTools target): commands by id, results awaited, events ignored."""

    def __init__(self, http: aiohttp.ClientSession, ws_url: str, target_id: str):
        """Not connected until `connect()`."""
        self.http, self.ws_url, self.id = http, ws_url, target_id            # where and which
        self.ws: "aiohttp.ClientWebSocketResponse | None" = None             # the socket
        self.ids = itertools.count(1)                                        # message ids
        self.waiting: "dict[int, asyncio.Future]" = {}                       # id → result
        self.reader: "asyncio.Task | None" = None                            # the reading task

    async def connect(self) -> None:
        """Open the target's socket and start reading it."""
        self.ws = await self.http.ws_connect(self.ws_url, max_msg_size=64 << 20)  # screenshots are big
        self.reader = asyncio.get_running_loop().create_task(self._read())   # results by id

    async def _read(self) -> None:
        """Resolve each result to the command that asked for it; when the socket closes, nobody waits forever."""
        async for msg in self.ws:                                            # until closed
            if msg.type != aiohttp.WSMsgType.TEXT:                           # only JSON is expected
                continue                                                     # the next one
            data = json.loads(msg.data)                                      # a result or an event
            future = self.waiting.pop(data.get("id"), None)                  # a result has an id
            if future is None or future.done():                              # an event, or nobody waits
                continue                                                     # the next one
            if "error" in data:                                              # the command failed
                future.set_exception(RuntimeError(data["error"]))            # raised where it was sent
            else:                                                            # it ran
                future.set_result(data.get("result", {}))                    # its result
        for future in self.waiting.values():                                 # the socket closed
            if not future.done():                                            # still waited for
                future.set_exception(ConnectionError("target closed"))       # told

    async def send(self, method: str, params: "dict | None" = None, timeout: float = 30.0) -> dict:
        """One command and its result."""
        number = next(self.ids)                                              # its id
        future = asyncio.get_running_loop().create_future()                  # resolved by `_read`
        self.waiting[number] = future                                        # registered before sending
        await self.ws.send_str(json.dumps({"id": number, "method": method, "params": params or {}}))  # sent
        return await asyncio.wait_for(future, timeout)                       # the result

    async def eval(self, expression: str):
        """`Runtime.evaluate`, by value, promises awaited; a script error is raised."""
        result = await self.send("Runtime.evaluate", {"expression": expression, "returnByValue": True,
                                                      "awaitPromise": True})  # evaluated in the page
        details = result.get("exceptionDetails")                             # set when the script threw
        if details:                                                          # a script error is an error
            raise RuntimeError(f"page script failed: {(details.get('exception') or {}).get('description') or details.get('text')}")
        return result.get("result", {}).get("value")                         # the value

    async def key(self, key: str, modifiers: int = 0, text: "str | None" = None) -> None:
        """One key press and release, as a keyboard sends it: a printable key and Enter carry their character, so the page
        gets a `keypress` behind the `keydown`; with Ctrl, Alt or Meta held there is none. `text`: another one."""
        if text is None and not modifiers & ~SHIFT:                          # nothing held that takes it away
            text = "\r" if key == "Enter" else key if len(key) == 1 else None
        code, vk = key_codes(key)                                            # its physical key
        down = {"type": "keyDown" if text else "rawKeyDown", "key": key, "code": code, "windowsVirtualKeyCode": vk,
                **native(vk), "modifiers": modifiers}                        # rawKeyDown: no character
        if text:                                                             # a printable key
            down.update(text=text, unmodifiedText=text)                      # the character it types
        await self.send("Input.dispatchKeyEvent", down)                      # pressed
        await self.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code,
                                                   "windowsVirtualKeyCode": vk, "modifiers": modifiers})  # released

    async def type_text(self, text: str, pause: float = 0.03) -> None:
        """Type printable text one key at a time, as a person types."""
        for character in text:                                               # each character
            await self.key(character, 0, character)                          # a printable key
            await asyncio.sleep(pause)                                       # a person's pace

    async def mouse(self, x: float, y: float, modifiers: int = 0, button: str = "left") -> None:
        """Move to (x, y), then press and release one button with the given modifiers."""
        await self.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y, "modifiers": modifiers})
        await asyncio.sleep(0.15)                                            # hover: the widget finds links
        for kind in ("mousePressed", "mouseReleased"):                       # one click
            await self.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": button,
                                                         "clickCount": 1, "modifiers": modifiers})

    async def wheel(self, x: float, y: float, delta_y: float) -> None:
        """One wheel turn at (x, y): negative scrolls up."""
        await self.send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": x, "y": y, "deltaX": 0,
                                                     "deltaY": delta_y})     # the wheel

    async def viewport(self, width: int, height: int) -> None:
        """Resize the page's viewport (the window, for the page)."""
        await self.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height,
                                                               "deviceScaleFactor": 1, "mobile": False})

    async def screenshot(self) -> bytes:
        """A PNG of the page as drawn now."""
        result = await self.send("Page.captureScreenshot", {"format": "png"}, timeout=60)  # base64 PNG
        return base64.b64decode(result["data"])                              # the bytes

    async def close_socket(self) -> None:
        """Close this client's socket (the page stays open in Chrome)."""
        if self.ws is not None and not self.ws.closed:                       # once
            await self.ws.close()                                            # our side
        if self.reader:                                                      # the reader ends with the socket
            await asyncio.gather(self.reader, return_exceptions=True)        # reaped


def named_browser() -> "str | None":
    """The executable `ADE_TEST_BROWSER` names, as given; None when it is unset or empty (the Flatpak then)."""
    return os.environ.get(BROWSER_VARIABLE) or None                          # an empty value counts as unset


def sandbox_copy(profile: Path, runtime: "str | None" = None) -> "Path | None":
    """Where the Flatpak really keeps a profile given under `/tmp`: `<runtime>/.flatpak/<app>/tmp/<the rest>`
    (`runtime` is `$XDG_RUNTIME_DIR` when left out). None for a profile outside `/tmp`, which lies where it was
    given, and when there is no runtime folder."""
    runtime = os.environ.get("XDG_RUNTIME_DIR") if runtime is None else runtime  # the person's runtime folder
    tmp, place = Path("/tmp").resolve(), profile.resolve()                   # both as they lie: on a host /tmp is a link
    if not runtime or tmp not in place.parents:                              # not under /tmp, or no runtime folder
        return None                                                          # nothing of ours in the sandbox's tmp
    return Path(runtime, ".flatpak", CHROME[2], "tmp", place.relative_to(tmp))  # the sandbox's own /tmp, on the host


def remove_sandbox_copy(profile: Path, runtime: "str | None" = None) -> None:
    """Remove a profile from the Flatpak's own `/tmp`, then each folder above it that this left empty, up to that
    `/tmp` itself (never the folder itself, never a folder that still holds something). A profile that is not
    there, or that cannot be removed, is passed over: a test never fails on its cleaning."""
    copy = sandbox_copy(profile, runtime)                                    # where it really lies
    if copy is None:                                                         # outside /tmp: the caller's to remove
        return                                                               # nothing to do
    shutil.rmtree(copy, ignore_errors=True)                                  # the profile, whatever is in it
    root = copy.parents[len(profile.resolve().relative_to(Path("/tmp").resolve()).parts) - 1]  # `…/<app>/tmp`
    for folder in copy.parents:                                              # the folders above it, nearest first
        if folder == root:                                                   # the sandbox's /tmp itself
            break                                                            # stays
        try:
            folder.rmdir()                                                   # only when this left it empty
        except OSError:                                                      # still holds something, or gone
            break                                                            # nothing above it is empty either


class Chrome:
    """Headless Chrome (the Flatpak, or the executable `ADE_TEST_BROWSER` names), with its own profile folder and a
    debugging port; closed by `close()`."""

    def __init__(self, profile: Path):
        """Nothing runs until `start()`; the variable is read here, once."""
        self.profile, self.port = profile, free_port()                       # its own profile, a free port
        self.executable = named_browser()                                    # None: the Flatpak
        self.proc: "asyncio.subprocess.Process | None" = None                # the browser's process
        self.http: "aiohttp.ClientSession | None" = None                     # HTTP and sockets
        self.browser: "Target | None" = None                                 # the browser-level target
        self.pages: "list[Target]" = []                                      # pages opened by us
        self.front: "Target | None" = None                                   # the page in front

    @property
    def base(self) -> str:
        """The debugging endpoint."""
        return f"http://127.0.0.1:{self.port}"                               # loopback only

    def command(self) -> "list[str]":
        """The line that starts this Chrome: the program (the Flatpak's three words, or the named executable), the
        same flags for both, the profile, the debugging port, an empty page."""
        program = (self.executable,) if self.executable else CHROME          # the named one, or the Flatpak
        return [*program, *FLAGS, f"--user-data-dir={self.profile}", f"--remote-debugging-port={self.port}",
                "about:blank"]                                               # no flag added for either

    async def start(self, timeout: float = 45.0) -> None:
        """Start Chrome and connect to its browser target."""
        self.profile.mkdir(parents=True, exist_ok=True)                      # its own profile
        self.proc = await asyncio.create_subprocess_exec(                    # headless: no window on the desktop
            *self.command(), stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            start_new_session=True)                                          # its own group, ended whole
        self.http = aiohttp.ClientSession()                                  # one client
        loop = asyncio.get_running_loop()                                    # for the deadline
        end = loop.time() + timeout                                          # bounded
        while True:                                                          # until the endpoint answers
            try:
                async with self.http.get(f"{self.base}/json/version") as response:  # the browser's socket address
                    info = await response.json()                             # as Chrome gives it
                break                                                        # it answers
            except (aiohttp.ClientError, ValueError):                        # not yet
                if loop.time() > end or self.proc.returncode is not None:    # gave up, or Chrome ended
                    raise RuntimeError("headless Chrome did not start") from None
                await asyncio.sleep(0.5)                                     # a pause
        self.browser = Target(self.http, info["webSocketDebuggerUrl"], "browser")  # the browser target
        await self.browser.connect()                                         # connected

    async def new_page(self, url: str, width: int = 1280, height: int = 800) -> Target:
        """Open a new page (a target) on `url`, with a fixed viewport."""
        created = await self.browser.send("Target.createTarget", {"url": "about:blank"})  # an empty page first
        target_id = created["targetId"]                                      # its id
        async with self.http.get(f"{self.base}/json/list") as response:      # its socket address
            listing = await response.json()                                  # every target
        ws_url = next(t["webSocketDebuggerUrl"] for t in listing if t.get("id") == target_id)  # this target's
        page = Target(self.http, ws_url, target_id)                          # the page
        await page.connect()                                                 # connected
        await page.send("Page.enable")                                       # page events
        await page.viewport(width, height)                                   # its size before it loads
        await page.send("Page.addScriptToEvaluateOnNewDocument", {           # what the page asks for is kept whole:
            "source": "performance.setResourceTimingBufferSize(5000)"})      # Chrome keeps 250, fewer than its files
        await page.send("Page.navigate", {"url": url})                       # the address under test
        self.pages.append(page)                                              # closed with Chrome
        self.front = page                                                    # a new page opens in front
        return page                                                          # ready to be driven

    async def close_page(self, page: Target) -> None:
        """Close one page."""
        await page.close_socket()                                            # our side
        await self.browser.send("Target.closeTarget", {"targetId": page.id})  # Chrome's side
        if page in self.pages:                                               # ours
            self.pages.remove(page)                                          # forgotten
        if self.front is page:                                               # it was in front
            self.front = None                                                # nothing known in front

    async def _end_process(self) -> None:
        """Wait for the browser's process; then TERM, then KILL, to its whole group if it is still there. The third
        system knows neither a group nor a KILL: there the process itself is ended."""
        for name in ("", "SIGTERM", "SIGKILL"):                              # wait, then TERM, then KILL
            if name and self.proc.returncode is None:                        # still there
                try:
                    if hasattr(os, "killpg"):                                # the first two systems
                        os.killpg(self.proc.pid, getattr(signal, name))      # its whole group
                    else:                                                    # the third
                        self.proc.kill()                                     # it alone
                except ProcessLookupError:                                   # gone
                    pass                                                     # nothing to do
            try:
                await asyncio.wait_for(self.proc.wait(), 10)                 # reaped
                return                                                       # enough
            except TimeoutError:                                             # not yet
                continue                                                     # the next signal

    async def close(self) -> None:
        """Shut this Chrome down: our sockets, `Browser.close`, the client, then the process; then, for the Flatpak,
        remove its profile from the Flatpak's own `/tmp`, where it would stay in memory until the next login."""
        for page in list(self.pages):                                        # our sockets first
            await page.close_socket()                                        # closed
        if self.browser is not None:                                         # the clean way
            try:
                await self.browser.send("Browser.close", timeout=10)         # asks Chrome to end
            except (RuntimeError, ConnectionError, TimeoutError):            # it may close before answering
                pass                                                         # nothing to do
            await self.browser.close_socket()                                # our side
        if self.http is not None:                                            # the client
            await self.http.close()                                          # closed
        if self.proc is not None:                                            # the browser's process
            await self._end_process()                                        # reaped
        if self.executable is None:                                          # the Flatpak: the profile lies elsewhere
            remove_sandbox_copy(self.profile)                                # its profile, where the Flatpak kept it
