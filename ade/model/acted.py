"""How an act on a session ended: a start, a delete, and what a CLI's line printed; and the folder of a start as it was
given. Pure. The acts are `usecases/lifecycle`'s."""
from __future__ import annotations

from dataclasses import dataclass                                            # the two outcomes

from ade.model.command_line import CliResult                                 # a line's result
from ade.model.hostile_path import barred                                    # what never reaches the disk
from ade.model.path_form import LINUX, inner, is_absolute                    # a path's written forms
from ade.model.row import Row                                                # a session
from ade.model.state import TrustOffer                                       # a resume refused for its folder


@dataclass(frozen=True)
class Started:
    """How a start ended."""
    row: Row | None                                                          # the one new session; None otherwise
    several: tuple[Row, ...] = ()                                            # several new entries: none is selected
    error: str | None = None                                                 # the launch's own text, as written («not started»)
    selected: bool = False                                                   # the new session was selected and attached
    note: str | None = None                                                  # why it was not selected (a caller's start)
    trust: TrustOffer | None = None                                          # a resume refused for its folder: the act


@dataclass(frozen=True)
class Deleted:
    """How a delete ended."""
    deleted: bool                                                            # False: still in the list, so it was refused
    message: str                                                             # the CLI's message, as written


def folder_path(cwd: str, host: str = LINUX) -> str:
    """A start's folder as given (in the inner form of `host`'s paths), when it is absolute; a relative one is refused:
    the backend has no folder of its own a person would mean. Never normalised lexically (`link/..` is not the link's
    parent): the folder is resolved on disk by `Lifecycle`."""
    folder = inner(cwd, host)                                                # in the one form of a path
    if not is_absolute(folder, host):                                        # `~/x`, `x`, `./x`
        raise ValueError(f"the folder must be an absolute path, not {cwd!r}")  # refused: the message says why
    why = barred(folder, host, near=folder)                                  # a device's name; the machine is named here
    if why is not None:                                                      # not a folder's
        raise ValueError(f"the folder {cwd!r} cannot be used: {why}")        # refused before the disk is asked
    return folder                                                            # resolved later, links followed


def said(result: CliResult) -> str:
    """What a command printed, as written (its error first); when it printed nothing, how it ended: its exit code,
    or that it did not answer in time."""
    text = (result.stderr.strip() or result.stdout.strip())                  # Claude Code's own words
    shown = "`" + " ".join(result.line.redacted()) + "`"                     # the line, the prompt redacted
    ended = "did not answer in time" if result.code is None else f"ended with exit code {result.code}"
    return text or f"{shown} {ended}"                                        # never empty
