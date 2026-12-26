"""The setting `style` through its use case and its command: set beside `corners`, checked, kept whole in the settings file
and pushed; the command `style value` is any caller's, as `corners` is; a settings file that holds another word is read
without it. Expected values are written out.
"""
import asyncio                                                               # the table's call is a coroutine

import pytest                                                                # refusals

from ade.model.settings import SettingError                                  # the model's refusal
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a person's page, an outside caller
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes
from tests.usecases.settings_rig import Settled                              # the service over the fakes

CALLER = Caller(Via.CONTROL, None, "made-up caller")                         # the person's own terminal


def loaded(**stored) -> Settled:
    """The service over a store holding `stored` as `settings.json`, loaded as at start."""
    s = Settled()                                                            # fresh fakes
    s.store.settings = dict(stored)                                          # what was kept
    s.service.load()                                                         # at start
    return s                                                                 # ready


def test_each_word_is_kept_whole_read_back_and_pushed():
    """`minimal`, then `retro`: the file names it while it is chosen, and no more once it is the first start's again."""
    # Catches: signs that change on the page and are back at the next start; a file that 0.1.1 cannot read any more
    # though its person went back to «retro».
    s = loaded(corners="round")                                              # another value kept before
    s.service.set_style("minimal")
    assert (s.store.settings["style"], s.store.settings["corners"]) == ("minimal", "round")  # kept whole
    assert s.settings["values"]["style"] == "minimal"                        # pushed
    again = loaded(**s.store.settings)                                       # the next start reads it back
    assert again.settings["values"]["style"] == "minimal" and again.said() == []  # as kept, nothing said
    s.service.set_style("retro")                                             # as at a first start
    assert "style" not in s.store.settings and s.settings["values"]["style"] == "retro"


def test_another_word_is_refused_and_nothing_moves():
    # Catches: a near miss accepted and kept (the next start would leave it out).
    s = loaded()                                                             # retro by default
    before, saved, count = s.hub.state()["settings"], dict(s.store.settings), len(s.pushed)  # as it was
    for bad in ("Retro", "lines", ""):                                       # near misses
        with pytest.raises(SettingError) as caught:                          # refused
            s.service.set_style(bad)
        assert caught.value.name == "style"                                  # named
    assert (s.hub.state()["settings"], s.store.settings, len(s.pushed)) == (before, saved, count)  # nothing moved


def test_another_word_in_the_settings_file_is_left_out_at_start():
    """`style: "thin"` written by hand: its default applies, every other value stands, and the start says which."""
    # Catches: a refused value kept, or a file refused in silence.
    s = loaded(style="thin", size=15)                                        # one value refused
    assert s.settings["values"]["style"] == "retro" and s.settings["values"]["size"] == 15  # its default alone
    assert s.said() == [("settings.problem", {"setting": "settings", "error": (
        "settings.json: 1 setting was left out, every other one is as you set it: style: must be one of "
        "['retro', 'minimal'], not 'thin'")})]                               # said, the value named


def test_the_command_for_a_page_and_for_an_outside_caller(tmp_path):
    """`style value` answers as `corners` does, from the page and from a terminal (even inside the quiet period: it changes
    no view); a third word is refused by the table's own check."""
    # Catches: a setting a person's only (a terminal refused), or a command that changes the view.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        await rig.sessions.poll_once()                                       # listed
        page = rig.terminal.join(Sink())                                     # one page
        rig.terminal.report(page, "input", False)                            # the person pressed a key just now
        value = lambda: rig.hub.state()["settings"]["values"]["style"]       # as pushed
        lines = await rig.table.call("style", {"value": "minimal"}, PAGE_CALLER), value()  # from the page
        cells = await rig.table.call("style", {"value": "retro"}, CALLER), value()  # from outside, in the quiet period
        bad = await rig.table.call("style", {"value": "lines"}, PAGE_CALLER), value()  # neither word
        return lines, cells, bad
    lines, cells, bad = asyncio.run(body())                                  # one run
    assert lines == ({"ok": True, "result": None}, "minimal") and cells == ({"ok": True, "result": None}, "retro")
    assert bad == ({"ok": False, "error": "style: argument 'value' must be one of the choices ['retro', 'minimal'], "
                                          "not 'lines'"}, "retro")           # the refusal changed nothing
