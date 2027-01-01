"""The page's HTTP and WebSocket endpoints, every one behind the access checks of `api/access`.

The one-time code, the page, its assets, the `command` route and the state socket; the terminal socket
(`api/term_socket`); the control endpoint (`api/control`), which has its own check and which the guard hands
exactly `POST /control`.

Addresses, all under `/<secret>/`: `` the page; `<sheet>.css` (every style sheet directly in `web/` at
start), `js/<module>`, `vendor/<file>` its assets; `layer/<file>` an installed layer's own page files (`LAYER_FILES`,
filled once at start by `usecases.layer_seam`, after the routes are made: none while no layer is installed);
`POST command` with `{name, args}`, answered by the table; `state`, a WebSocket that pushes `{type: state, state}`
at once and at every change. `/<one-time code>` redirects there once. Outside it, `POST /control` alone, the
outside callers' route, behind its own check (`api.access.check_control_request`). Anything else is 404.

Before any of it, on every route, the guard asks whether the connection's client end belongs to this backend's own
account (`add_account_check`, `adapters.peer`, `api.access.same_account`): another account, one the kernel's TCP
tables do not show, or a client gone before the answer, is answered 403 with nothing said of why, a code it offers is
not spent, and its connection ends there.
"""
from __future__ import annotations

import asyncio                                                               # one sender per state socket
import json                                                                  # frames and bodies
import weakref                                                               # one verdict per connection, gone with it
from dataclasses import dataclass, field                                     # what the account check keeps
from pathlib import Path                                                     # the page's files
from typing import Awaitable, Callable                                       # a request handler

from aiohttp import web                                                      # HTTP, WebSocket, static files

from ade.adapters.clock import Clock                                         # the instant a code is redeemed at
from ade.adapters.log import Log                                             # a refusal's cause, said once
from ade.adapters.peer import Owner, PeerReader                              # who owns a connection's client end
from ade.api import control, shell_socket, socket_log, term_socket           # the control route; the two sockets
from ade.api.access import (CLIENT_REFUSED, NOT_FOUND, REFERRER_POLICY, Access, check_page_request,  # who may ask
                            redeem_code, same_account)                       # the code; the account rule
from ade.model.apart import page_refusal                                     # what a session's own window may ask
from ade.model.command import refused                                        # a malformed request's answer
from ade.model.state import FRAME_STATE                                      # the state frame's type
from ade.usecases.apart import NOT_OUT, Apart                                # the sessions in windows of their own
from ade.usecases.commands.table import PAGE_CALLER, Table                   # the command table
from ade.usecases.shell import Shells                                        # the person's own shells
from ade.usecases.shell_tab import TabShells                                 # the Shell tab's shells
from ade.usecases.who_calls import WhoCalls                                  # the control route's callers
from ade.usecases.terminal import Terminal                                   # the pane
from ade.usecases.view import ViewHub                                        # the pushed tree

WEB_DIR = Path(__file__).resolve().parent.parent / "web"                     # the page, shipped with the package
COMMAND_ROUTE, STATE_ROUTE = "command", "state"                              # under `/<secret>/`
ANSWERED_AT = "X-Answered-At"                                                # a command's answer: the tree of that moment
CONTENT_TYPES = {".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css"}  # what an asset may be
ASSET_FOLDERS = ("js", "vendor")                                             # the page's modules; the pinned widget
SHEET_NAME = r"[^/]+\.css"                                                   # a root sheet's address: never another route's
LAYER_FOLDER = "layer"                                                       # the one prefix of a layer's page files
LAYER_FILES: "web.AppKey[dict]" = web.AppKey("layer_files", dict)            # name → file, filled by the seam at start
MAX_BODY, MAX_MESSAGE = 1 << 20, 1 << 20                                     # bytes per request body, per socket frame
_SAID_MOST = 8                                                               # refusals logged in a backend's life
Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]             # a route's handler


@dataclass
class _AccountCheck:
    """What the guard asks each connection's account with: the reader of the TCP tables, the log, the verdict of
    each connection (keyed by its transport object, never by an address or a port, and gone with it), and the
    causes of refusal already logged, each with the tables' own words."""
    reader: PeerReader                                                       # the kernel's tables
    log: Log                                                                 # where a refusal's cause is said
    verdicts: weakref.WeakKeyDictionary = field(default_factory=weakref.WeakKeyDictionary)  # transport → served
    said: set[tuple[str, str | None]] = field(default_factory=set)           # each logged once a backend life


ACCOUNT_CHECK: "web.AppKey[_AccountCheck]" = web.AppKey("account_check", _AccountCheck)  # stored by `add_account_check`


