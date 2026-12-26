"""The folder dialog at the backend's start and stop: checked once at start and pushed as
`settings.folder_dialog`; `pick-folder` refused at the control endpoint before anything runs; an open dialog ended by
the backend's stop, no child left. Over the fakes, the dialog's adapter given a stand-in helper of the test's own
(`tests/contract/test_folder_dialog.py`): the real helper never runs here.
"""
import asyncio                                                               # the backend is async

from ade import launcher                                                     # the real wiring
from ade.adapters.folder_dialog import FolderDialog                          # the real adapter, on a stand-in
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the two ways in
from tests.contract.test_folder_dialog import gone, helper, started          # the stand-in and its record
from tests.fakes.app import fake_adapters                                    # one fake per adapter
from tests.fakes.log import FakeLog                                          # the adapter's log


def test_checked_once_at_start_and_pushed(tmp_path):
    # Catches: a control drawn where no dialog was found, a check run at every opening, or one run with no adapter.
    async def body(present):
        (tmp_path / str(present)).mkdir()                                    # its own folder
        adapters = fake_adapters(tmp_path / str(present))                    # the fakes
        if present is None:                                                  # no dialog adapter (a real run's copy)
            adapters.dialog = None                                           # as `tests/e2e/real_app.py` builds it
        else:
            adapters.dialog.present = present                                # what the check finds
        backend = launcher.build(adapters)                                   # wired
        await launcher.start(backend)                                        # the check, then the settings pushed
        await launcher.stop(backend)                                         # ended
        checks = None if adapters.dialog is None else adapters.dialog.checks  # how many checks ran
        return backend.hub.state()["settings"]["folder_dialog"], checks
    assert [asyncio.run(body(p)) for p in (True, False, None)] == [(True, 1), (False, 1), (False, None)]


def test_the_backends_stop_ends_an_open_dialog_and_an_outside_caller_opens_none(tmp_path):
    # Catches: a dialog left open after the backend stopped, a child left behind, or an outside caller (another
    # session) able to open a window on the person's screen.
    argv, pids = helper(tmp_path, "sleep")                                   # its check passes; a dialog stays open
    adapters = fake_adapters(tmp_path / "app")                               # the fakes
    adapters.dialog = FolderDialog(FakeLog(), helper=argv)                   # the real adapter on the stand-in
    backend = launcher.build(adapters)                                       # wired

    async def body():
        await launcher.start(backend)                                        # the stand-in's check: one child
        outside = await backend.table.call("pick-folder", {}, Caller(Via.CONTROL, None, "a script"))
        page = asyncio.create_task(backend.table.call("pick-folder", {}, PAGE_CALLER))  # the person's press
        await started(pids, 2)                                               # the check, then the dialog
        await launcher.stop(backend)                                         # the backend stops
        return outside, await asyncio.wait_for(page, 10), backend.hub.state()["settings"]["folder_dialog"]
    outside, page, shown = asyncio.run(body())
    assert outside == {"ok": False, "error": "pick-folder: only the person does this, in HAIDES's window"}
    assert page == {"ok": True, "result": {"path": None}} and shown is True  # ended, nothing chosen
    assert len(pids.read_text(encoding="utf-8").split()) == 2 and gone(pids)  # the outside call ran nothing; none left
