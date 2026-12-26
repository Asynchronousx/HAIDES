"""How many sessions wait for the person, told to the window's process (`usecases/called`), over the whole backend: the
number of the window's title, at each change and none between, with sessions of Claude Code and of an account beside it.
Would catch: an icon that says another number than the title, a line at every read, a number left when the app has ended.
"""
import asyncio                                                               # the app is one loop

from ade import serving                                                      # the real end
from tests.fakes.parent_link import FakeParentLink                           # the window's process, a list
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

ASKS = {"state": "blocked", "status": "waiting", "waitingFor": "input needed"}  # a question: orange


def started(tmp_path, entries, window: bool = True) -> "tuple[Rig, FakeParentLink]":
    """The app with these sessions, started by a window or by none."""
    parent = FakeParentLink()

    def given(adapters) -> None:
        """The window that starts it, before anything is built."""
        adapters.parent = parent if window else None
    return Rig(tmp_path, entries, held=given), parent


def test_a_change_is_told_once_and_the_number_goes_with_the_backend(tmp_path):
    # Catches: a line at every read; a 0 at the start; the last number left on the icon.
    async def body():
        rig, parent = started(tmp_path, [entry("a"), entry("b")])
        await rig.sessions.poll_once()
        quiet = list(parent.waits)                                           # nobody waits: not a word
        rig.cli.entries = [entry("a", **ASKS), entry("b", **ASKS)]
        await rig.sessions.poll_once(), await rig.sessions.poll_once()       # the same twice
        both = (list(parent.waits), rig.hub.state()["need_you"])
        rig.cli.entries = [entry("a"), entry("b", **ASKS)]
        await rig.sessions.poll_once()
        await serving.stop(rig.backend)
        return quiet, both, parent
    quiet, both, parent = asyncio.run(body())
    assert quiet == [] and both == ([2], 2) and parent.waits == [2, 1, 0] and parent.lines == []


def test_nobody_waits_any_more_is_told_and_the_end_adds_nothing(tmp_path):
    # Catches: a number that never goes while the app runs; two zeros; a push of the end taken for a change.
    async def body():
        rig, parent = started(tmp_path, [entry("a", **ASKS)])
        await rig.sessions.poll_once()
        rig.cli.entries = [entry("a")]
        await rig.sessions.poll_once()
        await serving.stop(rig.backend)
        rig.hub.put("need_you", 5)                                           # after the end
        return parent.waits
    assert asyncio.run(body()) == [1, 0]


def test_with_no_window_nothing_is_told(tmp_path):
    # Catches: a backend with no window that breaks at its end.
    async def body():
        rig, parent = started(tmp_path, [entry("a", **ASKS)], window=False)
        await rig.sessions.poll_once()
        await serving.stop(rig.backend)
        return rig.backend.called, parent.waits
    assert asyncio.run(body()) == (None, [])
