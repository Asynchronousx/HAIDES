"""What a read of the list that failed or changed shape is pushed as (`rows_problem`: said, never a silent empty
state). Split from `usecases/sessions` (that module stays under its budget); the bound on
what a problem shows of the raw output is the caller's (`Sessions`' `RAW_MAX_CHARS`).
"""
from __future__ import annotations

import json                                                                  # a misshapen entry, shown raw
from typing import Sequence                                                  # the misshapen entries

from ade.model.command_line import CliError, ListShapeError                  # a list that failed or changed shape
from ade.model.row import EntryShapeError                                    # an entry of another shape
from ade.model.state import Problem                                          # what the page receives


def list_problem(error: CliError, bound: int) -> Problem:
    """A list that failed (`list`) or printed something else than an array of entries (`shape`), with the last `bound`
    characters of its output."""
    raw = "\n".join(part for part in (error.result.stdout, error.result.stderr) if part)  # both streams, as printed
    kind = "shape" if isinstance(error, ListShapeError) else "list"          # which of the two
    return Problem(kind=kind, message=str(error), raw=raw[-bound:] or None)  # the end, where errors are


def shape_problem(errors: Sequence[EntryShapeError], total: int, bound: int) -> Problem:
    """Entries that no longer have the documented shape: how many, the first one's reason and the entry itself (its
    first `bound` characters)."""
    first = errors[0]                                                        # the one shown raw
    raw = json.dumps(first.raw, ensure_ascii=False, default=str)             # the entry as Claude Code wrote it
    return Problem(kind="shape", message=f"{len(errors)} of {total} entries could not be read: {first.reason}",
                   raw=raw[:bound])                                          # bounded
