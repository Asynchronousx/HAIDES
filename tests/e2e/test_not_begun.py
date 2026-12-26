"""A session whose CLI asks whether the folder is trusted, HAIDES closed or killed at that moment, and opened again: the
real backend over the real adapters, a made-up CLI that asks as the real ones do (`tests/programs/made_up_asker.py`), in
headless Chrome. No coding CLI of the person's is run.

N1. The question stands in the terminal, the row needs approval. HAIDES ends.
N2. At its next start the row is there, selected, and says that it had not begun; its card says how it goes on; nothing
    was run.
N3. Enter on the row: the CLI asks again. A yes: the prompt is sent, once, and the row says that its turn is over.
N4. At the start after that it is a session as any other: opened by its id, with no prompt.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_not_begun.py [--shots DIR]
"""
import asyncio                                                               # the backend and the browser on one loop
import json                                                                  # what happened to the CLI
import os                                                                    # a kill
import signal                                                                # with no word to anybody
import sys                                                                   # the interpreter of this run
import tempfile                                                              # short names: there are sockets in them
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from ade import launcher                                                     # the host it is served on
from ade.api.access import new_code                                          # the window's one-time code
from ade.model.source import own_row                                         # a row as its source knows it
from ade.usecases.commands.table import PAGE_CALLER                          # the person's commands
from tests.contract import test_lead_whole                                   # the real backend
from tests.e2e.cdp import CTRL                                               # the reserved chord's modifier
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PROGRAMS = Path(__file__).parents[1] / "programs"                            # the made-up CLIs
PROMPT = "mend the bill"                                                     # the person's first words
ROW = "window.__ade.state().rows.find((r) => r.name === 'mend the bill')"    # their session
SAYS = f"(({ROW} || {{}}).words || '').split(' · ')[0]"                         # what its row says first
TITLE = "(document.querySelector('#pane .pane-card-title, .pane-card-title') || {}).textContent"  # the pane's card


class App(test_lead_whole.App):
    """The backend with the CLI that asks, on whatever an earlier run has left in its folders."""

    def __init__(self, folder: Path):
        """Built; nothing is run."""
        super().__init__(folder)
        (folder / "bin" / "asker").unlink(missing_ok=True)
        (folder / "bin" / "asker").symlink_to(PROGRAMS / "made_up_asker.py")
        clis = self.home / ".config" / "haides" / "clis"
        (clis / "asker.toml").write_text((PROGRAMS / "asker.toml").read_text(encoding="utf-8"), encoding="utf-8")
        self.happened = self.home / ".asker" / "happened"

    async def begin(self) -> "App":
        """Its account is there from the first run on."""
        await self.__aenter__()
        await self.backend.table.call("account-add", {"cli": "asker"}, PAGE_CALLER)
        return self

    def told(self, what: str) -> list:
        """Each thing of that kind that happened to the CLI, in every run."""
        lines = self.happened.read_text(encoding="utf-8").splitlines() if self.happened.exists() else []
        return [one[what] for one in map(json.loads, lines) if what in one]


async def looks(app: App, evidence: Path, profile: Path) -> AutoPerson:
    """A person at the window, the list open."""
    code = new_code(app.backend.access, app.backend.adapters.clock.monotonic())
    person = AutoPerson(f"http://{launcher.HOST}:{app.backend.access.port}/{code}", evidence, profile)
    await person.start()
    assert await person.wait_ready()
    return person


async def lists(person) -> None:
    """The list of sessions is open."""
    if await person.page.eval("document.getElementById('bar').hidden"):
        await person.key("q", CTRL)
        await until(person.page, "!document.getElementById('bar').hidden")


async def first_run(folder: Path, tmp_path: Path, evidence: Path, killed: bool) -> dict:
    """N1."""
    app, seen = await App(folder).begin(), {}
    person = await looks(app, evidence, tmp_path / "chrome-1")
    try:
        started = await app.does("start", folder=str(app.work), prompt=PROMPT, source="asker")
        await until(person.page, f"{SAYS} === 'needs approval'", 15.0)
        assert await person.wait_screen(lambda text: "Do you trust" in text)
        await lists(person)
        await person.shot("1-asks")
        await asyncio.sleep(1.0)                                             # written half a second after a word
        seen |= {"key": started["key"], "closing": await person.page.eval("window.__ade.state().closing || []")}
    finally:
        await person.stop()
        if killed:
            print(json.dumps(seen), flush=True)
            os.kill(os.getpid(), signal.SIGKILL)
        await app.__aexit__()
    return seen


