"""How many sessions need the person, on the app's own icon, as they see it on a real desktop: two sessions wait, one is
answered, then the other. What the icon says is asked of each system by its own hands (`icon_says` of `desk_macos.py` and
`desk_windows.py`): the second host tells the number in its Dock; on the third no program can be asked for the sign over
the taskbar's button, so it is looked for in a picture of it, which is kept enlarged for a person's eyes.

`person` is the one of `story_macos.py` or `story_windows.py`, with a session of each CLI started already."""
from __future__ import annotations

import asyncio                                                               # the system draws it a moment later

from tests.e2e.test_window import until                                      # a page's condition
from tests.native import other_cli, steps                                    # the CLI that can wait; the page's steps
from tests.native.said import NotSo                                          # what a step says

SIGN = "a sign"                                                              # what is told where no number can be
DRAWN = 20                                                                   # looks at the icon, half a second apart


async def lived(person) -> None:
    """Two wait: 2. One is answered: 1. The other: nothing. The first session is shown again."""
    story, page, second = person.story, person.page, ""                      # one more session, of the made-up CLI
    with story.step("two sessions wait for their person: the app's icon says 2"):  # both of the made-up CLI
        second = await other_cli.another(page, person.world.folder)          # beside the one there is
        await other_cli.calls(page, second)                                  # it waits
        await steps.session_shown(page, person.other)                        # the one there was
        await other_cli.calls(page, person.other)                            # and so does that one
        await says(person, 2)                                                # both
    if not second:                                                           # nothing to answer
        return                                                               # said above
    with story.step("one of them is answered: the icon says 1"):             # the one in the pane
        await other_cli.allowed(page, person.other)                          # its person's yes
        await says(person, 1)                                                # the other one still waits
    with story.step("the other is answered as well: the icon says nothing"):  # no number left behind
        await steps.session_shown(page, second), await steps.pressed(page, "#term")  # its keys
        await other_cli.allowed(page, second)                                # the yes
        await says(person, 0)                                                # nobody waits
        await steps.session_shown(page, person.key)                          # as before


async def says(person, waiting: int) -> None:
    """The icon says that so many wait, once the page does; a picture of it either way."""
    await until(person.page.page, f"window.__ade.state().need_you === {waiting}", 10.0)  # counted
    right = (str(waiting), SIGN) if waiting else ("",)                       # the number, or a sign
    for _ in range(DRAWN):                                                   # the system takes its time
        told = await asyncio.to_thread(person.desk.icon_says, person.pictures / f"icon-{waiting}.png")  # asked of the system
        if told in right:                                                    # as it should be
            break                                                            # seen
        await asyncio.sleep(0.5)                                             # once more
    person.story.fact(f"the app's icon, with {waiting} waiting", told or "nothing")  # as the system has it
    await person.both(f"waiting-{waiting}")                                  # as a person sees it
    if told not in right:                                                    # another number, none, or one left behind
        raise NotSo(f"{waiting} wait, and the icon says {told!r}")           # said
