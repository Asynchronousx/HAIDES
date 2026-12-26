"""The made-up view of `docs/architecture.md`, added to a copy of the app by the ten lines that stand there, in headless
Chrome: the file is drawn by its drawer, and the switch, the setting and the menu came with its row.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_added_view.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e import test_settings                                          # where the fake app is started from
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.two_views_page import SWITCH, press                           # the switch, a press
from tests.e2e.views_page import GUIDE, SAID, SCENES, shown                  # a file opened, what the pane says
from tests.fakes.scenes.views import LOG                                     # a file of that kind
from tests.unit.model.added_view import added                                # the copy

pytestmark = pytest.mark.browser                                             # collected only with --e2e


def test_the_page_draws_a_view_added_by_the_ten_lines(tmp_path, request, monkeypatch):
    """Would catch: a pane that knows its views by name, a drawer that needs more than its line, no switch for a new kind."""
    copy = tmp_path / "copy"; copy.mkdir()                                   # the app with one view more
    monkeypatch.setattr(test_settings, "REPO", added(copy))                  # the fake app is started there

    async def checks(person, _app) -> list:
        """The file as its text, then by the switch."""
        await unfolded(person, GUIDE); await shown(person, LOG, ".dline")    # its first view, as the row says
        out = [await person.page.eval(SWITCH), await person.page.eval(SAID)]  # the text
        await press(person, "#filepane .file-view")                          # the other one
        await until(person.page, f"{SAID}.includes('LINE ONE')")             # drawn by its drawer
        return [*out, await person.page.eval(SAID), await person.page.eval("window.__ade.state().settings.values.log")]
    before, text, drawn, setting = run_pair(tmp_path, request, SCENES, checks)  # one run
    assert before == ["book-open", "Show it formatted", False, "1"] and "made-up line one" in text  # its text first
    assert drawn == "MADE-UP LINE ONE\nMADE-UP LINE TWO\n" and setting == "formatted"  # its own drawing; kept
