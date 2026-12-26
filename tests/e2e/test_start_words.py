"""What stands at the right of the start card's lines, in headless Chrome on the fake app with accounts of several CLIs:
«New session» names the folder and the account its panel then opens with (there by the CLI's sign and the account's own
word), asked of the backend once; «Choose a session»
says how many sessions need you, in their orange, and only while the list is not shown.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_start_words.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import NEW, holds                            # New session, as it is drawn
from tests.e2e.pane_page import command, settle                              # a command as a click sends it; a pause
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_start_mark import run_from_the_start                     # a page with a script before its own
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.five_accounts", "tests.fakes.clis.in_repositories")  # the accounts; two checkouts
ASKED = """(() => { const f = window.fetch; window.__asked = []; window.fetch = (url, opts) => {
  const body = String((opts && opts.body) || ''); if (body.includes('"start-choice"')) window.__asked.push(JSON.parse(body).args);
  return f(url, opts); }; })();"""                                           # each question, from the page's first moment
BESIDE = """((act) => { const e = document.querySelector(`.start-act[data-act="${act}"]`), n = e && e.querySelector('.start-act-name');
  return e && [n ? n.textContent : '', n ? getComputedStyle(n).color : '', e.ariaLabel, e.scrollWidth <= e.clientWidth]; })"""


WITH = """((fold) => [!!fold.querySelector('.choice-mark .cli-sign')?.getClientRects().length, fold.ariaLabel])(
  document.querySelector('#panel .choice-fold[data-row=with]'))"""           # its sign drawn; as a reader hears it


async def words(person) -> dict:
    """The line as drawn, a few pushes, the list away, then the panel itself."""
    page, seen = person.page, {}
    seen["roles"] = [await page.eval(f"{ROLE}({name!r})") for name in ("dim", "orange")]
    seen["new"] = await until(page, f"(w => w && w[0].includes('·') && w)({BESIDE}('page:new'))", 10.0)
    await command(page, "wing", {"wing": "bar", "shown": True}); await settle(0.4)
    seen["listed"] = await page.eval(f"{BESIDE}('page:switch')")             # the list shown: no such line
    for shown in (False, True, False):                                       # each one a push
        await command(page, "wing", {"wing": "bar", "shown": shown}); await settle(0.4)
    seen["need"] = [await page.eval("window.__ade.state().need_you"), await page.eval(f"{BESIDE}('page:switch')")]
    await person.shot("start-words")
    seen["asked"] = await page.eval("window.__asked")                        # by the card alone
    seen["folder"] = await page.eval("window.__ade.state().panels.folders[0]")
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")
    await holds(page, "p.lines[1].length > 'with: '.length"); await settle(0.6)  # its account is known
    seen["panel"] = await page.eval(NEW)                                     # what it opens with
    seen["with"] = await page.eval(WITH)                                     # the account's value
    return seen


def test_the_start_card_says_what_its_lines_will_do(tmp_path, request):
    """One run."""
    seen = run_from_the_start(tmp_path, request, ASKED, words, SCENES)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    (dim, orange), (text, colour, name, whole) = seen["roles"], seen["new"]
    folder, account = text.split(" · ", 1)
    # Catches: a folder or an account that is not the one the panel opens with; a line that wraps; another tone.
    assert folder == seen["folder"]["shown"] == seen["panel"]["folder"], seen
    cli, own = account.split(" · ")                                          # the CLI's name, the account's
    # Catches: a word alone, with nothing that says whose; one that a reader cannot tell from another CLI's.
    assert seen["panel"]["lines"][1] == f"with: {own}" and cli[0].isupper(), seen
    assert seen["with"][0] is True and all(one.lower() in seen["with"][1].lower() for one in (cli, own)), seen["with"]
    assert (colour, whole) == (dim, True) and name == f"New session, {text.replace(' · ', ', ')}", seen["new"]
    # Catches: the backend asked at every push.
    assert seen["asked"] == [{"folder": seen["folder"]["path"]}], seen["asked"]
    # Catches: a number that is not the title's, in another colour, or a line drawn beside the list.
    count, said = seen["need"]
    assert seen["listed"] is None and count > 0, seen["need"]
    assert said[:2] == [f"{count} {'needs' if count == 1 else 'need'} you", orange], seen["need"]