async def second_run(folder: Path, tmp_path: Path, evidence: Path) -> dict:
    """N2 and N3."""
    app = await App(folder).begin()
    person = await looks(app, evidence, tmp_path / "chrome-2")
    page, seen = person.page, {}
    try:
        await until(page, f"!!{ROW}", 15.0)
        await lists(person)
        await asyncio.sleep(1.5)                                             # whatever a start opens by itself
        seen["row"] = await page.eval(f"(({{ key, name, words, orange, hint }}) => ({{ key, name, words, orange, hint "
                                      f"}}))({ROW})")
        seen["starts"] = app.told("start")
        await app.does("select", session=seen["row"]["key"])
        await until(page, f"{TITLE} === 'Not begun yet'")
        await person.shot("2-again")
        await click_row(person, seen["row"]["key"])
        await until(page, f"{SAYS} === 'needs approval'", 15.0)              # N3
        seen["asked"], seen["sent before the yes"] = len(app.told("asks")), app.told("sent")
        assert await person.wait_screen(lambda text: "Do you trust" in text)
        await page.eval("(document.querySelector('#term textarea').focus(), 1)")
        await person.key("Enter")
        assert await person.wait_screen(lambda text: f"You said {PROMPT}" in text)
        await until(page, f"{ROW}.tone !== 'orange' && !['needs approval', 'working'].includes({SAYS})", 15.0)
        await person.shot("3-answered")
        await asyncio.sleep(2.0)                                             # its id is looked for in its list
        seen["sent"], seen["keys"] = app.told("sent"), app.told("key")
        seen["file"] = (app.home / ".local/share/haides/held-asker.json").read_text(encoding="utf-8")
    finally:
        await person.stop()
        await app.__aexit__()
    return seen


async def third_run(folder: Path) -> list:
    """N4."""
    app = await App(folder).begin()
    try:
        row = next(row for row in app.backend.sessions.rows() if row.name == PROMPT)
        await app.backend.sources.of(row.key).view(own_row(row))             # as a press on it does
        await asyncio.sleep(2.0)
        return [app.told("start")[-1], app.told("sent")]
    finally:
        await app.__aexit__()


@pytest.mark.parametrize("killed", [False, True])
def test_the_question_the_end_of_haides_and_the_same_question_again(tmp_path, request, killed):
    """N1 to N4, once with HAIDES closed in order and once with its process killed."""
    # Catches: finding A4: the row, its prompt and all, gone with the window; a prompt sent with no yes, or twice.
    shots = request.config.getoption("--shots")
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"
    with tempfile.TemporaryDirectory(prefix="hn", ignore_cleanup_errors=True) as name:
        folder = Path(name)
        first = asyncio.run(killed_run(folder, tmp_path, evidence) if killed else
                            first_run(folder, tmp_path, evidence, False))
        second = asyncio.run(second_run(folder, tmp_path, evidence))
        third = asyncio.run(third_run(folder))
    print(f"seen: {json.dumps([first, second, third], ensure_ascii=False)}")  # every value, before any is judged
    assert first["closing"] == []                                            # nothing is lost, so nobody is asked
    assert second["row"] == {"key": first["key"], "name": PROMPT, "words": "not begun yet", "orange": False,
                             "hint": "not begun yet: ↵ or a click starts it again with the same first prompt"}
    assert second["starts"] == [["--", PROMPT]]                              # the one of the first run
    assert (second["asked"], second["sent before the yes"]) == (2, [])
    assert second["sent"] == [PROMPT] and second["keys"] == ["\r"]           # and no key but the person's
    assert '"first"' not in second["file"]
    assert third[0][0] == "--session" and third[1] == [PROMPT]


async def killed_run(folder: Path, tmp_path: Path, evidence: Path) -> dict:
    """The first run in a process of its own, which kills itself."""
    code = ("import asyncio, sys, pathlib; from tests.e2e.test_not_begun import first_run; "
            "asyncio.run(first_run(*map(pathlib.Path, sys.argv[1:4]), True))")
    run = await asyncio.create_subprocess_exec(
        sys.executable, "-c", code, str(folder), str(tmp_path), str(evidence), stdout=asyncio.subprocess.PIPE,
        cwd=str(Path(__file__).parents[2]))
    said, _ = await asyncio.wait_for(run.communicate(), 90)
    assert run.returncode == -signal.SIGKILL, said
    return json.loads(said.decode().splitlines()[-1])