async def _owner(reader: PeerReader, transport) -> Owner:
    """Who owns the connection's client end: its `peername` as the line's local end, its `sockname` (the server's)
    as the remote end; one more read when no owner shows, since a line may appear a moment late."""
    client, server = transport.get_extra_info("peername"), transport.get_extra_info("sockname")  # both ends
    if not (isinstance(client, tuple) and isinstance(server, tuple)):        # not a TCP connection, or one gone
        return Owner()                                                       # no line can show it
    owner = await reader.owner(client[0], client[1], server[0], server[1])   # the four values, exactly
    if owner.uid is None:                                                    # unreadable, or not listed yet
        owner = await reader.owner(client[0], client[1], server[0], server[1])  # one more read
    return owner                                                             # an account, or none


async def _same_account(request: web.Request) -> bool:
    """True when the request's connection comes from this backend's own account, asked once per connection; False
    when the check was never stored, the client is gone or went before the answer, or the tables show another account
    or none. The first refusal of each cause is logged: a machine whose tables cannot be read says why."""
    check, transport = request.app.get(ACCOUNT_CHECK), request.transport     # stored at build; the connection
    if check is None or transport is None:                                   # never stored; the client already gone
        return False                                                         # refused: no check, no service
    if transport not in check.verdicts:                                      # this connection's first request
        owner = await _owner(check.reader, transport)                        # the tables, read off the loop
        stands = _stands(transport)                                          # else that owner may be another client's
        served = stands and same_account(owner.uid, check.reader.own())      # the rule: this account, no other
        check.verdicts[transport] = served                                   # kept for the connection's next requests
        if stands and not served:                                            # refused, and somebody is there
            _said_once(check, owner)                                         # its cause, once
    return check.verdicts[transport]                                         # this connection's verdict


def _stands(transport) -> bool:
    """Whether the connection still has its client, after the time its owner was asked for. While it has, no other
    client can hold the same four values, so the end that was found is this one's; once it has not, the port is free for
    a client of any account. The system is asked: the loop does not see an end behind a body that nobody reads yet."""
    end = transport.get_extra_info("socket")                                 # the server's end
    try:
        return end is not None and bool(end.getpeername())                   # its client's address
    except OSError:                                                          # none: reset, or closed on this side
        return False                                                         # it went


def _said_once(check: _AccountCheck, owner: Owner) -> None:
    """Log why a connection was refused (another account, tables that cannot be read, no line), with the tables' own
    error when there is one: each once in the backend's life, `_SAID_MOST` in all; never an address, a port or a uid."""
    cause = "another account" if owner.uid is not None else "tables unreadable" if owner.error else "not listed"
    said = (cause, owner.error)                                              # another error is another line
    if said in check.said or len(check.said) >= _SAID_MOST:                  # said already, or enough was
        return                                                               # once is enough
    check.said.add(said)                                                     # from now on, never again
    check.log.event("server.account_refused", reason=cause, **({"error": owner.error} if owner.error else {}))


def _guard(access: Access, clock: Clock, control_route: bool = False):
    """The middleware every request passes: the connection's account first (`add_account_check`), then host,
    origin and the secret; or the one-time code, once. With `control_route`, exactly `POST /control` goes to its
    handler, whose own check is then that route's only other gate."""
    @web.middleware
    async def guard(request: web.Request, handler: Handler) -> web.StreamResponse:
        """Refuse, redirect a fresh code to the page, or serve; every answer forbids the Referer and caching."""
        other_account = not await _same_account(request)                     # before anything else: nothing spent
        refusal = check_page_request(access, request.host, request.headers.get("Origin"), request.path)  # host, origin
        is_code = refusal is NOT_FOUND and request.path.count("/") == 1      # `/<x>`: host and origin already passed
        is_control = control_route and request.method == "POST" and request.path == control.ROUTE  # nothing else
        try:
            if other_account:                                                # another account, or none shown
                response = web.Response(status=CLIENT_REFUSED.status, text=CLIENT_REFUSED.reason)  # 403, never why
                response.force_close()                                       # who asks again is asked about anew
            elif is_control:                                                 # an outside caller's one route
                response = await handler(request)                            # its own check first (host, origin, token)
            elif is_code and redeem_code(access, request.path[1:], clock.monotonic()):  # the browser's first request
                response = web.Response(status=302, headers={"Location": f"/{access.secret}/"})  # traded once
            elif refusal is not None:                                        # a foreign host or origin, or no secret
                response = web.Response(status=refusal.status, text=refusal.reason)  # 403 or 404
            else:                                                            # under the secret
                response = await handler(request)                            # the route
        except web.HTTPException as error:                                   # the router's own 404 or 405
            error.headers["Referrer-Policy"] = REFERRER_POLICY               # the same headers on every answer
            error.headers["Cache-Control"] = "no-store"                      # nothing kept by the browser
            raise                                                            # answered by aiohttp
        if not response.prepared:                                            # a socket has sent its headers already
            response.headers["Referrer-Policy"] = REFERRER_POLICY            # the secret never leaves in a Referer
            response.headers["Cache-Control"] = "no-store"                   # nothing kept by the browser
        return response                                                      # the answer
    return guard                                                             # installed first, always


