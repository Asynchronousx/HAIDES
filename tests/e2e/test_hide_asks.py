"""Words typed in a session and not sent, then `d` pressed twice in the list, in a real Chrome over the made-up CLI's
own program (`tests/fakes/clis/described.py`): the session stays, and the message line says what would be lost and what
lets go of it; the same two presses once more hide it. The rule itself: `tests/usecases/test_thrown_away.py`.
"""
import pytest                                                                # the `browser` marker

from tests.e2e.clip_page import SAID                                         # the message line
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.settings_page import click                                    # a real press
from tests.e2e.test_edit_mode import to_list                                 # the keys in the list
from tests.e2e.test_reader_cli import MINE, OPEN, SCENE, STATE               # that CLI's session: its row, itself
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.clis.described import CALLED                                # what it is called

pytestmark = pytest.mark.browser                                             # collected only with --e2e


async def twice(person) -> None:
    """The keys in the list, `d` twice."""
    await to_list(person.page)
    await person.key("d")
    await settle(0.3)
    await person.key("d")


async def checks(person, _app) -> dict:
    """Opened; typed and not sent; `d` `d`: what is said, and whether it stays; `d` `d` once more."""
    page = person.page
    await unfolded(person)
    await click(person, MINE)                                                # its terminal is opened
    await until(page, OPEN, 20)
    await person.click_cell(3, 3)
    await person.type("words")
    await settle(0.5)
    await twice(person)
    said = await until(page, f"(s => s.includes('were not sent') && s)({SAID})")
    await person.shot("hide-asks")
    runs = await page.eval(f"!!{STATE}.pid")
    await twice(person)
    await until(page, f"!{STATE}.key", 20)
    return {"said": said, "runs": runs}


def test_two_presses_over_words_not_sent_say_so_and_two_more_hide_the_session(tmp_path, request):
    # Catches: a sentence gone with two presses of `d`; a refusal that nothing on the screen says how to pass.
    seen = run_pair(tmp_path, request, (SCENE,), checks)
    assert seen["runs"], seen
    words = f"{CALLED} has words in its terminal that were not sent"
    assert f"{words}: send or copy them first, or hide it again to let go of it" in seen["said"]
