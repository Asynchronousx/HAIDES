"""The described CLIs put together over the parts the app has: what the launcher calls.

`held_adapters` gives what only they ask of the outside world, and `held_over` one `Held` for the backend. An account of
one joins as any other account does (`usecases/accounts`). The launcher then has two moments: `Held.reopen`, once the
first list is there, and `Held.end`, after the pane has let go.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # what they need
from typing import Callable                                                  # a terminal's maker

from ade.adapters import hosted                                              # what starts a server, on this system
from ade.adapters.cli_lines import CliLines                                  # their short lines
from ade.adapters.clock import Clock                                         # the app's own, all of these
from ade.adapters.descriptions import Descriptions, Found                    # their files
from ade.adapters.env import Env
from ade.adapters.held_store import HeldStore                                # what each has kept
from ade.adapters.log import Log
from ade.adapters.outlive import Outlive                                     # a server that goes on without the app
from ade.adapters.parent_link import ParentLink                              # the window's process
from ade.adapters.pty_bridge import Pty
from ade.model.path_form import WINDOWS                                      # whose paths are written in several ways
from ade.usecases.closing import Closing                                     # what ends with the app
from ade.usecases.held import Held                                           # all of them
from ade.usecases.held_parts import Parts                                    # what each is given
from ade.usecases.held_views import HeldViews                                # their terminals
from ade.usecases.sessions import Sessions                                   # the rows, as they are read
from ade.usecases.settings import SettingsService                            # the palette of now
from ade.usecases.sources import Sources                                     # where each joins
from ade.usecases.view import ViewHub                                        # the pane's size, as pushed


@dataclass(frozen=True)
class HeldAdapters:
    """The real ones, or fakes with the same names."""
    descriptions: Descriptions
    store: HeldStore
    lines: CliLines
    outlive: Outlive


def held_adapters(env: Env) -> HeldAdapters:
    """The real ones, over the app's environment. Nothing is read or run."""
    lines = CliLines(hosted.run(), hosted.installed())                       # a server's start is one as well
    return HeldAdapters(Descriptions(env), HeldStore(env), lines, hosted.outlive(lines))


class _NoFiles:
    """No CLI is described: the app of a test that gives none."""

    async def read(self) -> Found:
        """None."""
        return Found()


NONE = HeldAdapters(_NoFiles(), None, None, None)                            # with no file, nothing asks for the rest


def ask_before_closing(held: Held, sessions: Sessions, hub: ViewHub, parent: ParentLink | None) -> Closing:
    """What closing the app would end is told to the pages, and to the process of the window that started it."""
    return Closing(held, sessions, hub, None if parent is None else parent.say_losing)  # kept by the rows' reads


def held_over(given: HeldAdapters | None, env: Env, clock: Clock, log: Log, new_pty: Callable[[], Pty], hub: ViewHub,
              settings: SettingsService, sources: Sources) -> Held:
    """All the described CLIs, over the app's own parts; they write the paths of the system the hub was told. Nothing is
    read or run before somebody asks. `given` None: none of them, and `Held` can be asked as ever."""
    given = NONE if given is None else given
    def size() -> tuple[int, int]:
        """The pane's, for a terminal that no page shows yet; 0 before any page has told one."""
        pane = hub.state()["terminal"]
        return pane["cols"], pane["rows"]
    views = HeldViews(new_pty, clock, log, settings.palette, size, hub.host == WINDOWS)
    parts = Parts(env, clock, log, given.store, given.lines, given.outlive, views, host=hub.host)
    return Held(given.descriptions, parts, sources)