def _assets(web_dir: Path) -> dict[str, tuple[Path, str]]:
    """The fixed list of files the page may ask for: address under the secret → (file, content type). The style
    sheets are every `*.css` directly in `web_dir` when the list is made, each under its own name."""
    found = {path.name: (path, CONTENT_TYPES[".css"])                        # a root sheet, by its name
             for path in sorted(web_dir.glob("*.css")) if path.is_file()}    # the sheets that are there at start
    for folder in ASSET_FOLDERS:                                             # js/ and vendor/
        for path in sorted((web_dir / folder).glob("*")):                    # the files that are there at start
            if path.suffix in CONTENT_TYPES:                                 # modules and style sheets only
                found[f"{folder}/{path.name}"] = (path, CONTENT_TYPES[path.suffix])  # served under its own name
    return found                                                             # nothing outside this list is served


def _page(web_dir: Path) -> Handler:
    """The page itself."""
    async def page(_request: web.Request) -> web.StreamResponse:
        """`index.html`, the page's shell."""
        return web.FileResponse(web_dir / "index.html", headers={"Content-Type": "text/html; charset=utf-8"})
    return page                                                              # the route's handler


def _asset(assets: dict[str, tuple[Path, str]], layer: dict[str, Path]) -> Handler:
    """A style sheet or a module, from the fixed list; under `layer/`, from an installed layer's (`layer`)."""
    async def asset(request: web.Request) -> web.StreamResponse:
        """The file whose address was asked, or 404; a path cannot leave the list."""
        folder, name = request.match_info.get("folder"), request.match_info["name"]  # `js`, `main.js`
        key = "/".join(part for part in (folder, name) if part)              # as the fixed list names it
        if key in assets:                                                    # a file of the page: always its own
            path, content_type = assets[key]                                 # the file and what it is
        elif folder == LAYER_FOLDER and name in layer:                       # a layer's, never in the page's place
            path = layer[name]                                               # listed at the layer's install
            content_type = CONTENT_TYPES[Path(name).suffix]                  # by its name, as the page's of that kind
        else:                                                                # not a file of the page
            raise web.HTTPNotFound()                                         # 404
        return web.FileResponse(path, headers={"Content-Type": content_type})  # with an explicit type: modules need it
    return asset                                                             # the route's handler


def _command(table: Table, hub: ViewHub) -> Handler:
    """`POST command`: the one place a command of the page arrives."""
    async def command(request: web.Request) -> web.StreamResponse:
        """`{name, args}` as JSON → `table.call(name, args, PAGE_CALLER)` → its answer as JSON. With
        `?of=<id>`, from a session's own window: refused in words unless it speaks of that session (`page_refusal`). The
        answer and the push of what the command did reach the page by two ways, either of them first: the header
        `ANSWERED_AT` is the number of the tree the answer was given at, as the state socket's frame has it (`n`)."""
        try:
            body = await request.json() if request.content_type == "application/json" else None  # JSON only
        except ValueError:                                                   # not JSON after all
            body = None                                                      # refused below
        name, args = (body.get("name"), body.get("args", {})) if isinstance(body, dict) else (None, None)  # the two keys
        if not isinstance(name, str) or not isinstance(args, dict):          # a malformed request
            return web.json_response(refused("a command is {name, args} as JSON"), status=400)  # said plainly
        if "of" in request.query:                                            # a session's own window
            key = term_socket.key_of(request)                                # the session there now
            why = NOT_OUT if key is None else page_refusal(name, args, key)  # its few, of that session
            if why is not None:                                              # nothing reaches another one
                return web.json_response(refused(why))                       # said
        answer = await table.call(name, args, PAGE_CALLER)                   # the table's answer, unchanged
        await asyncio.sleep(0)                                               # a task it began, a wake, says so first
        return web.json_response(answer, headers={ANSWERED_AT: str(hub.pushed)})  # and the tree of that moment
    return command                                                           # the route's handler


async def _send_states(ws: web.WebSocketResponse, queue: asyncio.Queue, hub: ViewHub) -> None:
    """Send each pushed tree as one text frame with its number; when several wait, only the newest is sent (each is
    whole)."""
    while True:                                                              # until cancelled with the socket
        state = await queue.get()                                            # the next tree
        while not queue.empty():                                             # newer ones arrived meanwhile
            state = queue.get_nowait()                                       # the newest replaces it
        await ws.send_str(json.dumps({"type": FRAME_STATE, "state": state, "n": hub.pushed}))  # the newest: its number


