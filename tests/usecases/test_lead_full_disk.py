"""«Nobody», and «Stop leading» under «any», pressed while the disk is full: they count at once, whatever the disk says
(`usecases/settings`, `commands/person`, `commands/lead`). The real settings over a store that refuses, the real leading
over made-up sessions.
"""
import asyncio
from types import SimpleNamespace

import pytest                                                                # the two presses

from ade.adapters.settings_store import StoreError
from ade.usecases.commands import lead as family
from ade.usecases.commands import person
from ade.usecases.commands.table import PAGE_CALLER, Table
from tests.fakes.lead_file import FakeLeadFile
from tests.fakes.log import FakeLog
from tests.usecases.lead_world import World
from tests.usecases.settings_rig import Settled
from tests.usecases.test_lead_takes import ONE, THREE, TWO, by


class Real:
    """The table over made-up sessions, with the real settings."""

    def __init__(self, *keys):
        self.world, self.settled, self.mark = World(*keys), Settled(), FakeLeadFile()
        self.settings = self.settled.service
        self.settings.use_mark(self.mark), self.settings.load()
        self.world.lead._setting = lambda: self.settings.get().control       # as the launcher gives it
        self.table = Table(SimpleNamespace(driving=None, drive=lambda _change: None), self.settings, self.world.clock, FakeLog())
        deps = SimpleNamespace(sessions=self.world, sources=self.world, lead=self.world.lead,
                               stopped=self.world.lead.stopped, settings=self.settings)
        family.register(self.table, deps)
        self.table.register(next(one for one in person.SPECS if one.name == "setting"), person._setting(deps))
        self.table.use_leading(self.world.lead)

    async def __call__(self, who, command, **args):
        answer = await self.table.call(command, args, who)
        return answer["result"] if answer["ok"] else answer["error"]


@pytest.mark.parametrize("command, args, now, says", [
    ("setting", {"name": "control", "value": "off"}, "off", "No space left"),
    ("lead-off", {}, "on", "no session takes it by itself while HAIDES is open, but the setting is not saved: ")])
def test_it_ends_there_and_then_and_is_written_with_the_next_change(command, args, now, says):
    # Catches: a session that takes the lead back with its next order, a second after the person said no; a setting
    # that the next change then calls «changed by hand».
    async def scene():
        call = Real(ONE, TWO, THREE)
        store, save = call.settled.store, call.settled.store.save_settings
        await call(PAGE_CALLER, "setting", name="control", value="any")
        call.world[ONE].say("have the other sessions do the release")
        assert "order 1 is typed" in (await call(by(ONE), "tell", session=TWO, text="build it"))["text"]

        def full(_data):
            raise StoreError("settings.json: cannot be written: No space left on device")
        store.save_settings = full
        assert says in await call(PAGE_CALLER, command, **args)
        assert call.settings.get().control == now == call.settled.settings["values"]["control"]  # and on every page
        again = await call(by(ONE), "tell", session=THREE, text="and push it")
        assert isinstance(again, str) and call.world.state is None
        assert "cannot be written" in await call(PAGE_CALLER, "setting", name="control", value="any")
        assert call.settings.get().control == now                            # more than now never counts unsaved
        store.save_settings = save                                           # there is room again
        call.settings.set_zoom(110)
        assert call.settings.get().control == now and call.settled.settings["problems"] == []
        assert store.load_settings().get("control", "off") == now               # `off` is the value of a file without it
    asyncio.run(scene())
