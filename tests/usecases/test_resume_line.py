"""What a person types to go on with a session in a terminal of their own (`typed` of every source, pushed with its row
as `resume_line`): the program that keeps the session, in its folder, with an added account's own folder named. Every
line is written out here; a real shell runs those of the first two systems.
"""
import asyncio                                                               # a source is read in a loop
import subprocess                                                            # a real shell
from dataclasses import replace                                              # a row in another state

import pytest                                                                # one case a system

from ade.adapters.claude.source import ClaudeSource                          # Claude Code behind the port
from ade.adapters.sources import sources                                     # built as the launcher builds it
from ade.model.claude.entry import row_from_entry                            # a session as Claude Code lists it
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # whose shell
from ade.model.source import DEFAULT, LINE, Capabilities, Source             # the usual one; another CLI
from ade.model.state import row_state, with_source                           # a row as pushed
from ade.model.typed_line import in_folder, with_folder                      # under test
from tests.fakes.claude_cli import FakeClaudeCli                             # a `claude` that is not run
from tests.fakes.env import FakeEnv                                          # the app's folders
from tests.fakes.transcript_reader import FakeTranscriptReader               # no conversations
from tests.usecases.held_source_rig import KEPT                              # a session that the app kept
from tests.usecases.held_source_rig import Rig as Held                       # a CLI whose terminals the app keeps
from tests.usecases.test_listed_source import ONE                            # an entry of its list
from tests.usecases.test_listed_source import Rig as Listed                  # one that lists its sessions itself

TALK = "00000000-0000-4000-8000-00000000000a"                                # a conversation
LIVE = row_from_entry({"id": "0000000a", "kind": "background", "cwd": "/home/user/my work", "pid": 4242, "state": "done",
                       "startedAt": 1794508000000, "sessionId": TALK})       # its process runs
GONE = replace(LIVE, pid=None)                                               # stopped, or asleep
OPEN = replace(LIVE, kind="interactive", id=None)                            # in a terminal of the person's


def claude(tmp_path, home: "str | None" = None, host: str = LINUX) -> ClaudeSource:
    """Claude Code on the usual account, or on the one whose folder is `home`."""
    source = sources(FakeClaudeCli(), FakeEnv(tmp_path, config=home), FakeTranscriptReader(), None)[DEFAULT]
    source.source = replace(source.source, home=home)
    source.use_host(host)
    return source


@pytest.mark.parametrize("row, line", [
    (LIVE, "cd '/home/user/my work' && claude attach 0000000a"),
    (GONE, f"cd '/home/user/my work' && claude --resume {TALK}"),
    (OPEN, f"cd '/home/user/my work' && claude --resume {TALK}"),
    (replace(LIVE, cwd="/work"), "cd /work && claude attach 0000000a"),
    (replace(GONE, session_id=None), None), (replace(OPEN, session_id=None), None),  # nothing names it
], ids=["in the background", "stopped", "in a terminal", "a plain folder", "no conversation", "keyed by its process"])
def test_a_session_of_claude_code(tmp_path, row, line):
    # Catches: a line that starts a copy beside a session that runs; one that is looked for in another folder.
    assert claude(tmp_path).typed(row) == line


def test_a_session_of_an_added_account_names_its_folder(tmp_path):
    # Catches: a conversation looked for in the usual account, which has none of that name.
    assert claude(tmp_path, "/home/user/.claude-work").typed(LIVE) == \
        "cd '/home/user/my work' && CLAUDE_CONFIG_DIR=/home/user/.claude-work claude attach 0000000a"
    theirs = replace(LIVE, cwd="C:/Users/me/it's [new]")
    assert claude(tmp_path, "C:/Users/me/.claude-work", WINDOWS).typed(theirs) == (
        "Set-Location -LiteralPath 'C:\\Users\\me\\it''s [new]'; "
        "$env:CLAUDE_CONFIG_DIR='C:\\Users\\me\\.claude-work'; claude attach 0000000a")


@pytest.mark.parametrize("host", [LINUX, MACOS])
def test_a_shell_runs_it_in_the_folder_whatever_that_is_called(tmp_path, host):
    # Catches: a folder's name that ends the line early, or that is run itself.
    folder = tmp_path / "it's a \"$(touch made-up)\"; folder"
    folder.mkdir()
    line = in_folder(str(folder), with_folder("HELD", "/a b", "sh -c 'echo \"$PWD|$HELD\"'", host), host)
    ran = subprocess.run(["sh", "-c", line], cwd="/", capture_output=True, text=True, timeout=20)
    assert (ran.returncode, ran.stdout, ran.stderr) == (0, f"{folder}|/a b\n", "")
    gone = subprocess.run(["sh", "-c", in_folder("/made-up", "echo ran", host)], capture_output=True, timeout=20)
    assert gone.returncode != 0 and gone.stdout == b""                       # nothing runs elsewhere instead


def test_a_session_whose_terminal_the_app_keeps(tmp_path):
    """Its CLI's own `resume` line, once it has said what the session is called there."""
    # Catches: the app's own name for the session, which its CLI has never heard of.
    async def rows(rig):
        rig.store.files[rig.source.source.id] = (KEPT, replace(KEPT, session="1" * 32, id=None))
        await rig.source.load()
        return {row.session_id: rig.source.typed(row) for row in await rig.rows()}
    said = asyncio.run(rows(Held(tmp_path)))
    assert sorted(said.values(), key=str) == [None, "cd /work && madeup resume aaaaaaaa"]
    second = asyncio.run(rows(Held(tmp_path, home="/accounts/two", id="madeup@two")))
    assert "cd /work && MADEUP_HOME=/accounts/two madeup resume aaaaaaaa" in second.values()


def test_a_session_that_its_cli_lists_itself(tmp_path):
    """Its CLI's own `attach` line as long as the list has it; none for one that left: nothing takes it up again."""
    # Catches: a line that is copied, typed, and answered with «no such session».
    rig = Listed(tmp_path)
    rig.lists(ONE % "busy")
    row = asyncio.run(rig.rows())[0]
    assert rig.source.typed(row) == "cd /work && madeup attach a1"
    assert rig.source.typed(replace(row, recorded=True, pid=None)) is None


def test_a_page_is_told_only_where_there_is_one():
    # Catches: a menu line that copies the word «null».
    source, drawn = Source("", "made-up", "Made up", None, Capabilities(LINE)), row_state(LIVE, 1)
    assert with_source(drawn, source, "made-up line")["resume_line"] == "made-up line"
    assert "resume_line" not in with_source(drawn, source, None)
