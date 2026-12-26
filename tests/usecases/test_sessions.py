"""`usecases/sessions`: one poll pushes the rows, «n need you» and the folders' table; a failed or misshapen list is
said raw, never as an empty list shown as true; the poll's two speeds; the first-prompt wait read from the transcript.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # a prompt line
from pathlib import Path                                                     # a made-up home

from ade import launcher                                                     # the real wiring, over a home of a case's
from ade.model.command_line import (CliError, CliResult, CommandLine,        # failures as the adapter raises them
                                    ListShapeError)
from ade.model.view import select                                            # the selection
from tests.fakes.app import fake_adapters                                    # a fake for every adapter
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes

HOME_LINE = ("claude", "agents", "--json", "--all")                          # the list's line


def test_poll_reads_the_list_from_home_and_pushes_rows_need_you_and_folders(tmp_path):
    """Rows newest first by their first start, numbered; orange ones counted; the selected row's folder
    first in the table."""
    async def body():
        rig = Rig(tmp_path, [entry("0000000a"), entry("0000000b", state="blocked", status="waiting",
                                                       waitingFor="input needed", cwd="/home/user/project-2"),
                             interactive()])                                 # done, asks a question, interactive
        rig.hub.apply(lambda v: select(v, "0000000a"))                       # A selected
        await rig.sessions.poll_once()                                       # one read
        assert rig.cli.lines[-1].argv == HOME_LINE and rig.cli.lines[-1].cwd == str(tmp_path / "home")  # from home
        state = rig.hub.state()                                              # what pages draw
        assert [(r["key"], r["number"], r["words"]) for r in state["rows"]] == [
            ("sid:00000000-0000-4000-8000-0000000000b1", 1, "open in another terminal"),
            ("0000000b", 2, "asks a question"), ("0000000a", 3, "")]  # at rest: no words
        assert state["need_you"] == 1 and state["rows_problem"] is None      # one orange row
        assert state["panels"]["folders"] == [  # the selected's first; shown as written (the rig's home is elsewhere)
            {"path": "/home/user/project-1", "shown": "/home/user/project-1"},
            {"path": "/home/user/project-2", "shown": "/home/user/project-2"}]
    asyncio.run(body())


def counting(fs) -> "list[str]":
    """Every path the fake disk is asked to resolve, in order; its answers unchanged."""
    asked, real = [], fs.resolve                                             # the record; the fake's own resolve
    async def resolve(path: str) -> str:
        """Recorded, then answered by the fake."""
        asked.append(path)                                                   # one more question to the disk
        return await real(path)                                              # as the fake answers
    fs.resolve = resolve                                                     # what the use cases call
    return asked                                                             # read by the test


def shown_backend(root: Path, home: str, entries: "list[dict]", folders: "tuple[str, ...]"):
    """The real wiring over the fakes, with the home `home` as the environment gives it, `/home` a link to
    `/var/home` on the fake disk (as on this machine), `folders` existing there; and the paths the disk was asked."""
    adapters = fake_adapters(root, home=Path(home))                          # the home of the case
    adapters.cli.entries = entries                                           # the list
    adapters.fs.add_link("/home", "/var/home")                               # `/home` → `/var/home`
    for folder in folders:                                                   # what exists on the fake disk
        adapters.fs.add_dir(folder)                                          # under `/var/home`
    return launcher.build(adapters), counting(adapters.fs)                   # built; the record of resolves


def test_rows_and_folders_are_shown_from_the_home_and_from_the_home_resolved(tmp_path):
    """The home as given is a link's spelling (`/home/user`): a row there and a row under the same home resolved
    on disk (`/var/home/user`) are both shown `~/…`, the home itself `~`; a look-alike folder and one outside are
    shown as written; the real paths stay in `cwd` and `path`. Nothing is resolved per row per poll: a second and
    a third poll ask the disk nothing (the home and each folder under no home are kept by `Sessions`, the checkout's
    folder by C's `Changes`, which resolves through the same fake disk, so the two cannot be told apart here)."""
    async def body():
        rows = [entry("0000000a", cwd="/var/home/user/project-1"), entry("0000000b", cwd="/home/user/project-2"),
                entry("0000000c", cwd="/home/user"), entry("0000000d", cwd="/home/username/x"),
                entry("0000000e", cwd="/srv/elsewhere")]                     # every case of the rule
        backend, asked = shown_backend(tmp_path, "/home/user", rows, ("/var/home/user/project-1",))
        backend.hub.apply(lambda v: select(v, "0000000b"))                   # its folder first in the table
        await backend.sessions.poll_once()                                   # one read: the home, the folders, the follow
        first = list(asked)                                                  # what the first poll asked the disk
        await backend.sessions.poll_once()                                   # and another
        await backend.sessions.poll_once()                                   # and a third
        state = backend.hub.state()                                          # what pages draw
        shown = {"/var/home/user/project-1": "~/project-1", "/home/user/project-2": "~/project-2", "/home/user": "~",
                 "/home/username/x": "/home/username/x", "/srv/elsewhere": "/srv/elsewhere"}  # cwd → as read
        assert {r["cwd"]: r["cwd_shown"] for r in state["rows"]} == shown    # each row, its real cwd kept
        folders = state["panels"]["folders"]                                 # the new-session panel's table
        assert folders[0] == {"path": "/home/user/project-2", "shown": "~/project-2"}  # the selected's
        assert {f["path"]: f["shown"] for f in folders} == shown             # the path sent, the form drawn
        assert asked == first and first[0] == "/home/user"                   # the home first; later polls ask nothing
        # Catches: a resolve per row per poll (the home, a folder under no home, or the checkout read again)
    asyncio.run(body())


def test_a_folder_written_through_the_link_is_resolved_once_and_shown_under_the_home(tmp_path):
    """The home as given is the resolved one (`/var/home/user`, as on this machine) and a row's folder is written
    through the link (`/home/user/…`): the folder is resolved on disk once and shown `~/…`; two polls ask once."""
    async def body():
        rows = [entry("0000000a", cwd="/home/user/project-2"), entry("0000000b", cwd="/var/home/user/project-1")]
        backend, asked = shown_backend(tmp_path, "/var/home/user", rows,
                                       ("/var/home/user/project-1", "/var/home/user/project-2"))  # both exist
        await backend.sessions.poll_once()                                   # one read: the home, the folders, the follow
        first = list(asked)                                                  # what the first poll asked the disk
        await backend.sessions.poll_once()                                   # and another
        await backend.sessions.poll_once()                                   # and a third
        state = backend.hub.state()                                          # what pages draw
        assert {r["cwd"]: r["cwd_shown"] for r in state["rows"]} == {"/home/user/project-2": "~/project-2",
                                                                       "/var/home/user/project-1": "~/project-1"}
        assert {f["path"]: f["shown"] for f in state["panels"]["folders"]} == {
            "/home/user/project-2": "~/project-2", "/var/home/user/project-1": "~/project-1"}  # the path kept as listed
        assert sorted(asked) == ["/home/user/project-2", "/var/home/user"]   # the home, and the one folder, once each
    asyncio.run(body())


def test_a_failed_list_is_said_raw_and_shows_no_row_as_true(tmp_path):
    """The command failed: `rows_problem` holds its message and output; no row of an older read is kept."""
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        await rig.sessions.poll_once()                                       # read once
        line = CommandLine(HOME_LINE, str(tmp_path / "home"))                # as the adapter would name it
        rig.cli.list_error = CliError("`claude agents --json --all` failed with exit code 1: made-up error",
                                      CliResult(line, 1, "", "made-up error"))  # the next read fails
        await rig.sessions.poll_once()                                       # read again
        state = rig.hub.state()                                              # what pages draw
        assert state["rows"] == [] and state["need_you"] == 0                # nothing shown as true
        assert state["rows_problem"] == {"kind": "list", "raw": "made-up error",
                                         "message": "`claude agents --json --all` failed with exit code 1: made-up error"}
        assert rig.sessions.problem() == state["rows_problem"]               # what `Lifecycle.delete` asks
        rig.cli.list_error = ListShapeError("printed no JSON", CliResult(line, 0, "<html>", ""))  # another shape
        await rig.sessions.poll_once()
        assert rig.hub.state()["rows_problem"] == {"kind": "shape", "message": "printed no JSON", "raw": "<html>"}
        rig.cli.list_error = None                                            # it reads again
        await rig.sessions.poll_once()
        assert rig.hub.state()["rows_problem"] is None and len(rig.hub.state()["rows"]) == 1
    asyncio.run(body())


def test_a_misshapen_entry_is_shown_raw_and_the_others_listed(tmp_path):
    """An entry of an unknown state is never read as a default: it is the problem, raw; the others are listed."""
    async def body():
        odd = entry("0000000c", state="sleeping")                            # a state this version does not know
        rig = Rig(tmp_path, [entry("0000000a")])                             # the good one first: a whole read
        await rig.sessions.poll_once()                                       # makes it own (the own rule)
        rig.cli.entries = [entry("0000000a"), odd]                           # one good, one not
        await rig.sessions.poll_once()                                       # one read
        state = rig.hub.state()                                              # what pages draw
        assert [r["key"] for r in state["rows"]] == ["0000000a"]             # the good one
        assert state["rows_problem"]["kind"] == "shape"                      # said
        assert state["rows_problem"]["message"].startswith("1 of 2 entries could not be read: state 'sleeping'")
        assert json.loads(state["rows_problem"]["raw"]) == odd               # the entry as written
    asyncio.run(body())


def test_first_prompt_wait_is_calm_only_when_the_transcript_says_so(tmp_path):
    """Blocked with nothing named: «waiting for your first prompt» (not orange) while no prompt is in the
    transcript; «needs you» (orange) once one is; the transcript is read only for such a row."""
    async def body():
        blocked = entry("0000000a", state="blocked", status="waiting")       # nothing named in waitingFor
        rig = Rig(tmp_path, [blocked])                                       # one session
        await rig.sessions.poll_once()                                       # no transcript yet
        row = rig.hub.state()["rows"][0]                                     # its row
        assert (row["words"], row["orange"], rig.hub.state()["need_you"]) == ("waiting for your first prompt", False, 0)
        prompt = {"type": "user", "message": {"role": "user", "content": "made-up text"}}  # a typed prompt
        rig.transcripts_reader.write(blocked["sessionId"], json.dumps(prompt).encode() + b"\n")
        await rig.sessions.poll_once()                                       # read again
        row = rig.hub.state()["rows"][0]                                     # its row
        assert (row["words"], row["orange"], rig.hub.state()["need_you"]) == ("needs you", True, 1)
    asyncio.run(body())


def test_poll_on_the_clock_at_two_speeds_and_the_caller_kept(tmp_path):
    """Every 2 s while visible, and while hidden under the default `notify` (`all`: a notification comes
    within one visible interval); every 10 s when hidden with `notify` set to `off` before the hide; at once when
    visible again; stop cancels; a row started by an outside caller shows its caller."""
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        reads = lambda: sum(1 for name, _cwd in rig.cli.calls if name == "list_raw")  # how many reads
        rig.sessions.start()                                                 # on the clock
        await rig.clock.advance(4.0)                                         # two intervals of 2 s
        assert reads() == 2                                                  # visible: 2 s
        rig.sessions.set_visible(False)                                      # no window visible, `notify` all
        await rig.clock.advance(4.0)                                         # two intervals of 2 s
        assert reads() == 4                                                  # hidden with notifications on: 2 s
        rig.sessions.set_visible(True)                                       # the person looks again
        await rig.clock.advance(0.0)                                         # at once
        assert reads() == 5                                                  # fresh rows now
        rig.settings.set_person_only("notify", "off")                        # notifications off, from the page in front
        rig.sessions.set_visible(False)                                      # then no window visible
        await rig.clock.advance(9.9)                                         # not yet 10 s
        assert reads() == 5                                                  # hidden, notifications off: 10 s
        await rig.clock.advance(0.1)                                         # 10 s
        assert reads() == 6                                                  # one more
        rig.sessions.set_visible(True)                                       # the person looks again
        await rig.clock.advance(0.0)                                         # at once
        assert reads() == 7                                                  # fresh rows now
        rig.sessions.set_caller("0000000a", "made-up caller")                # started by an outside caller
        rig.sessions.stop()                                                  # no more timers
        await rig.sessions.poll_once()                                       # one read by hand
        await rig.clock.advance(60.0)                                        # a minute
        assert reads() == 8 and rig.hub.state()["rows"][0]["caller"] == "made-up caller"
    asyncio.run(body())
