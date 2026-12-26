"""Every path in a source's answer is in the one form of a path (`model.path_form.inner`), whichever way the CLI wrote
it: the port's own promise (`adapters/source_port`), kept by Claude Code's source over the fakes. Its list, its
transcripts, a subagent's, how a past conversation began, its own folder, the program a start would run. Nothing is run.
"""
import asyncio                                                               # the port's coroutines
from pathlib import Path                                                     # the config folder

from ade.adapters.sources import sources                                     # the one place they are built
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the systems' names
from ade.model.source import DEFAULT                                         # Claude Code's id
from tests.fakes.claude_cli import FakeClaudeCli                             # the list and the program, scripted
from tests.fakes.transcript_reader import FakeTranscriptReader               # transcripts in memory
from tests.usecases.changes_rig import edit, jsonl                           # a recorded Write call; its lines
from tests.usecases.rig import entry                                         # a made-up entry
from tests.usecases.third_rig import A, APP, HOME, SID, SIDE, ThirdEnv, back  # that system's folders
from tests.usecases.worked_rig import worked                                 # a call with its result

PROGRAM = f"{HOME}/.local/share/claude/versions/2.1.353"                     # as Claude Code installs one
DRAWN = "c:\\Users\\made\\app\\src\\a.py"                                    # the same file as below, its drive small


def built(root: Path, *host: str):
    """Claude Code behind the port as the launcher builds it, told the system (or not), and what its files hold: a row,
    two calls on one file written two ways, one of them with its result, and a subagent in another checkout."""
    cli, reader = FakeClaudeCli(), FakeTranscriptReader()                    # scripted; in memory
    cli.entries, cli.installed = [entry(A, cwd=back(APP))], back(PROGRAM)    # as that system writes them
    calls = [edit(back(f"{APP}/src/a.py"), back(APP)), edit(DRAWN, "/c/Users/made/app"),  # one file, one folder
             *({**line, "cwd": back(APP)} for line in worked("t1", "Edit", DRAWN))]  # and once more, with its result
    asked = {"type": "user", "cwd": back(APP), "message": {"role": "user", "content": "made-up words"}}  # a prompt
    path = reader.write(SID, jsonl(asked, *calls))                           # the conversation
    reader.add_subagent(path, "a1", jsonl(edit(back(f"{SIDE}/b.py"), back(SIDE))))  # its helper, in another checkout
    env = ThirdEnv(root, home=Path(back(HOME)))                              # the home and the config folder there
    return sources(cli, env, reader, None, *host)[DEFAULT]                   # the default source


async def answers(source) -> dict:
    """Each path the source gives, by where it stands."""
    history = source.conversations                                           # its history
    listed, said = await source.read_rows(), await history.read(SID)         # the list; the conversation
    helper, = await history.subagents(SID)                                   # its one subagent
    theirs, past = await history.read(SID, None, helper), (await history.past(1)).found[0]  # what it did; the newest
    return {"row": listed.rows[0].cwd, "raw": listed.rows[0].raw["cwd"], "installed": listed.installed,
            "edited": said.edited, "worked": said.worked, "folders": said.folders,
            "helper": (theirs.edited, theirs.folders), "began": (await history.opening(past)).cwd,
            "own": history.own_folders()}                                    # each as the port gives it


def test_every_path_of_an_answer_is_in_the_one_form(tmp_path):
    # Catches: a path handed on as Claude Code wrote it, which no rule behind the port finds under a checkout, or one
    # file given twice because two calls spelled it differently; or the entry itself changed, which is kept as written.
    assert asyncio.run(answers(built(tmp_path, WINDOWS))) == {
        "row": APP, "raw": back(APP), "installed": PROGRAM, "edited": (f"{APP}/src/a.py",),
        "worked": (f"{APP}/src/a.py",), "folders": (APP,), "helper": ((f"{SIDE}/b.py",), (SIDE,)), "began": APP,
        "own": (f"{HOME}/.claude/projects",)}                                # each once, in the one form


def test_the_first_two_systems_give_a_path_as_it_is_written(tmp_path):
    # Catches: a file whose name holds a backslash, which is a letter of a name there, read as two folders; or a
    # source that is told no system reading its paths as another's.
    for host in ((), (LINUX,), (MACOS,)):                                    # not told, and each of the two
        found = asyncio.run(answers(built(tmp_path, *host)))                 # the same files
        assert found["row"] == found["raw"] == found["began"] == back(APP) and found["installed"] == back(PROGRAM), host
        assert found["edited"] == (back(f"{APP}/src/a.py"), DRAWN) and found["worked"] == found["edited"], host
        assert found["folders"] == (back(APP), "/c/Users/made/app"), host    # each as recorded
