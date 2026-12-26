"""The terminal socket: one per open page. Its own file so that the guard can pin the ONE call
site of `Terminal.send_input`.

Frames. Page → backend, binary: the widget's bytes, handed to `Terminal.send_input(page, data)` and nowhere else.
Page → backend, text (JSON, never the pty): `{type: resize, cols, rows}` → `Terminal.resize`; the three reports
`{type: input, value}`, `{type: visible, value}`, `{type: on_screen, value}` → `Terminal.report`; `{type: ack, n}`
(the widget cleared for the pty numbered n) → `Terminal.acknowledge`. Backend → page, binary: the pty's output.
Backend → page, text: `reset` (numbered), `owner`, `size` (`model.state.FRAME_*`).
"""
from __future__ import annotations

import asyncio                                                               # one sender per socket
import json                                                                  # text frames
from typing import Awaitable, Callable, Mapping                              # a request handler; a frame

from aiohttp import WSCloseCode, WSMsgType, web                              # the socket

from ade.api import socket_log                                               # each close, said
from ade.model.state import (REPORT_ACK, REPORT_CUT, REPORT_FRONT, REPORT_INPUT,  # the page's text frames
                             REPORT_ON_SCREEN, REPORT_RESIZE, REPORT_VISIBLE)
from ade.usecases.apart import Apart                                         # the sessions in windows of their own
from ade.usecases.terminal import Terminal                                   # the pane

ROUTE = "term"                                                               # under `/<secret>/`, perhaps `?of=<id>`
MAX_MESSAGE = 1 << 20                                                        # bytes per frame
MAX_QUEUED = 8 << 20                                                         # bytes waiting for a page before it is closed
CLOSE_TIMEOUT_S = 2.0                                                        # a close the page does not take or answer
SOCKETS: "web.AppKey[dict]" = web.AppKey("sockets", dict)                    # every open socket → its connection
APART: "web.AppKey[Apart]" = web.AppKey("apart", Apart)                      # sessions in windows of their own
REPORTS = (REPORT_INPUT, REPORT_VISIBLE, REPORT_ON_SCREEN, REPORT_FRONT, REPORT_CUT)  # the reports a page sends


async def _close_bounded(ws: web.WebSocketResponse, transport: "asyncio.Transport | None", code: int,
                         message: bytes) -> None:
    """Close one page's socket with `code`, within `CLOSE_TIMEOUT_S`. A page that does not take the close by then
    (its connection write-blocked: a tab that reads nothing) has its connection dropped, so that neither its
    handler nor the backend's end waits for it."""
    try:
        await asyncio.wait_for(ws.close(code=code, message=message), CLOSE_TIMEOUT_S)  # the close, bounded
    except asyncio.TimeoutError:                                             # not taken: the drain never came
        if transport is not None:                                            # the connection, if it is still there
            transport.abort()                                                # dropped: its unsent bytes with it


async def close_all(app: web.Application) -> None:
    """The backend ends (`on_shutdown`): every page's sockets are closed with 1001, «going away», all at once and
    each within `CLOSE_TIMEOUT_S`, so that no handler keeps the end waiting and every page that reads says its
    backend is gone."""
    await asyncio.gather(*(_close_bounded(ws, transport, WSCloseCode.GOING_AWAY, b"the backend is ending")
                           for ws, transport in list(app[SOCKETS].items())))  # state and terminal sockets alike


class PageSocket:
    """One page's socket as the terminal sees it (`usecases.terminal_types.PageSink`): every frame queued in order and
    sent by one task, so that a `reset` is never overtaken by the bytes that follow it. A page that stops taking
    frames (a frozen tab) is closed with 1013 once `MAX_QUEUED` bytes wait, rather than queued for ever,
    its connection dropped if it does not take the close; the page says its socket closed."""

    def __init__(self, ws: web.WebSocketResponse, transport: "asyncio.Transport | None"):
        """Nothing queued; `transport` is the page's connection, dropped when a close is not taken."""
        self._ws, self._transport, self._queue = ws, transport, asyncio.Queue()  # the socket; its connection; frames
        self._queued, self._over = 0, False                                  # bytes waiting; closed for falling behind

    def output(self, data: bytes) -> None:
        """Bytes the pty wrote: one binary frame."""
        self._put(True, bytes(data))                                         # in order with the text frames

    def frame(self, message: Mapping[str, object]) -> None:
        """One text frame of the backend."""
        self._put(False, json.dumps(dict(message)))                          # `reset`, `owner`, `size`

    async def send(self) -> None:
        """Send each queued frame as it comes, until the socket closes or this task is cancelled."""
        while not self._ws.closed:                                           # a closed socket takes nothing
            binary, payload = await self._queue.get()                        # the next frame
            try:
                await (self._ws.send_bytes(payload) if binary else self._ws.send_str(payload))  # as it came
            except ConnectionError:                                          # the page went away mid-send
                return                                                       # the reader's end closes the rest
            self._queued -= len(payload)                                     # sent

    def _put(self, binary: bool, payload: "bytes | str") -> None:
        """Queue one frame, or close a page that fell too far behind."""
        if self._over:                                                       # closed already
            return                                                           # nothing more is queued
        self._queued += len(payload)                                         # what waits now
        if self._queued > MAX_QUEUED:                                        # a page that takes nothing
            self._over = True                                                # once
            asyncio.ensure_future(_close_bounded(self._ws, self._transport, WSCloseCode.TRY_AGAIN_LATER,
                                                 b"the page fell behind"))   # bounded: a frozen tab takes nothing
            return                                                           # its reader ends, then `leave`
        self._queue.put_nowait((binary, payload))                            # in order


