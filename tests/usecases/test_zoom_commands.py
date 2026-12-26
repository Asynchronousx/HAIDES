"""`zoom percent`, `zoom-in`, `zoom-out`, `zoom-reset` through the table: each kept for the next start
and pushed (the factor as `--zoom`, the terminal's font as `drawn_px`), as `size` is; an outside caller may zoom
(zoom is no change of the shared view and no person-only setting); a refused value changes nothing. The key map's
window chords are pushed beside the keys.
"""
import asyncio                                                               # the table is async

from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page, and an outside caller
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes

CALLER = Caller(Via.CONTROL, None, "made-up caller")                 # the person's own terminal


def calls(rig: Rig, *steps: "tuple[str, dict, Caller]") -> list:
    """Each command through the table, then what was pushed and kept: (answer, zoom, --zoom, drawn_px, kept)."""
    async def body():
        out = []                                                             # one tuple per step
        for name, args, caller in steps:                                    # in order
            answer = await rig.table.call(name, args, caller)                # the table's answer
            settings = rig.hub.state()["settings"]                           # as pushed
            out.append((answer["ok"], settings["values"]["zoom"], settings["vars"].get("--zoom"),
                        settings["drawn_px"], rig.store.settings.get("zoom")))  # pushed and kept
        return out
    return asyncio.run(body())                                               # one loop


def test_the_four_commands_are_kept_and_pushed(tmp_path):
    # Catches: a zoom that is not kept for the next start, not pushed, or that steps off the scale.
    rig = Rig(tmp_path)                                                      # a first start
    rig.settings.load()                                                      # the settings pushed
    seen = calls(rig, ("zoom-in", {}, PAGE_CALLER), ("zoom-in", {}, PAGE_CALLER), ("zoom-out", {}, PAGE_CALLER),
                 ("zoom", {"percent": 150}, PAGE_CALLER), ("zoom-reset", {}, PAGE_CALLER),
                 ("zoom", {"percent": 115}, PAGE_CALLER), ("zoom-in", {}, PAGE_CALLER))
    assert seen == [(True, 110, "1.1", 14.3, 110), (True, 120, "1.2", 15.6, 120), (True, 110, "1.1", 14.3, 110),
                    (True, 150, "1.5", 19.5, 150), (True, 100, "1", 13.0, 100), (True, 115, "1.15", 14.95, 115),
                    (True, 120, "1.2", 15.6, 120)]


def test_an_outside_caller_may_zoom_even_in_the_quiet_period(tmp_path):
    # Catches: zoom refused to another session (it changes no shared view and no person-only setting).
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        await rig.sessions.poll_once()                                       # listed
        rig.settings.load()                                                  # the settings pushed
        page = rig.terminal.join(Sink())                                     # one page
        rig.terminal.report(page, "input", False)                            # the person pressed a key just now
        answer = await rig.table.call("zoom-in", {}, CALLER)                 # from outside, at once
        return answer, rig.hub.state()["settings"]["values"]["zoom"]
    answer, zoom = asyncio.run(body())                                       # one run
    assert answer["ok"] is True and zoom == 110                              # accepted


def test_a_refused_value_changes_nothing(tmp_path):
    # Catches: a refused zoom that still changed the page or the stored settings.
    rig = Rig(tmp_path)                                                      # a first start
    rig.settings.load()                                                      # the settings pushed
    calls(rig, ("zoom", {"percent": 130}, PAGE_CALLER))                      # kept: 130
    async def body():
        return [await rig.table.call("zoom", {"percent": p}, PAGE_CALLER) for p in (49, 201)]  # out of the range
    answers = asyncio.run(body())                                            # refused
    assert answers == [{"ok": False, "error": "zoom: must be from 50 to 200, not 49"},
                       {"ok": False, "error": "zoom: must be from 50 to 200, not 201"}]
    assert rig.hub.state()["settings"]["values"]["zoom"] == 130 and rig.store.settings["zoom"] == 130  # unchanged


def test_window_keys_are_pushed_beside_the_keys(tmp_path):
    # Catches: a page that cannot tell which chords act wherever the focus is (they would reach the session).
    rig = Rig(tmp_path)                                                      # a first start
    rig.settings.load()                                                      # the keys pushed
    state = rig.hub.state()                                                  # as pushed
    assert state["window_keys"] == ["ctrl++", "ctrl+-", "ctrl+0", "ctrl+=", "ctrl+`", "ctrl+q", "ctrl+shift+s",
                                    "ctrl+tab"]                              # +SH; the switch's
    assert [state["keys"][c] for c in state["window_keys"]] == ["zoom-in", "zoom-out", "zoom-reset", "zoom-in", "shell",
                                                               "unfold", "shell", "page:switch"]  # the shell's two