def _state_socket(hub: ViewHub) -> Handler:
    """`state`: the socket every page draws from."""
    async def state_socket(request: web.Request) -> web.StreamResponse:
        """Subscribe the page to the hub (it gets the tree at once), send until it closes, then unsubscribe."""
        ws = web.WebSocketResponse(max_msg_size=MAX_MESSAGE, timeout=term_socket.CLOSE_TIMEOUT_S)  # bounded
        await ws.prepare(request)                                            # the handshake, after the guard
        request.app[term_socket.SOCKETS][ws] = request.transport             # closed by the backend's end
        queue: asyncio.Queue = asyncio.Queue()                               # trees waiting to be sent
        page = hub.subscribe(queue.put_nowait)                               # the tree at once, then every change
        sender = asyncio.get_running_loop().create_task(_send_states(ws, queue, hub))  # one sender per page
        try:
            async for _message in ws:                                        # the page sends nothing here:
                pass                                                         # whatever arrives is dropped
        finally:
            hub.unsubscribe(page)                                            # no longer pushed to
            sender.cancel()                                                  # its sender ends with it
            request.app[term_socket.SOCKETS].pop(ws, None)                   # closed
            socket_log.closed(request, ws)                                   # said, with its code
        return ws                                                            # closed
    return state_socket                                                      # the route's handler


def build_app(access: Access, table: Table, hub: ViewHub, terminal: Terminal, clock: Clock,
              web_dir: Path = WEB_DIR, who: WhoCalls | None = None) -> web.Application:
    """The application: the guard first, then the routes, all under `/<secret>/`: the page, its assets, its
    commands, its state socket and its terminal socket (`api.term_socket`). With `who`, also `POST /control`
    (`api.control.handler`), the one route outside the secret."""
    guard = _guard(access, clock, control_route=who is not None)        # the route only when it is served
    app = web.Application(middlewares=[guard], client_max_size=MAX_BODY)     # the guard runs first
    app[term_socket.SOCKETS] = {}                                            # every open socket
    app[LAYER_FILES] = {}                                                    # a layer's page files: none until the seam
    app.on_shutdown.append(term_socket.close_all)                            # closed when the backend ends
    base, asset = f"/{access.secret}", _asset(_assets(web_dir), app[LAYER_FILES])  # the prefix; the fixed lists
    app.router.add_get(f"{base}/", _page(web_dir))                           # the page
    app.router.add_get(f"{base}/{{name:{SHEET_NAME}}}", asset)               # its style sheets, each by name
    app.router.add_get(f"{base}/{{folder}}/{{name}}", asset)                 # its modules and the widget
    app.router.add_post(f"{base}/{COMMAND_ROUTE}", _command(table, hub))     # its commands
    app.router.add_get(f"{base}/{STATE_ROUTE}", _state_socket(hub))          # its state socket
    app.router.add_get(f"{base}/{term_socket.ROUTE}", term_socket.handler(terminal))  # its terminal socket
    if who is not None:                                                      # outside callers
        app.router.add_post(control.ROUTE, control.handler(access, table, who))  # its own check, then the table
    return app                                                               # served by the launcher


def add_shell_socket(app: web.Application, access: Access, shells: Shells) -> None:
    """Add the shell socket (`api.shell_socket`) under the secret's path, behind the same guard as every
    route of `build_app` (its middleware), closed at the backend's end with the others (`term_socket.SOCKETS`). An added
    function, called by the launcher, so that `build_app`'s frozen signature stays."""
    app.router.add_get(f"/{access.secret}/{shell_socket.ROUTE}", shell_socket.handler(shells))  # its route


def add_shell_tab_socket(app: web.Application, access: Access, tabs: TabShells) -> None:
    """Add the Shell tab's socket (`api.shell_socket.tab_handler`) under the secret's path, behind the same guard,
    closed at the backend's end with the others: as `add_shell_socket` adds the drawer's, called by the launcher."""
    app.router.add_get(f"/{access.secret}/{shell_socket.TAB_ROUTE}", shell_socket.tab_handler(tabs))  # its route


def add_own_windows(app: web.Application, apart: Apart) -> None:
    """Serve the pages of sessions in windows of their own (`usecases/apart`): from then on the terminal socket and the
    commands take `?of=<id>`. An added function, so that `build_app`'s frozen signature stays."""
    app[term_socket.APART] = apart                                           # asked at each request


def add_account_check(app: web.Application, peer: PeerReader, log: Log) -> None:
    """Store the reader of the TCP tables (`adapters.peer`) and the log on the app: from then on the guard asks, once
    per connection and before anything else, whether its client end is this backend's own account, and logs the
    first refusal of each cause. Until it is called the guard refuses every request. An added function, called by
    the launcher after `build_app` (and by a check's rig that builds the app again), so that `build_app`'s frozen
    signature stays."""
    app[ACCOUNT_CHECK] = _AccountCheck(peer, log)                            # read by the guard at each request
