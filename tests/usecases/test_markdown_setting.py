"""The setting `markdown`, how the file pane shows a Markdown file (`formatted` at a first start, or `text`): its shape,
its use case and its command, which the switch in the pane's head sends with no value for the other one."""
import asyncio                                                               # the table's call is a coroutine

import pytest                                                                # refusals

from ade.model.settings import DEFAULTS, MARKDOWN, PERSON_ONLY, SettingError, Settings, validate  # its shape
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a person's page, an outside caller
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes
from tests.usecases.settings_rig import Settled                              # the service over the fakes

CALLER = Caller(Via.CONTROL, None, "made-up caller")                 # the person's own terminal


def test_its_two_values_and_what_an_older_file_reads_as():
    """Would catch: text at a first start, a third value, a file kept by an earlier version refused, a caller that
    builds `Settings` by position shifted."""
    assert MARKDOWN == ("formatted", "text") and DEFAULTS.markdown == "formatted"  # the closed list
    assert validate({"palette": "dark", "sound": "off", "zoom": 90}).markdown == "formatted"  # not in it: formatted
    assert validate({"markdown": "text"}).markdown == "text"                 # as kept
    for bad in ("Formatted", "html", "", None, True):                        # near misses
        with pytest.raises(SettingError) as caught:                          # refused
            validate({"markdown": bad})                                      # checked
        assert caught.value.name == "markdown"                               # named
    names = list(Settings.__dataclass_fields__)                              # in declaration order
    assert names[-5:] == ["notify", "edge_peek", "last_model", "last_effort", "zoom"]  # unmoved
    assert "markdown" not in PERSON_ONLY                                     # any caller's


def test_a_change_is_kept_whole_read_back_and_pushed():
    """A value named, then the other one twice. Would catch: a choice lost at the next start, one no page is told, a
    press that goes one way only."""
    s = Settled()                                                            # fresh fakes
    s.store.settings = {"corners": "round"}                                  # another value kept before
    s.service.load()                                                         # at start
    said = []                                                                # after each change: kept, pushed
    for value in ("text", "text", None, None):                               # named, named again, pressed, pressed
        s.service.set_markdown(value)                                        # the change
        said.append((s.store.settings.get("markdown", "formatted"), s.settings["values"]["markdown"]))  # both
    assert said == [("text", "text"), ("text", "text"), ("formatted", "formatted"), ("text", "text")]
    assert s.store.settings["corners"] == "round"                            # the others beside it
    again = Settled()                                                        # the next start
    again.store.settings = dict(s.store.settings)                            # on the same file
    again.service.load()                                                     # read back
    assert again.settings["values"]["markdown"] == "text" and again.said() == []  # as kept, nothing said


def test_the_command_from_the_page_and_from_outside(tmp_path):
    """The page's press, an outside caller's in the quiet period (it changes no view), and a wrong word. Would catch: a
    setting a person's only, a command refused while the person types, a third value let through."""
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        await rig.sessions.poll_once()                                       # listed
        rig.terminal.report(rig.terminal.join(Sink()), "input", False)       # the person pressed a key just now
        out = []                                                             # each answer, and what is pushed after it
        for args, caller in (({}, PAGE_CALLER), ({"value": "formatted"}, CALLER), ({"value": "html"}, PAGE_CALLER)):
            answer = await rig.table.call("markdown", args, caller)          # one call
            out.append((answer, rig.hub.state()["settings"]["values"]["markdown"]))  # what every window has
        return out
    pressed, outside, wrong = asyncio.run(body())                            # one run
    assert pressed == ({"ok": True, "result": None}, "text")                 # the other one
    assert outside == ({"ok": True, "result": None}, "formatted")            # named
    assert wrong == ({"ok": False, "error": "markdown: argument 'value' must be one of the choices ['formatted', 'text'], "
                                            "not 'html'"}, "formatted")      # the table's own check; unchanged
