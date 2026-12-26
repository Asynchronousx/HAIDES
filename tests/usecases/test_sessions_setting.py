"""The setting `sessions` through the generic command `setting`: from the page it is kept whole, pushed, and read again
at the next start; another session cannot change it; a real file of a trial version is read without a word. Expected values are written out here.
"""
import asyncio                                                               # the table's call is a coroutine
import json                                                                  # a file written by hand

import pytest                                                                # one case a choice

from ade.adapters.env import Env                                             # the app's folders
from ade.adapters.settings_store import SettingsStore                        # the real file
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a person's page, an outside caller
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.settings_rig import Settled                              # the settings alone

CALLER = Caller(Via.CONTROL, "00000000-0000-4000-8000-0000000000fd", "made-up caller")  # another session
NONE = {"name": "sessions", "value": "off"}                                  # the names alone


@pytest.mark.parametrize("chosen", ["logo", "by_cli", "numbers", "off"])
def test_the_choice_is_kept_and_read_again_at_the_next_start(tmp_path, chosen):
    """Made on the page; then a second start over the same file."""
    # Catches: a value pushed and not kept (the signs back at every start), or one the start refuses.
    given = {**NONE, "value": chosen}                                       # as the panel sends it

    async def body(rig):
        rig.settings.load()                                                  # as at start
        answer = await rig.table.call("setting", given, PAGE_CALLER)
        return answer, rig.hub.state()["settings"]["values"]
    rig = Rig(tmp_path, [entry("0000000a")])
    answer, pushed = asyncio.run(body(rig))
    assert answer == {"ok": True, "result": given} and pushed["sessions"] == chosen
    assert rig.store.settings.get("sessions", "logo") == chosen and rig.store.settings["sound"] == "on"  # kept whole
    again = Rig(tmp_path, [entry("0000000a")])                               # the next start
    again.store.settings = rig.store.load_settings(); again.settings.load()  # over what the first one wrote
    said = again.hub.state()["settings"]
    assert said["values"]["sessions"] == chosen and said["problems"] == []


def test_another_session_cannot_change_the_signs(tmp_path):
    """Refused by the table before any handler; the signs are as the person left it."""
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")]); rig.settings.load()
        answer = await rig.table.call("setting", NONE, CALLER)
        return answer, rig.hub.state()["settings"]["values"]["sessions"]
    answer, now = asyncio.run(body())
    assert answer == {"ok": False, "error": "setting: only the person does this, in HAIDES's window: tell them what you need, and why"}
    assert now == "logo"


@pytest.mark.parametrize("kept, now", [("dot", "logo"), ("number", "logo"), ("always", "logo"), ("off", "off")])
def test_a_file_of_a_trial_version_is_read_without_a_word(tmp_path, kept, now):
    """A real `settings.json`, as 1.0's trial versions wrote it: read at the start, then written whole at a change."""
    # Catches: the person's settings thrown away for the defaults, a file put aside, a notice about a word nobody typed.
    config = tmp_path / "config" / "haides"; config.mkdir(parents=True)
    file = config / "settings.json"
    file.write_text(json.dumps({"palette": "dark", "size": 15, "cli_icon": kept}), encoding="utf-8")
    env = {"HOME": str(tmp_path), "XDG_CONFIG_HOME": str(tmp_path / "config"), "XDG_DATA_HOME": str(tmp_path / "data")}
    rig = Settled(SettingsStore(Env(env))); rig.service.load()
    values = rig.settings["values"]
    assert (values["sessions"], values["size"], values["palette"]) == (now, 15, "dark")
    assert rig.settings["problems"] == [] and rig.said() == [] and json.loads(file.read_text())["cli_icon"] == kept
    rig.service.set_person_only("sound", "off")                              # the next change writes it whole
    assert json.loads(file.read_text(encoding="utf-8")).get("sessions", "logo") == now
    assert [one.name for one in config.iterdir()] == ["settings.json"]       # nothing beside it


def test_one_list_comes_back_as_it_looked_before_the_headings(tmp_path):
    """`by_cli` off, as a heading's menu sends it, after numbers; and the rows are ordered at a choice by either name."""
    # Catches: numbers that turn into signs behind a look by CLI.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")]); rig.settings.load(); seen = []
        for name, value in (("sessions", "numbers"), ("by_cli", "on"), ("by_cli", "off")):
            answer = await rig.table.call("setting", {"name": name, "value": value}, PAGE_CALLER)
            seen.append((answer["result"], rig.hub.state()["settings"]["values"]["sessions"]))
        return seen
    assert asyncio.run(body()) == [({"name": "sessions", "value": "numbers"}, "numbers"),
                                   ({"name": "by_cli", "value": "on"}, "by_cli"), ({"name": "by_cli", "value": "off"}, "numbers")]
