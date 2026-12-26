"""What every source of a described CLI shares: the outside world, and the terminals of all of them."""
from __future__ import annotations

from dataclasses import dataclass                                            # the parts

from ade.adapters.cli_lines import CliLines                                  # its short lines
from ade.adapters.clock import Clock                                         # the instants
from ade.adapters.env import Env                                             # the home, and the variables of a run
from ade.adapters.held_store import HeldStore                                # what is kept
from ade.adapters.log import Log                                             # events, never a CLI's words
from ade.adapters.outlive import Outlive                                     # its server's start
from ade.model.path_form import LINUX                                        # how this system writes a path
from ade.usecases.held_views import HeldViews                                # every terminal


class CannotOpen(OSError):
    """A session has no terminal and can be given none, said in words."""


@dataclass(frozen=True)
class Parts:
    """What every such source shares: the outside world, and the terminals of all of them."""
    env: Env
    clock: Clock
    log: Log
    store: HeldStore
    lines: CliLines
    outlive: Outlive
    views: HeldViews
    marks: tuple[tuple[str, ...], ...] = ()                                  # of every described CLI: what one of them
                                                                             # leaves in the environment of the app
    host: str = LINUX                                                        # how this system writes a path
