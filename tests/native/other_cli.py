"""Another coding CLI beside Claude Code in the app that is open, on any system: the made-up one (`world.other`),
described by a file of its person's own. The app's client checks it in the app's own Shell tab, as `docs/your-cli.md`
tells its maker; then it is added as an account, a session of it is started, answers, calls its person, and is there
again in a later life of the app.

The page has no control yet that adds a CLI or starts one of a second account: these two are sent as a click sends a
command. All the rest is done by the page's own controls."""
from __future__ import annotations

import json                                                                  # a key in a page's expression
import os                                                                    # which system this is
import subprocess                                                            # its server, started by its person
from pathlib import Path                                                     # files

from ade.model.cli_check.findings import GOES_ON, VIEW, WHAT                 # the lines of a check
from tests.e2e.pane_page import command                                      # a command, as a click sends it
from tests.e2e.person import AutoPerson                                      # who does it
from tests.e2e.test_window import until                                      # a page's condition
from tests.native import steps                                               # the page's own controls
from tests.native.said import NotSo                                          # what is not so
from tests.native.world import TESTS, World                                  # the person's things

NAME, LABEL = "madeup", "Made up"                                            # as its file has them
CHECK = f"--check-cli {NAME} --prompt 'permission 0.1'"                      # with a prompt that makes it wait, in either shell
HELLO, ALLOWED = f"you said {steps.PROMPT}", "allowed"                       # its words: to the first line, to a yes
# Of the one that runs on the third host (`tests/windows/fake_cli.py`): it keeps no server and has no view of its own.
THIRD = """name = "madeup"
label = "Made up"
program = "madeup"
versions = []

[lines]
start = ["--tells"]
prompt = ["--tells", "--prompt={prompt}"]
resume = ["--tells", "--session", "{id}"]

[id]
from = "report"
shape = "{hex:8}"

[models]
list = ["models"]
read = "lines"
model = ["--model", "{model}"]

[account]
variable = "MADEUP_HOME"
login = ["login"]
status = ["login", "status"]
"""


def described(folder: Path, third: bool) -> None:
    """Its file among the app's settings in `folder`, as its person writes it."""
    (folder / "clis").mkdir(parents=True, exist_ok=True)                     # their own ones
    shipped = TESTS / "programs" / f"{NAME}.toml"                            # of the one that comes with the source
    text = THIRD if third else shipped.read_text(encoding="utf-8")           # which of the two runs here
    (folder / "clis" / f"{NAME}.toml").write_text(text, encoding="utf-8")    # by its name


def lacking(said: str) -> "list[str]":
    """The parts of a check that say no. An error when it did not come to its last line."""
    lines = [line.strip() for line in said.splitlines() if line.startswith(("yes ", "no "))]  # one a part
    if len(lines) != len(WHAT):                                              # it broke off, or never began
        raise NotSo(f"the check has {len(lines)} lines and not {len(WHAT)}: {said[:900]}")  # what it said
    return [what for what, line in zip(WHAT, lines) if line.startswith("no ")]  # in the order they are told


async def checked(person: AutoPerson, world: World, haides: str = "haides") -> str:
    """The check in the Shell tab of the packaged app, where `haides` is a command: all that it prints. Its file is
    written first. From source the tab's command is the client alone, and the check is run as `haides` says."""
    third, file = os.name == "nt", world.home / "check.txt"                  # which shell this is; where the words are kept
    described(world.settings, third)                                         # beside the app's own settings
    keeps = f"Tee-Object -FilePath '{file}'" if third else f"tee '{file}'"   # shown to the person, and kept
    await steps.shell_says(person, f"{haides} {CHECK} 2>&1 | {keeps}")       # typed in the tab, to its end, with its errors
    raw = file.read_bytes()                                                  # PowerShell writes either form
    return raw.decode("utf-16" if raw[:2] == b"\xff\xfe" else "utf-8", "replace")  # its words


def made_ready(world: World, lacks: "list[str]") -> str:
    """What its person does by its own lines before they work in it: they sign in, and they start its server where the
    check says that the app does not. What the lines print."""
    lines = [("login",)]                                                     # nobody was signed in
    if GOES_ON in lacks and os.name != "nt":                                 # the app does not; on the third host it has none
        lines.append(("server", "start"))                                    # as the check tells
    return " · ".join(subprocess.run([str(world.other), *line], capture_output=True, text=True, timeout=30, check=True)
                      .stdout.strip() for line in lines)                     # its own words


async def started(person: AutoPerson, folder: Path, name: str = NAME, label: str = LABEL, home: "Path | None" = None) -> str:
    """It is added as an account, a session of it is started with a first line and shown; its key once it answered.
    `name`, `label`: as its file has them; `home`: a folder of the account's own, where it is not the CLI's usual one."""
    where = {} if home is None else {"folder": str(home)}                    # the CLI's usual one, or the account's own
    said = await command(person.page, "account-add", {"name": label, "cli": name, **where})  # as a person adds an account
    if not said["ok"]:                                                       # refused
        raise NotSo(said["error"])                                           # in the app's words
    return await another(person, folder, label)                              # its first session


