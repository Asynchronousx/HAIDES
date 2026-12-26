"""The setting `edge_peek` through its use case and its command (the edge peek): set beside `corners`,
checked, kept whole in the settings file and pushed; the command `edge-peek value` is any caller's, as `corners` is;
a settings file that holds another value is refused at start as any bad value is. Expected values are written out.
"""
import asyncio                                                               # the table's call is a coroutine

import pytest                                                                # refusals

from ade.model.settings import SettingError                                  # the model's refusal
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a person's page, an outside caller
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes
from tests.usecases.settings_rig import Settled                              # the service over the fakes

CALLER = Caller(Via.CONTROL, None, "made-up caller")                 # the person's own terminal


def loaded(**stored) -> Settled:
    """The service over a store holding `stored` as `settings.json`, loaded as at start."""
    s = Settled()                                                            # fresh fakes
    s.store.settings = dict(stored)                                          # what was kept
    s.service.load()                                                         # at start
    return s                                                                 # ready


def test_each_value_is_kept_whole_read_back_and_pushed():
    """`off`, then `on`: each saved in the settings file (whole, the other values beside it) and pushed."""
    # Catches: a setting pushed but not kept (back to `on` at the next start), or kept but not pushed (no page told).
    s = loaded(corners="round")                                              # another value kept before
    s.service.set_edge_peek("off")                                           # off
    assert (s.store.settings["edge_peek"], s.store.settings["corners"]) == ("off", "round")  # kept whole
    assert s.settings["values"]["edge_peek"] == "off"                        # pushed
    again = loaded(**s.store.settings)                                       # the next start reads it back
    assert again.settings["values"]["edge_peek"] == "off" and again.said() == []  # as kept, nothing said
    s.service.set_edge_peek("on")                                            # back on
    assert (s.store.settings["edge_peek"], s.settings["values"]["edge_peek"]) == ("on", "on")


def test_a_bad_value_is_refused_and_nothing_moves():
    """A word that is neither `on` nor `off` raises `SettingError` naming the setting; nothing is kept or pushed."""
    # Catches: a near miss accepted and kept (the next start would then refuse the whole file).
    s = loaded()                                                             # on by default
    before, saved, count = s.hub.state()["settings"], dict(s.store.settings), len(s.pushed)  # as it was
    for bad in ("On", "maybe", ""):                                          # near misses
        with pytest.raises(SettingError) as caught:                          # refused
            s.service.set_edge_peek(bad)                                     # the change
        assert caught.value.name == "edge_peek"                              # named
    assert (s.hub.state()["settings"], s.store.settings, len(s.pushed)) == (before, saved, count)  # nothing moved


def test_another_value_in_the_settings_file_is_left_out_at_start():
    """`edge_peek: "sometimes"` kept by hand: its default applies and the start's problem names the value."""
    # Catches: a refused value kept, or a file refused in silence.
    s = loaded(edge_peek="sometimes", size=15)                               # one value refused
    assert s.settings["values"]["edge_peek"] == "on" and s.settings["values"]["size"] == 15  # its default alone
    assert s.said() == [("settings.problem", {"setting": "settings", "error": (
        "settings.json: 1 setting was left out, every other one is as you set it: edge_peek: must be one of "
        "['on', 'off'], not 'sometimes'")})]                                 # said, the value named


def test_the_command_for_a_page_and_for_an_outside_caller(tmp_path):
    """`edge-peek value` answers as `corners` does, from the page and from outside (even inside the quiet period: it
    changes no view); a value of neither word is refused by the table's own check."""
    # Catches: a setting a person's only (an outside caller refused), a command that changes the view (refused to a
    # caller while the person types), or a third value let through to the use case.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        await rig.sessions.poll_once()                                       # listed
        page = rig.terminal.join(Sink())                                     # one page
        rig.terminal.report(page, "input", False)                            # the person pressed a key just now
        off = await rig.table.call("edge-peek", {"value": "off"}, PAGE_CALLER)  # from the page
        after_page = rig.hub.state()["settings"]["values"]["edge_peek"]      # pushed
        on = await rig.table.call("edge-peek", {"value": "on"}, CALLER)      # from outside, in the quiet period
        after_caller = rig.hub.state()["settings"]["values"]["edge_peek"]    # pushed
        bad = await rig.table.call("edge-peek", {"value": "sometimes"}, PAGE_CALLER)  # neither word
        after_bad = rig.hub.state()["settings"]["values"]["edge_peek"]       # unchanged
        return off, after_page, on, after_caller, bad, after_bad, rig.store.settings["edge_peek"]
    off, after_page, on, after_caller, bad, after_bad, kept = asyncio.run(body())  # one run
    assert (off, after_page) == ({"ok": True, "result": None}, "off")        # applied from the page
    assert (on, after_caller) == ({"ok": True, "result": None}, "on")        # and from outside
    assert bad == {"ok": False, "error": "edge-peek: argument 'value' must be one of the choices ['on', 'off'], "
                                         "not 'sometimes'"}                  # the table's own check
    assert (after_bad, kept) == ("on", "on")                                 # the refusal changed nothing