def _text_frame(terminal: Terminal, page: int, text: str) -> None:
    """A page's text frame: a resize or one of the three reports; anything else is dropped. Never the pty."""
    try:
        frame = json.loads(text)                                             # JSON, or nothing
    except ValueError:                                                       # not JSON: typed text has no place here
        return                                                               # dropped
    if not isinstance(frame, dict):                                          # a list, a string, a number
        return                                                               # dropped
    kind = frame.get("type")                                                 # what it says it is
    if kind == REPORT_RESIZE:                                                # the widget's grid
        cols, rows = frame.get("cols"), frame.get("rows")                    # two whole numbers, checked there
        if isinstance(cols, int) and isinstance(rows, int):                  # anything else is no size
            terminal.resize(page, cols, rows)                                # the owner's is taken
    elif kind in REPORTS and isinstance(frame.get("value"), bool):           # a report with a yes or a no
        terminal.report(page, kind, frame["value"])                          # changes nothing but what it reports
    elif kind == REPORT_ACK and isinstance(frame.get("n"), int) and not isinstance(frame.get("n"), bool):  # a number
        terminal.acknowledge(page, frame["n"])                               # its bytes are for that pty from now on


def key_of(request: web.Request) -> str | None:
    """The key of the session whose own window asks (`?of=<id>`), or None: there is no such window now."""
    apart = request.app.get(APART)                                           # stored by the launcher
    return None if apart is None else apart.key_of(request.query["of"])      # as it is now


def _pane(request: web.Request, main: Terminal) -> Terminal:
    """The pane this socket is of: the main one, or, with `?of=<id>`, that window's alone. 404, before the handshake,
    where its session is not out: its page never falls back on the main pane."""
    if "of" not in request.query:                                            # the main window's page
        return main                                                          # as ever
    key = key_of(request)                                                    # the session there now
    if key is None:                                                          # it came back, or was never out
        raise web.HTTPNotFound()                                             # no socket
    return request.app[APART].pane(key)                                      # its own


def handler(terminal: Terminal) -> Callable[[web.Request], Awaitable[web.WebSocketResponse]]:
    """The route's handler: on connect `terminal.join(sink)`; a binary frame → `terminal.send_input(page, data)`
    (the one call site); a text frame → `terminal.resize` or `terminal.report`, and anything else in a text
    frame is dropped; on close `terminal.leave(page)`. A text frame never reaches the pty. `terminal` is the
    main pane; a page of a session's own window gets that window's for the whole life of its socket (`_pane`)."""
    async def term(request: web.Request) -> web.WebSocketResponse:
        """One page's terminal socket, from its handshake to its close."""
        pane = _pane(request, terminal)                                      # whose, once and for all
        ws = web.WebSocketResponse(max_msg_size=MAX_MESSAGE, timeout=CLOSE_TIMEOUT_S)  # bounded frames and close
        await ws.prepare(request)                                            # the handshake, after the guard
        sink = PageSocket(ws, request.transport)                             # what the terminal writes to
        request.app[SOCKETS][ws] = request.transport                         # closed by the backend's end
        sender = asyncio.get_running_loop().create_task(sink.send())         # one sender per page
        page = pane.join(sink)                                           # it gets the output from now on
        try:
            async for message in ws:                                         # until the page closes it
                if message.type == WSMsgType.BINARY:                         # the widget's bytes
                    pane.send_input(page, message.data)                  # THE call site: dropped unless the owner's
                elif message.type == WSMsgType.TEXT:                         # a resize or a report
                    _text_frame(pane, page, message.data)                # never the pty
        finally:
            sender.cancel()                                                  # nothing more is sent
            request.app[SOCKETS].pop(ws, None)                               # closed
            socket_log.closed(request, ws)                                   # said, with its code
            await asyncio.shield(asyncio.ensure_future(pane.leave(page)))  # to its end, even when cancelled
        return ws                                                            # closed
    return term                                                              # registered by `api.server.build_app`
