"""The Diff tab's filter in headless Chrome, over the backend
built in process on the fakes: the guide's checkout with eleven files of its session, then a twelfth written. With
eleven no line; from twelve one line above the index; a part of a path typed in any case leaves the index entries and
heads that hold it; emptied, all come back; typed key by key, letters of the key map (`s` stops the selected session,
`d` deletes it, `f` folds, `n` opens a panel, `o` opens a file) stay in the field and send nothing; the key line shows
meanwhile what it shows in a terminal, which keeps the same keys. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_diff_filter.py [--shots DIR]
"""
import asyncio                                                               # the browser and the server
import json                                                                  # every value, printed
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from aiohttp.test_utils import TestServer                                    # aiohttp's own in-process server
from ade import launcher                                                     # the real composition
from ade.api.access import new_code                                          # the window's one-time code
from ade.model.tree import MODIFIED, FsEvent                                 # an edit on disk
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_key_line_kept import WORDS                               # the key line as drawn
from tests.e2e.test_key_menu import TERMINAL                                  # its words in a terminal
from tests.e2e.test_diff_folded import CLEAR, COMMAND, RECORD, SENT, guide   # the recorder; the guide's tab
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.app import FIXTURE_HOME, fake_adapters                      # the fakes
from tests.fakes.scenes import diff, diff_many                               # the guide's checkout, grown

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ELEVEN = {"guide/menu.py": 30, "guide/pages.py": 20, "tests/test_menu.py": 12, "tests/test_pages.py": 8}  # 7 + 4
TWELFTH = {"guide/long.py": 450}                                             # one more file of the session
LINE = "!!document.querySelector('#diff-tab .diff-filter')"                  # the filter's line drawn
SHOWN = ("[[...document.querySelectorAll('#diff-tab .diff-index .diff-entry:not([hidden])')].map((e) => e.title), "
         "[...document.querySelectorAll('#diff-tab .diff-files .diff-file:not([hidden])')].map((s) => s.dataset.path)]")
FIELD = "document.querySelector('#diff-tab .diff-filter input')"            # its field


async def served(root: Path):
    """The backend over the fakes: the scene `diff` and four more files (eleven in the first group), in process."""
    adapters = fake_adapters(root, home=FIXTURE_HOME)                        # the fakes, a clock that stands still
    diff.prepare(adapters, root)                                             # the guide's checkout
    diff_many.add(adapters, ELEVEN)                                          # eleven files of its session
    backend = launcher.build(adapters)                                       # the real wiring
    server = TestServer(backend.app, host="127.0.0.1")                       # a free port
    await server.start_server()                                              # serving
    backend.access.port = server.port                                        # the Host check can pass
    await launcher.start(backend)                                            # settings, view, one read of the list
    return backend, server                                                   # ready for a window


async def filter_checks(person, backend) -> dict:
    """Eleven files, then twelve; a part of a path typed in capitals; emptied; letters of the key map typed."""
    seen, page = {}, person.page                                             # what the checks found; the page
    await guide(person, backend, 11)                                         # eleven heads
    seen["eleven"] = await page.eval(LINE)                                   # no line
    diff_many.add(backend.adapters, TWELFTH)                                 # a twelfth file written
    backend.adapters.watch.push(FsEvent(MODIFIED, f"{diff.GUIDE}/guide/long.py"))  # the watcher sees it
    seen["twelve"] = await until(page, f"document.querySelectorAll('#diff-tab .diff-files .diff-head').length === 12 "
                                       f"&& {LINE}", 20)                     # the line, above the index
    seen["order"] = await page.eval("[...document.querySelector('#diff-tab .diff-scroll').children].slice(0, 3)"
                                    ".map((e) => e.className)")              # summary, filter, index
    await person.shot("diff-filter-01-line")                                 # the evidence
    await page.eval(COMMAND.format("setting", '{"name": "quick_commands", "value": "always"}'))  # the key line stands
    await page.eval(COMMAND.format("fold", "{}"))                            # both wings; the keys go to the list
    await until(page, "document.activeElement.id === 'sessions'")            # as they do whenever it comes back
    await page.eval(f"({FIELD}.focus(), 1)")                                 # the field has the keys
    seen["keys"] = await until(page, f"(w => w === {json.dumps(TERMINAL)} && document.activeElement === {FIELD} && w)"
                                     f"({WORDS})", 5.0)                      # its words, the keys in the field
    await page.eval(COMMAND.format("fold", "{}"))                            # folded, as it was
    await until(page, "window.__ade.state().view.wings.length === 0 && document.getElementById('bar').hidden")
    await page.eval(f"({FIELD}.focus(), 1)")                                 # the field again, whoever got the keys
    await page.eval(CLEAR)                                                   # nothing sent from here
    await person.type("TESTS/TEST_")                                         # a part of a path, in capitals
    seen["typed"] = await until(page, f"(([e, s]) => e.length === 4 && [e, s])({SHOWN})")  # four left
    await person.shot("diff-filter-02-typed")                                # the evidence
    for _ in "TESTS/TEST_":                                                  # emptied, key by key
        await person.key("Backspace")
    seen["emptied"] = await until(page, f"(([e, s]) => e.length === 12 && [e.length, s.length])({SHOWN})")
    await person.type("fonds")                                               # f, o, n, d, s: each a key of the map
    seen["letters"] = await until(page, f"{FIELD}.value.length === 5 && [{FIELD}.value, {SENT}, "
                                        f"window.__ade.state().view.selected, document.getElementById('panel').hidden, "
                                        f"window.__ade.state().view.wings]")  # typed, nothing run
    return seen                                                              # for the assertions


def test_the_filter_from_twelve_files_keeps_its_keys(tmp_path, request):
    """The filter's checks, with their values written out (the scene's made-up checkout)."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        backend, server = await served(tmp_path / "app")                     # in process
        code = new_code(backend.access, backend.adapters.clock.monotonic())  # the window's address
        person = AutoPerson(f"http://127.0.0.1:{server.port}/{code}", evidence, tmp_path / "chrome-profile")
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await filter_checks(person, backend)                      # the checks
        finally:
            await person.stop()                                              # Chrome ends
            await launcher.stop(backend)                                     # the poll and the pty
            await server.close()                                             # the server ends
    seen = asyncio.run(body())
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a filter line under twelve files, or none from twelve on (the threshold is pushed: 12).
    assert seen["eleven"] is False and seen["twelve"] is True
    assert seen["order"] == ["diff-summary", "diff-filter", "diff-index"]    # one line above the index
    # Catches: a filter by case, by the start of the path only, or that leaves the heads unfiltered.
    four = ["tests/test_build.py", "tests/test_links.py", "tests/test_menu.py", "tests/test_pages.py"]
    assert seen["typed"] == [four, four]                                     # the entries and the heads, in order
    assert seen["emptied"] == [12, 12]                                       # all back
    # Catches: a letter of the key map run as a command (`s` stops the session) and lost from the field.
    value, sent, selected, panel_hidden, wings = seen["letters"]             # after «fonds»
    assert value == "fonds" and sent == [] and selected == "0000000d" and panel_hidden is True and wings == []
