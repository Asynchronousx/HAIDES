"""The setting `start` («Open on» in Settings) through the generic command `setting`: no command of its own. From the
page each of its values is checked, kept whole in the settings file and pushed; a word outside `START` is refused
by the model, naming the setting; an outside caller's `setting start …` is refused by the table at the control
endpoint, as every person-only name is, before any handler runs. Expected values are written out here.
"""
import asyncio                                                               # the table's call is a coroutine

from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a person's page, an outside caller
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

CALLER = Caller(Via.CONTROL, "00000000-0000-4000-8000-0000000000fc", "made-up caller")  # another session


def test_the_page_sets_open_on_kept_and_pushed(tmp_path):
    """`session_alone`, then `as_left`, from the page: each answered as kept, saved whole in the file, pushed."""
    # Catches: the name missing from the command's choices (refused by the table), a value pushed but not kept (the
    # next start would open as before), kept but not pushed (the panel would mark the old button), or a write that
    # drops the other settings.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.store.settings = {"corners": "square"}                           # another value kept before
        rig.settings.load()                                                  # as at start
        alone = await rig.table.call("setting", {"name": "start", "value": "session_alone"}, PAGE_CALLER)  # the page
        turned = (rig.hub.state()["settings"]["values"]["start"], dict(rig.store.settings))  # pushed; kept
        left = await rig.table.call("setting", {"name": "start", "value": "as_left"}, PAGE_CALLER)  # back
        back = (rig.hub.state()["settings"]["values"]["start"], rig.store.settings["start"])  # pushed; kept
        return alone, turned, left, back
    alone, turned, left, back = asyncio.run(body())                          # one run
    assert alone == {"ok": True, "result": {"name": "start", "value": "session_alone"}}  # as kept
    assert turned[0] == "session_alone" and turned[1]["start"] == "session_alone"  # pushed and kept
    assert turned[1]["corners"] == "square"                                  # whole: the other value still there
    assert left == {"ok": True, "result": {"name": "start", "value": "as_left"}} and back == ("as_left", "as_left")


def test_a_value_outside_start_is_refused_by_its_name_and_nothing_moves(tmp_path):
    """`made_up_start` (a value that does not exist) is refused by the model with the setting named, in the words
    every closed list uses."""
    # Catches: a made-up value kept (the next start would then refuse the whole settings file).
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        bad = await rig.table.call("setting", {"name": "start", "value": "made_up_start"}, PAGE_CALLER)  # not one
        return bad, rig.hub.state()["settings"]["values"]["start"], dict(rig.store.settings)
    bad, pushed, kept = asyncio.run(body())                                  # one run
    assert bad == {"ok": False,
                   "error": "start: must be one of ['start_screen', 'as_left', 'session_alone'], not 'made_up_start'"}
    assert pushed == "start_screen" and "start" not in kept                  # nothing moved, nothing written


def test_an_outside_caller_is_refused_at_the_control_endpoint(tmp_path):
    """Another session's `setting start session_alone`: refused before any handler, the setting as the person has it."""
    # Catches: a caller able to change what the person's window shows at its next start.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        answer = await rig.table.call("setting", {"name": "start", "value": "session_alone"}, CALLER)  # from outside
        return answer, rig.hub.state()["settings"]["values"]["start"], rig.hub.state()["driving"]["outside"]
    answer, pushed, notice = asyncio.run(body())                             # one run
    assert answer == {"ok": False, "error": "setting: only the person does this, in HAIDES's window: tell them what you need, and why"}
    assert pushed == "start_screen" and notice is None                       # nothing changed, nothing reached a handler
