"""The agent view's place across restarts, over the real settings and record stores in a folder of the test (one
machine's files, two runs of the app): the place outlives the app's stop whether the view showed or not, every «Open
on» mode starts with it and none opens the view; a layout without a place, or with a place of another shape, starts
with none and sets nothing aside; `record.json` never holds anything of the view. Nothing runs `claude`.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # the files as written
from pathlib import Path                                                     # the machine's folder

import pytest                                                                # the three modes

from ade import launcher                                                     # the app's start and stop
from ade.adapters.env import Env                                             # the folders, under the test's own
from ade.adapters.record_store import RecordStore                            # the real `record.json`
from ade.adapters.settings_store import LAYOUT_FILE, SettingsStore           # the real `layout.json`
from ade.model.view import Tab, set_tab                                      # a transition of anything
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller
from tests.fakes.app import fake_adapters                                    # a fake for every other adapter
from tests.usecases import rig as rigs                                       # the rig, its adapters replaced
from tests.usecases.rig import entry                                         # a made-up background entry
from tests.usecases.test_agents_pane import FOLDER                           # the panel's folder

A, B = "0000000a", "0000000b"                                                # two live sessions
MODES = ("start_screen", "as_left", "session_alone")                         # «Open on» (`model.settings.START`)
SAVED = {"folder": FOLDER, "model": "opus", "effort": "high"}                # the place as the layout holds it
PLACE = {**SAVED, "where": "project-1"}                                      # the place as pushed


def environ(root: Path) -> dict[str, str]:
    """The app's folders under `root`; nothing of the person's."""
    return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}


@pytest.fixture
def machine(tmp_path, monkeypatch) -> Path:
    """The folder of one machine's files: every rig of the test keeps its settings, layout and record there."""
    folder = tmp_path / "machine"                                            # shared by the runs

    def real(root, *args, **kwargs):
        """The fakes, but the settings and the record of the machine's folder."""
        adapters = fake_adapters(root, *args, **kwargs)                      # every other adapter faked
        env = Env(environ(folder))                                           # the machine's folders
        adapters.store, adapters.record = SettingsStore(env), RecordStore(env)  # the real files
        return adapters                                                      # to the rig

    monkeypatch.setattr(rigs, "fake_adapters", real)                         # every rig of this test
    return folder                                                            # read by the checks


def data(machine: Path) -> Path:
    """The machine's data folder (`layout.json`, `record.json`)."""
    return machine / "data" / "haides"                                       # as `Env.app_dirs` names it


def layout(machine: Path) -> dict:
    """`layout.json` as written."""
    return json.loads((data(machine) / LAYOUT_FILE).read_text(encoding="utf-8"))  # the file itself


async def run(root: Path, start: "str | None" = None) -> rigs.Rig:
    """One run of the app: «Open on» saved as `start` when given, the start sequence, one page that owns the size."""
    rig = rigs.Rig(root, [entry(A), entry(B)])                               # A and B listed, live
    if start is not None:                                                    # the setting under test
        rig.store.save_settings({"start": start})                            # in the machine's settings file
    await launcher.start(rig.backend)                                        # the app's own start
    page, _sink = rig.join()                                                 # one page
    rig.terminal.report(page, "input", True)                                 # it owns the size
    return rig                                                               # running


async def first(tmp_path: Path, then_select: bool) -> None:
    """The first run: A opened, the agent view opened over it (Opus, high), B selected when asked, the app stopped."""
    rig = await run(tmp_path / "first")                                      # the first run
    await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # A attached
    answer = await rig.table.call("agent-view", {"folder": FOLDER, "model": "opus", "effort": "high"}, PAGE_CALLER)
    assert answer["ok"] is True and rig.hub.state()["view"]["agents"] == PLACE, answer  # the place set
    if then_select:                                                          # the view closed by a row
        await rig.table.call("select", {"session": B}, PAGE_CALLER)          # an arrow onto B
        await rig.clock.advance(0.5)                                         # B attached
    await launcher.stop(rig.backend)                                         # the app stops


async def again(tmp_path: Path, mode: str) -> rigs.Rig:
    """The next run in `mode`, a second's polls and rests past."""
    rig = await run(tmp_path / mode, mode)                                   # the next run
    await rig.clock.advance(1.0)                                             # the rule's rests, a poll
    return rig                                                               # for the checks


