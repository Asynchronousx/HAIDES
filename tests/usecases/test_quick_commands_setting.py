"""The setting `quick_commands` through the generic command `setting`: no command and no setter of its own. From
the page each value is checked, kept whole in the settings file and pushed; a word that is neither `asked` nor `always`
is refused by the model, naming the setting; an outside caller's `setting quick_commands …` is refused by the table at the
control endpoint, as every person-only name is, before any handler runs. Expected values are written out here.
"""
import asyncio                                                               # the table's call is a coroutine

from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a person's page, an outside caller
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

CALLER = Caller(Via.CONTROL, "00000000-0000-4000-8000-0000000000fe", "made-up caller")  # another session


def test_the_page_turns_it_both_ways_kept_and_pushed(tmp_path):
    """`always`, then `asked`, from the page: each answered as kept, saved in the file, pushed."""
    # Catches: the name missing from the command's choices (refused by the table), a value pushed but not kept (back
    # to `asked` at the next start), or kept but not pushed (no page told).
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        hide = await rig.table.call("setting", {"name": "quick_commands", "value": "always"}, PAGE_CALLER)  # from the page
        hidden = (rig.hub.state()["settings"]["values"]["quick_commands"], dict(rig.store.settings))  # pushed; kept
        show = await rig.table.call("setting", {"name": "quick_commands", "value": "asked"}, PAGE_CALLER)  # back
        shown = (rig.hub.state()["settings"]["values"]["quick_commands"], dict(rig.store.settings))  # pushed; kept
        return hide, hidden, show, shown
    hide, hidden, show, shown = asyncio.run(body())                          # one run
    assert hide == {"ok": True, "result": {"name": "quick_commands", "value": "always"}}  # as kept
    assert hidden[0] == "always" and hidden[1]["quick_commands"] == "always" and hidden[1]["edge_peek"] == "on"  # whole
    assert show == {"ok": True, "result": {"name": "quick_commands", "value": "asked"}} and (
        shown[0] == "asked" and "quick_commands" not in shown[1])           # its default is not written


def test_a_bad_value_is_refused_by_its_name_and_nothing_moves(tmp_path):
    """`off` (the edge peek's word, not this setting's) is refused by the model with the setting named."""
    # Catches: a near miss kept (the next start would then refuse the whole settings file).
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        bad = await rig.table.call("setting", {"name": "quick_commands", "value": "off"}, PAGE_CALLER)  # neither word
        return bad, rig.hub.state()["settings"]["values"]["quick_commands"], dict(rig.store.settings)
    bad, pushed, kept = asyncio.run(body())                                  # one run
    assert bad == {"ok": False, "error": "quick_commands: must be one of ['asked', 'always'], not 'off'"}  # named
    assert pushed == "asked" and "quick_commands" not in kept                      # nothing moved, nothing written


def test_an_outside_caller_is_refused_at_the_control_endpoint(tmp_path):
    """Another session's `setting quick_commands always`: refused before any handler, it stays as the person has it."""
    # Catches: a caller able to change what the person sees at the foot.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        answer = await rig.table.call("setting", {"name": "quick_commands", "value": "always"}, CALLER)  # from outside
        return answer, rig.hub.state()["settings"]["values"]["quick_commands"], rig.hub.state()["driving"]["outside"]
    answer, pushed, notice = asyncio.run(body())                             # one run
    assert answer == {"ok": False, "error": "setting: only the person does this, in HAIDES's window: tell them what you need, and why"}
    assert pushed == "asked" and notice is None                              # nothing changed, nothing reached a handler
