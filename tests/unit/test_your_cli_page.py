"""`docs/your-cli.md`, the page for whoever makes a CLI, held to the code it speaks of: every key of a description, the
examples, the states, and the two reports as the page's own Python writes them.
"""
import os                                                                    # the token's variable
import re                                                                    # the parts of the page
import time                                                                  # the instant of a report
from pathlib import Path                                                     # files

from ade.model.cli_check.examples import EXAMPLES                            # every key there is
from ade.model.cli_check import listed                                       # the lines of the check of a list
from ade.model.cli_check.findings import WHAT                                # and of any other
from ade.model import cli_sessions                                           # the reader of a list of its own
from ade.model.cli_description import parse                                  # the reader of a description
from ade.model.terminal import program_resume, program_status, stream        # the readers of what a program tells
from ade.model.terminal.program_status import KINDS, STATES, Records         # what it can say

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
PAGE = (REPO / "docs" / "your-cli.md").read_text(encoding="utf-8")           # under test
PROGRAMS = REPO / "tests" / "programs"                                       # the CLI that is made up, and its files
TOKEN = "dummy-token-replace-me"                                             # a terminal's, made up as well


def fenced(kind: str) -> "list[str]":
    """The page's examples of one kind."""
    return re.findall(rf"```{kind}\n(.*?)\n[ ]*```", PAGE, re.DOTALL)


def part(heading: str) -> str:
    """What stands under a heading, up to the next one."""
    return re.search(rf"^#+ {re.escape(heading)}\n(.*?)(?=^#|\Z)", PAGE, re.DOTALL | re.MULTILINE)[1]


def test_every_key_of_the_file_stands_in_its_own_table():
    """Each once, under the name of its table, and none that the app does not know."""
    # Catches: a key that is added to the app and told to nobody; one that is renamed, and refused as the page has it.
    tables = dict.fromkeys(key.rpartition(".")[0] for key in EXAMPLES)       # the top, then each table
    told = [f"{table}.{key}".strip(".") for table in tables
            for key in re.findall(r"^\| `([a-z_]+)` \|", part(f"`[{table}]`" if table else "At the top"), re.MULTILINE)]
    assert sorted(told) == sorted(EXAMPLES)


def test_its_files_can_be_used_as_they_stand():
    """The first one starts a CLI and no more; the two whole ones are the made-up CLI's own, letter for letter."""
    # Catches: an example that the app refuses, or one that has gone another way than the program it describes.
    first, lists, whole = (re.sub(r"^ {3}", "", one, flags=re.MULTILINE) for one in fenced("toml"))
    assert parse(first, "madeup").start == () and parse(first, "madeup").resume is None
    assert whole == (PROGRAMS / "madeup.toml").read_text(encoding="utf-8").strip() and parse(whole, "madeup").server
    assert lists == (PROGRAMS / "madeup-lists.toml").read_text(encoding="utf-8").strip()


def test_its_answer_is_read_as_the_page_says():
    """The example of a list, with the file beside it: every entry a session, each thing in its place."""
    # Catches: an answer copied from here into a CLI, of which HAIDES can read nothing.
    by = parse((PROGRAMS / "madeup-lists.toml").read_text(encoding="utf-8"), "madeup-lists").sessions
    answer, = fenced("json")
    (waits, stopped), bad = cli_sessions.sessions_in(answer, by)
    assert not bad and (waits.name, waits.state, waits.waiting_for) == ("tidy the imports", "blocked",
                                                                        "permission prompt")
    assert waits.waiting_since * 1000 - waits.started_at == 60_000 and waits.pid == 41370
    assert (stopped.state, stopped.pid, stopped.waiting_for) == ("stopped", None, None)


def test_every_word_for_a_state_stands_in_its_table():
    """All that `states` can give, and no other."""
    # Catches: a word that the app refuses, or one that nobody was told of.
    words = [re.findall(r"`([a-z]+)`", row) for row in
             re.findall(r"^\| (`.+?) \|", part("Or list your sessions yourself"), re.MULTILINE)]
    assert sorted(sum(words, [])) == sorted(cli_sessions.STATES)


def test_what_its_python_writes_is_what_the_app_reads(monkeypatch, capsys):
    """Copied out of the page and run: a state, a title, and a way back that counts."""
    # Catches: a report that no terminal takes, copied from here into a CLI; a token left for every command it runs.
    monkeypatch.setenv(program_resume.TOKEN_NAME, TOKEN)
    monkeypatch.chdir(REPO)
    code, = fenced("python")
    exec(compile(code, "your-cli.md", "exec"), space := {})                  # as a CLI would hold it
    assert program_resume.TOKEN_NAME not in os.environ
    space["say"]("blocked", kind="permission", title="Größe: a & b")
    space["comes_back_with"]("madeup", "--session", "1a2b3c4d")
    found, held = stream.read(b"", capsys.readouterr().out.encode())
    said, = program_status.apply(Records(), found).kept
    assert (said.state, said.kind, said.title) == ("blocked", "permission", "Größe: a & b") and not held
    back, = program_resume.apply(program_resume.Resumes(), found, TOKEN, time.time(), os.name == "nt").kept
    assert (back.pid, back.argv, back.cwd) == (os.getpid(), ("madeup", "--session", "1a2b3c4d"), str(REPO))


def test_every_state_it_lists_is_one_the_app_knows():
    """All of them, and each kind of a wait, as they are written there."""
    # Catches: `state=waiting`, which every terminal ignores.
    listed = re.findall(r"^\| `(state=[^`]+)` \|", part("Say what it is doing"), re.MULTILINE)
    found, _ = stream.read(b"", b"".join(b"\x1b]7501;" + one.encode() + b"\x1b\\" for one in listed))
    read = [program_status.apply(Records(), [one]).kept for one in found]    # each alone; `clear` leaves none
    assert {one[0].state for one in read if one} == {*STATES} and read.count(()) == listed.count("state=clear") == 1
    assert {one[0].kind for one in read if one} - {None} == {*KINDS}


def test_each_check_is_shown_with_all_its_lines():
    """What it asks of a CLI, and of one with a list, in the order it prints them."""
    # Catches: a page that promises a line the check has not, or leaves one out.
    for heading, lines in (("The check", WHAT), ("The check of a list", listed.WHAT)):
        shown = re.findall(r"^    (?:yes|no ) +(.+?)(?: \(.*?\))?: ", part(heading), re.MULTILINE)
        assert shown == [*lines], heading
