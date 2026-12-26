"""The setting `updates` through the generic command `setting`: no command and no setter of its own.
From the page each value is checked, kept whole in the settings file and pushed; a word that is neither `on` nor `off`
is refused by the model, naming the setting; an outside caller's `setting updates …` is refused by the table at the
control endpoint, as every person-only name is, before any handler runs. Expected values are written out here.
"""
import asyncio                                                               # the table's call is a coroutine

from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a person's page, an outside caller
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

CALLER = Caller(Via.CONTROL, "00000000-0000-4000-8000-0000000000fd", "made-up caller")  # another session


def test_the_page_turns_the_check_off_and_on_kept_and_pushed(tmp_path):
    """`off`, then `on`, from the page: each answered as kept, saved whole in the file, pushed."""
    # Catches: the name missing from the command's choices (refused by the table), a value pushed but not kept (back
    # to `on` at the next start, so the check the person turned off runs again), or kept but not pushed.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        off = await rig.table.call("setting", {"name": "updates", "value": "off"}, PAGE_CALLER)  # from the page
        turned = (rig.hub.state()["settings"]["values"]["updates"], dict(rig.store.settings))  # pushed; kept
        on = await rig.table.call("setting", {"name": "updates", "value": "on"}, PAGE_CALLER)  # back
        back = (rig.hub.state()["settings"]["values"]["updates"], rig.store.settings["updates"])  # pushed; kept
        return off, turned, on, back
    off, turned, on, back = asyncio.run(body())                              # one run
    assert off == {"ok": True, "result": {"name": "updates", "value": "off"}}  # as kept
    assert turned[0] == "off" and turned[1]["updates"] == "off" and turned[1]["notify"] == "all"  # whole
    assert on == {"ok": True, "result": {"name": "updates", "value": "on"}} and back == ("on", "on")


def test_a_bad_value_is_refused_by_its_name_and_nothing_moves(tmp_path):
    """`hidden` (the key menu's word, not this setting's) is refused by the model with the setting named."""
    # Catches: a near miss kept (the next start would then refuse the whole settings file).
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        bad = await rig.table.call("setting", {"name": "updates", "value": "hidden"}, PAGE_CALLER)  # neither word
        return bad, rig.hub.state()["settings"]["values"]["updates"], dict(rig.store.settings)
    bad, pushed, kept = asyncio.run(body())                                  # one run
    assert bad == {"ok": False, "error": "updates: must be one of ['on', 'off'], not 'hidden'"}  # named
    assert pushed == "on" and "updates" not in kept                          # nothing moved, nothing written


def test_an_outside_caller_is_refused_at_the_control_endpoint(tmp_path):
    """Another session's `setting updates off`: refused before any handler, the check left as the person has it."""
    # Catches: a caller able to turn the person's update check off (or on), which only the person decides.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        answer = await rig.table.call("setting", {"name": "updates", "value": "off"}, CALLER)  # from outside
        return answer, rig.hub.state()["settings"]["values"]["updates"], rig.hub.state()["driving"]["outside"]
    answer, pushed, notice = asyncio.run(body())                             # one run
    assert answer == {"ok": False, "error": "setting: only the person does this, in HAIDES's window: tell them what you need, and why"}
    assert pushed == "on" and notice is None                                 # nothing changed, nothing reached a handler
