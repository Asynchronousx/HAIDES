"""The endpoint for outside callers: `POST /control`, `Authorization: Bearer <token>`, body
`{command, args, caller, pid}`, answer `{ok, result}` or `{ok: false, error}`. Token check, then the table.
"""
from __future__ import annotations

from typing import Awaitable, Callable                                       # a request handler

from aiohttp import web                                                      # the request and its answer

from ade.adapters.env import CALLER_VARIABLE                                 # Claude Code's own
from ade.api.access import Access, check_control_request                     # the token
from ade.model.command import refused                                        # a refusal's answer
from ade.usecases.commands.table import Table                                # the same table the page uses
from ade.usecases.who_calls import WhoCalls                                  # a session, or the person's own program

ROUTE = "/control"                                                           # outside `/<secret>/`: it has its own check
_MALFORMED = "a command is {command, args, caller} as JSON"                  # what a malformed request is told
_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}   # as every answer of the page


def handler(access: Access, table: Table, who: WhoCalls) -> Callable[[web.Request], Awaitable[web.Response]]:
    """The route's handler: `api.access.check_control_request`, then `table.call(command, args, caller)` with
    the caller record that `WhoCalls` makes. The answer is the table's, unchanged."""
    async def control(request: web.Request) -> web.Response:
        """One outside command: refused before the table, malformed, or the table's answer as it is."""
        refusal = check_control_request(access, request.host, request.headers.get("Origin"),
                                        request.headers.get("Authorization"))  # host, origin, token
        if refusal is not None:                                              # not a caller this endpoint answers
            asked = {"WWW-Authenticate": "Bearer"} if refusal.status == 401 else {}  # the scheme it takes
            return web.json_response(refused(refusal.reason), status=refusal.status, headers={**_HEADERS, **asked})
        body = await _body(request)                                          # `{command, args, caller}`, checked
        if body is None:                                                     # another shape, or not JSON
            return web.json_response(refused(_MALFORMED), status=400, headers=_HEADERS)  # said plainly
        command, args, ids, pid = body                                       # its parts
        answer = await table.call(command, args, await who.caller(ids, pid))  # the one table, as the page's
        return web.json_response(answer, headers=_HEADERS)                   # unchanged
    return control                                                           # the route's handler


async def _body(request: web.Request) -> tuple[str, dict, dict[str, str], int | None] | None:
    """The request's `(command, args, caller, pid)`: JSON only, `command` a string, `args` an object (left out: none),
    `caller` null, or the variables that say which session calls, each with its value (a text alone, as an older client
    sends it, is Claude Code's), `pid` the caller's process, or left out; None for anything else."""
    if request.content_type != "application/json":                           # a form, text, nothing
        return None                                                          # malformed
    try:
        body = await request.json()                                          # parsed
    except ValueError:                                                       # not JSON after all
        return None                                                          # malformed
    if not isinstance(body, dict):                                           # a list, a number
        return None                                                          # malformed
    command, args, caller = body.get("command"), body.get("args"), body.get("caller")  # the keys
    pid = body.get("pid") if type(body.get("pid")) is int else None          # anything else says nothing
    args = {} if args is None else args                                      # no arguments
    caller = {CALLER_VARIABLE: caller} if isinstance(caller, str) and caller else caller or {}  # one form
    if not isinstance(command, str) or not isinstance(args, dict) or not isinstance(caller, dict) \
            or not all(isinstance(value, str) for value in caller.values()):
        return None                                                          # a part of another type
    return command, args, caller, pid                                        # for the table