def views_opened(rig: rigs.Rig) -> list:
    """The `claude agents` lines a run's ptys opened."""
    return [p.opened.argv for p in rig.ptys if p.opened is not None and p.opened.argv[1:2] == ("agents",)]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("then_select", [False, True], ids=["stopped-while-the-view-shows", "stopped-on-a-row"])
def test_the_place_outlives_a_stop_and_every_start_mode_draws_it_without_opening_the_view(tmp_path, machine, mode,
                                                                                           then_select):
    # Catches: the person's «keep the row across restarts»: the place lost when the app stops while the view shows
    # (or on a row), a mode that drops it (`session_alone` rebuilds the view), a start that opens the view by itself,
    # or a later save that writes a view without it.
    async def body():
        await first(tmp_path, then_select)                                   # the first run, stopped
        assert layout(machine)["agents"] == SAVED                            # kept on disk at the stop
        rig = await again(tmp_path, mode)                                    # the next run
        assert rig.hub.state()["view"]["agents"] == PLACE and views_opened(rig) == []  # drawn, never opened
        rig.hub.apply(lambda v: set_tab(v, Tab.DIFF))                        # a first change saved
        rig.hub.apply(lambda v: set_tab(v, Tab.SESSION))                     # and a second
        assert layout(machine)["agents"] == SAVED                            # still kept
    asyncio.run(body())


@pytest.mark.parametrize("stored", [None, "made-up", {"folder": "relative/x", "model": None, "effort": None},
                                    {"folder": FOLDER, "model": "made-up", "effort": None},
                                    {"folder": FOLDER, "model": None, "effort": None, "extra": 1}],
                         ids=["absent", "text", "relative", "unknown-model", "extra-key"])
def test_a_layout_with_no_place_or_a_place_of_another_shape_starts_with_none(tmp_path, machine, stored):
    # Catches: a layout written before the place existed (or by hand) refused, set aside, or read as a place.
    async def body():
        kept = {"selected": A, "tab": "diff"} | ({} if stored is None else {"agents": stored})  # a layout left
        data(machine).mkdir(parents=True)                                    # the machine's data folder
        (data(machine) / LAYOUT_FILE).write_text(json.dumps(kept), encoding="utf-8")  # as a run left it
        rig = await again(tmp_path, "as_left")                               # the next run, as left
        files = sorted(p.name for p in data(machine).iterdir())              # nothing set aside
        return rig.hub.state()["view"]["agents"], rig.hub.view.selected, rig.hub.view.tab.value, files
    agents, selected, tab, files = asyncio.run(body())
    assert (agents, selected, tab) == (None, A, "diff") and LAYOUT_FILE in files  # the rest of it read
    assert not [f for f in files if f.startswith(LAYOUT_FILE) and f != LAYOUT_FILE]  # no copy beside it


def test_the_record_file_is_byte_equal_before_and_after_a_whole_open_and_close(tmp_path, machine):
    # Catches: anything of the view written into `record.json`, which refuses unknown fields: the build before this
    # one would set the file aside.
    async def body():
        rig = await run(tmp_path / "first")                                  # a run
        await rig.sessions.record.mark([rig.row(A)])                         # A the app's own: the file written
        before = (data(machine) / "record.json").read_bytes()                # as it is
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # A attached
        await rig.table.call("agent-view", {"folder": FOLDER}, PAGE_CALLER)  # the view opened, its place set
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # closed by the app
        await rig.table.call("agent-view", {"folder": FOLDER}, PAGE_CALLER)  # opened again
        rig.pty.end(0)                                                       # its own end
        await rig.settle()                                                   # the end heard
        await rig.clock.advance(0.5)                                         # the landing
        await rig.table.call("agent-view", {"folder": FOLDER}, PAGE_CALLER)  # opened a third time
        await rig.table.call("agent-view-close", {}, PAGE_CALLER)            # removed by the person
        await launcher.stop(rig.backend)                                     # the app stops
        after = (data(machine) / "record.json").read_bytes()                 # as it is now
        return before, after, sorted(p.name for p in data(machine).iterdir())
    before, after, files = asyncio.run(body())
    assert before == after and b"agents" not in after                        # byte-equal
    assert not [f for f in files if f.startswith("record.json.") and f != "record.json.whole"]  # nothing set aside
