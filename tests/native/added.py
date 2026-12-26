"""What a session can do since the app is more than one window: the number of those that wait on the app's icon
(`count.py`), a window of its own (`apart.py`), the control of the others (`lead.py`), another account (`moved.py`), how
it looks (`looks.py`). Told in the story of each system
once a session of each CLI is there, or alone in an app that has not been used (`lab_packaged.py --added`)."""
from __future__ import annotations

from typing import Awaitable, Callable                                       # how a system opens the app

from tests.native import apart, count, lead, looks, moved, other_cli, steps         # the parts; a session of each CLI

PARTS = {"count": count.lived, "apart": apart.lived, "asleep": apart.asleep, "lead": lead.lived,
         "moved": moved.lived, "looks": looks.lived}                         # in this order


async def lived(person) -> None:
    """Its parts, one after the other; the first session is in the pane before and after each."""
    for part in PARTS.values():                                              # one after the other
        await part(person)


async def alone(person, opens: "Callable[[], Awaitable[object]]") -> None:
    """The app opened by `opens`, a session of each CLI, and the parts."""
    with person.story.step("the app opens, a session of each CLI is started"):  # nothing can be said without them
        await opens(), await other_cli.beside(person)  # its page is ready; the two
        await steps.session_shown(person.page, person.key)                   # the first one in the pane
    if person.other:                                                         # both are there
        await lived(person)                                                  # as in the whole story
    if person.page:                                                          # it was opened
        await person.page.stop()                                             # the page is left
