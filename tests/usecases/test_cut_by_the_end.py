"""What the next start says of a turn that was under way when the app ended. A session whose terminal is all it lives in
ended with it, in the middle of its answer: nobody is told that it finished. One that its CLI's server goes on with may
have finished meanwhile: that is told, as after any turn. No program runs.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # one table

from tests.usecases.held_app_rig import FOLDER, TEXT, HeldApp                # the app with a described CLI, twice

ALONE = TEXT.replace(TEXT[TEXT.index("[server]"):TEXT.index("[lines]")], "")  # the same CLI, with no server
TITLED = ALONE.replace("history = true\n", 'history = true\ntitle = "π - {name} - {folder}"\n')  # one that names its window


def told(app: HeldApp, key: str) -> tuple:
    """What the list says of it, in which tone, and the kinds of the events so far."""
    row, = (row for row in app.rows() if row["key"] == key)
    return row["words"].removesuffix("ends with the window").removesuffix(" · "), row["tone"], [
        event["kind"] for event in app.hub.state()["events"]]


@pytest.mark.parametrize("text, first, after", [
    (ALONE, None, ("", "dim", [])),                                          # at rest, and nobody is called
    (ALONE, "its way back", ("", "dim", [])),                                # as Pi: how it is brought back, or its
    (TITLED, "its name", ("", "dim", [])),                                   # window's name, and only then its state
    (TEXT, None, ("ready", "ready", ["finished"])),                          # its server finished it
], ids=["alone", "its way back first", "its name first", "with a server"])
def test_a_turn_under_way_when_the_app_ended(tmp_path, text, first, after):
    # Catches: «ready», green, with its sound, for an answer that the end of the app itself cut off, also where the
    # program says something else before what it does, while its last word of before the end still stands; that kept
    # for the turns after it; or nothing said of one that a server went on with.
    async def test():
        before = await HeldApp(tmp_path, text=text).begin()
        key = await before.started()
        assert before.its(key).ends_with_window is (text != TEXT)            # the case holds
        await before.end()
        again = await HeldApp(tmp_path, before, text=text).begin()
        try:
            await again.until(lambda: again.terminals and again.terminals[-1].opened)
            opened = told(again, key)
            if first == "its way back":                                      # what it says before its state
                again.tells("madeup", "--session", again.its(key).raw["id"], cwd=FOLDER)
            elif first == "its name":
                again.terminals[-1].emit("\x1b]2;π - mend the bill - project-1\x07".encode())
            await again.passes(3)
            assert (opened[0].split(",")[0], opened[1:]) == ("working", ("dim", [])) and told(again, key) == opened
            again.says("state=idle")                                         # its program is there again, and rests
            await again.passes(3)
            assert told(again, key) == after
            again.says("state=working")                                      # a turn of its own, whole
            await again.passes(3)
            again.says("state=idle")
            await again.passes(3)
            assert told(again, key) == ("ready", "ready", [*after[2], "finished"])
        finally:
            await again.end()
    asyncio.run(test())
