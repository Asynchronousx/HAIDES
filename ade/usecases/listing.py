"""One row read again from its source, now: what the attach rule asks before it attaches by passing over a row,
before `keys` redoes an attach, and before a click wakes a row. Only the source the row belongs to is asked. Split
from `usecases/terminal`, which was at its budget.
"""
from __future__ import annotations

from ade.adapters.source_port import SessionSource                           # who lists it
from ade.model.command_line import CliError                                  # a list that failed
from ade.model.session import Row                                            # a session
from ade.model.source import full_row, own_row                               # its key, here and there


async def listed_row(source: SessionSource, row: Row) -> tuple[Row | None, bool]:
    """`row` as its source lists it now, whether its process runs or not (its `cwd` as listed now), else None when it
    is gone from the list; and whether the list could be read at all. A click's wake needs the listed row even when
    it does not run (attaching restarts it: the person asked). An entry of an unknown shape is not this row's
    business: the poll says it."""
    try:
        read = await source.read_rows()                                      # every session of that source, now
    except CliError:                                                         # failed or misshapen
        return None, False                                                   # not attached on a guess
    now = next((r for r in read.rows if r.key == own_row(row).key), None)    # as listed, running or not; or gone
    return None if now is None else full_row(source.source.id, now), True    # under the key it has here


async def fresh_row(source: SessionSource, row: Row) -> tuple[Row | None, bool]:
    """`row` as its source lists it now when its process lives (its `cwd` as listed now), else None; and whether the
    list could be read at all. A row gone from the list, or listed with no process, is None: attaching to it would
    restart it."""
    now, readable = await listed_row(source, row)                            # as listed, running or not
    return (now if now is not None and now.kind == "background" and now.pid is not None else None), readable