async def another(person: AutoPerson, folder: Path, label: str = LABEL) -> str:
    """A session of an account that is there is started with a first line and shown; its key once it answered."""
    said = await command(person.page, "start", {"folder": str(folder), "prompt": steps.PROMPT, "source": label, "select": True})
    if not said["ok"]:                                                       # refused
        raise NotSo(said["error"])                                           # in the app's words
    key = said["result"]["key"]                                              # its row's
    await until(person.page, f"{steps.READY} === {json.dumps(key)}", 30.0)   # its terminal is in the pane
    await shows(person, HELLO)                                               # it answered
    return key                                                               # for its later looks


async def beside(person) -> None:
    """In an app that has not been used: a session of each CLI, the made-up one described and signed in by its person.
    `person` is the one of a system's story."""
    described(person.world.settings, os.name == "nt"), made_ready(person.world, [])  # its file; signed in
    person.key = await steps.session_started(person.page, person.world.folder)  # by the page's form
    person.other = await started(person.page, person.world.folder)           # its row's


async def calls(person: AutoPerson, key: str) -> str:
    """A line that makes it wait: what its row says to the person then."""
    page = person.page                                                       # the app's
    await until(page, f"['done', 'idle'].includes({state(key)})", 20.0)      # its first turn is over
    await steps.pressed(person, "#term")                                     # the keys are the session's
    await person.type("permission")                                          # typed
    await person.key("Enter")                                                # sent
    await until(page, f"{state(key)} === 'blocked'", 20.0)                   # heard by the app
    words = await page.eval(f"document.querySelector({json.dumps(steps.row(key))}).innerText")  # as drawn
    return words.replace("\n", " · ")                                        # on one line


async def allowed(person: AutoPerson, key: str) -> None:
    """The person's yes, typed in the session: it goes on, and its row says so."""
    await person.type("y")                                                   # one key
    await until(person.page, f"{state(key)} === 'done'", 20.0)               # it went on
    await shows(person, ALLOWED)                                             # and says it


def state(key: str) -> str:
    """What a row does, as it was pushed to the page."""
    return f"window.__ade.state().rows.find((row) => row.key === {json.dumps(key)}).state"  # by its key


async def found(person: AutoPerson, key: str) -> None:
    """Its session in a later life of the app: chosen in the list, with what was said in it."""
    await steps.session_shown(person, key)                                   # its row
    for words in (HELLO, ALLOWED):                                           # both turns
        await shows(person, words)                                           # its own screen


async def shows(person: AutoPerson, words: str) -> None:
    """These words are on the terminal's screen."""
    if not await person.wait_screen(lambda text: words in text, 20.0):       # not within the bound
        raise NotSo(f"the made-up CLI does not say {words!r}: {await person.screen()!r}")  # what is there


def lacks_only(lacks: "list[str]") -> None:
    """What may be missing on some system: the start of a server by the app, a view of all sessions."""
    if wrong := [what for what in lacks if what not in (GOES_ON, VIEW)]:     # something else
        raise NotSo(f"the check says no to: {wrong}")                        # said


# ---- its part of a system's story: `person` is the one of `story_macos.py` or `story_windows.py` ----
async def lived(person, haides: str = "haides") -> None:
    """In the first life of a window: checked, made ready, a session of it beside the first one, which is shown again."""
    story = person.story                                                     # what is said
    with story.step("the Shell tab checks another coding CLI: what the app can do with it here"):  # nothing is in the list
        story.fact("haides --check-cli", said := await checked(person.page, person.world, haides))  # line by line
        lacks_only(lacks := lacking(said))                                   # what may be missing on some system
        story.fact("made ready by its person", made_ready(person.world, lacks))  # its own lines
    with story.step("a session of that CLI is started beside the first, answers and calls its person"):  # as any other
        person.other = await started(person.page, person.world.folder)       # its row's
        story.fact("its row while it waits", await calls(person.page, person.other))  # what the list says
        await person.both("another-cli")                                     # as it waits
        await allowed(person.page, person.other)                             # it goes on
        await steps.session_shown(person.page, person.key)                   # the first one again


async def there(person) -> None:
    """In a later life: its session is there, with what was said in it; the first one is shown again."""
    if not person.other:                                                     # it never began
        return                                                               # said above
    with person.story.step("the session of the other CLI is there as well, with what was said in it"):  # by its row
        await found(person.page, person.other)                               # its own screen
        await person.both("another-cli-again")                               # as it was
        await steps.session_shown(person.page, person.key)                   # the first one again
