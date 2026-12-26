"""The words of a note and of a refusal: what the page
shows and what a command answers carry no raw system error (`[Errno 2] …`) and no absolute path the app worked out by
itself; they say what happened in the app's words and name a path as it was asked (relative to the checkout or to the
session's folder; the folder itself is «the session's folder», never `.`). The system's own text goes to
`Problem.raw`, which the page shows on hover. One test per site of the brief's closed list, each on a made-up folder
under `/home/user`.
"""
import asyncio                                                               # the use cases are async
import errno                                                                 # a number each system gives its own way

import pytest                                                                # a refusal raised

from ade import launcher                                                     # the start sequence (the pane's note)
from ade.adapters.fs_watch import WatchUnavailable                           # the watcher's refusal
from ade.model.paths import OutsideRoot, relative_to_root                    # the model's refusal
from ade.model.tree import ADDED, FsEvent                                    # a change on disk
from ade.usecases._checkout import Locator                                   # where a session's reads go
from ade.usecases.commands.table import PAGE_CALLER                          # the page's command
from tests.fakes.pty_bridge import FakePty                                   # a pty that records
from tests.usecases.changes_rig import ROOT, DiffRig, ordinary               # the Diff tab's rig
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes
from tests.usecases.tree_rig import TreeRig, make_row, run                   # the tree's rig

GONE = "/home/user/gone"                                                     # a made-up folder that is not on disk
NOT_REPO = "fatal: not a git repository (or any of the parent directories): .git\n"  # git's own words (the fake's)


def clean(text: str) -> bool:
    """True when `text` holds no raw system error and no absolute path of the made-up disk."""
    return "[Errno" not in text and "/home/" not in text                     # both kept out of the words


def files_notes(rig: TreeRig, row) -> list:
    """`panels.files`' notes after the tree followed `row` (selected)."""
    rig.select(row)                                                          # the person selects it
    run(rig.tree.follow(row))                                                # the tree follows it
    return rig.pushes.files()["notes"]                                       # what the page draws under the head


def test_a_folder_that_cannot_be_located_is_said_in_the_apps_words():
    # tree.py:170. Catches: the system's text and the folder's absolute path written in the Files section's note.
    rig = TreeRig()                                                          # an empty checkout
    loop = rig.fs.add_link("loop", "loop")                                   # a link to itself: a loop of links
    notes = files_notes(rig, make_row(cwd=loop))                             # a session started there
    assert notes == [{"kind": "files", "message": "the session's folder could not be listed",
                      "raw": f"[Errno {errno.ELOOP}] Too many levels of symbolic links: '/home/user/project-1/loop'"}]


def test_marks_that_cannot_be_read_are_said_in_the_apps_words():
    # tree.py:223. Catches: git's failure (with the checkout's absolute path) written in the Files section's note.
    rig = TreeRig()                                                          # a checkout
    real = rig.git.run                                                       # git as the rig answers it

    async def status_fails(cwd, subcommand, *args):
        """`git status` cannot run (the folder went while it started); every other line as the rig answers."""
        if subcommand == "status":                                           # the marks' call
            raise FileNotFoundError(2, "No such file or directory", cwd)     # the system's words and path
        return await real(cwd, subcommand, *args)                            # the rest as scripted
    rig.git.run = status_fails                                               # the use case calls it by attribute
    notes = files_notes(rig, make_row())                                     # the session at the checkout's top
    assert notes == [{"kind": "git", "message": "the marks could not be read",
                      "raw": "[Errno 2] No such file or directory: '/home/user/project-1'"}]


def test_a_folder_gone_is_said_in_the_apps_words():
    # Catches: `the session's folder is gone: [Errno 2] No such file or directory: '/home/…'`.
    rig = TreeRig()                                                          # nothing at GONE
    notes = files_notes(rig, make_row(cwd=GONE))                             # a session whose folder went
    assert notes == [{"kind": "files", "message": "the session's folder is gone",
                      "raw": "[Errno 2] No such file or directory: '/home/user/gone'"}]


def test_a_folder_that_cannot_be_listed_is_named_as_asked():
    # tree.py:236. Catches: the session's folder named `.`, or the system's text and an absolute path in the note.
    rig = TreeRig()                                                          # a checkout
    rig.fs.add_file("src/a.py", "a\n")                                       # a folder in it
    real, refused = rig.fs.list_dir, set()                                   # the fake's listing; what is refused

    async def list_dir(path, root):
        """The system refuses to list a folder of `refused`; the others as the fake lists them."""
        if path in refused:                                                  # not permitted
            raise PermissionError(13, "Permission denied", path)             # the system's words and path
        return await real(path, root)                                        # listed
    rig.fs.list_dir = list_dir                                               # the use case calls it by attribute
    row = make_row()                                                         # at the checkout's top
    refused.add(ROOT)                                                        # the session's folder itself
    assert files_notes(rig, row) == [{"kind": "files", "message": "the session's folder could not be listed",
                                      "raw": "[Errno 13] Permission denied: '/home/user/project-1'"}]
    refused.clear()                                                          # readable again
    run(rig.tree.follow(row))                                                # listed
    run(rig.tree.listing(row, "src"))                                        # a folder opened
    refused.add(f"{ROOT}/src")                                               # then refused
    run(rig.tree.on_events(row, [FsEvent(ADDED, f"{ROOT}/src/b.py")]))        # a change in it: read again
    assert rig.pushes.files()["notes"] == [{"kind": "files", "message": "src could not be listed",
                                            "raw": "[Errno 13] Permission denied: '/home/user/project-1/src'"}]


def test_a_file_that_is_not_text_is_named_as_asked():
    # tree.py:132. Catches: the «not text» note naming the file by the absolute path the app worked out.
    rig, row = TreeRig(), make_row()                                         # a checkout
    rig.fs.add_file("img.bin", b"\x89PNG\x00\x01")                           # a NUL byte: not text
    rig.fs.add_file("latin.txt", b"caf\xe9\n")                               # not UTF-8
    assert run(rig.tree.file_text(row, "img.bin"))["note"] == "img.bin: not text"
    assert run(rig.tree.file_text(row, "latin.txt"))["note"] == "latin.txt: not UTF-8 text"


def test_the_session_folder_is_never_named_dot():
    # paths.py:69. Catches: `ls` answering `.: no such file or folder in the checkout` for the session's folder.
    rig = TreeRig()                                                          # nothing at GONE
    with pytest.raises(FileNotFoundError) as refused:                        # `ls` of the session's folder
        run(rig.tree.listing(make_row(cwd=GONE)))                            # whose folder went
    assert str(refused.value) == "the session's folder: no such file or folder in the checkout"


def test_outside_the_checkout_holds_neither_root_nor_resolved_path():
    # paths.py:50, _checkout.py:135 and :145. Catches: a refusal holding the checkout's root or the absolute path
    # the app resolved (`'/home/user/elsewhere/secret.txt' is not inside '/home/user/project-1'`).
    with pytest.raises(OutsideRoot) as refused:                              # the model's rule alone
        relative_to_root(ROOT, "/home/user/elsewhere")                       # another folder
    assert str(refused.value) == "outside the checkout"
    rig, row = DiffRig(), DiffRig.session()                                  # a session in ROOT
    rig.fs.add_file("/home/user/elsewhere/secret.txt", "not the session's\n")  # a file outside
    rig.fs.add_link("dangling", "/home/user/nowhere")                        # a link that leads nowhere
    said = {}                                                                # path asked → the refusal
    for path in ("../elsewhere/secret.txt", "missing/x/..", "dangling"):     # out; a climb past nothing; nowhere
        with pytest.raises(OutsideRoot) as refused:                          # `file-diff` refuses it
            asyncio.run(rig.changes.file_diff(row, path))                    # one file's lines
        said[path] = str(refused.value)                                      # its words
    assert said == {"../elsewhere/secret.txt": "outside the checkout",
                    "missing/x/..": "climbs out of a folder that does not exist",
                    "dangling": "a link that leads nowhere is not followed"}


def test_git_that_cannot_run_in_the_folder_is_said_in_the_apps_words():
    # _checkout.py:98. Catches: `git cannot run in /home/…: [Errno 2] …` in the Diff tab's note.
    rig, row = DiffRig(), DiffRig.session()                                  # a session in ROOT

    async def cannot_run(cwd, subcommand, *args):
        """Git cannot be started in the folder."""
        raise FileNotFoundError(2, "No such file or directory", cwd)         # the system's words and path
    rig.git.run = cannot_run                                                 # every git line
    notes = asyncio.run(rig.changes.groups(row))["notes"]                    # the Diff tab
    assert notes == [{"kind": "git", "message": "the session's folder is gone",
                      "raw": "[Errno 2] No such file or directory: '/home/user/project-1'"}]


def test_not_a_repository_names_the_folder_in_the_apps_words():
    # _checkout.py:103. Catches: `/home/user/project-1: not a git repository` (the folder's absolute path).
    rig, row = DiffRig(), DiffRig.session()                                  # git: «not a git repository»
    checkout = asyncio.run(Locator(rig.git, rig.fs).locate(row))             # where its reads go
    assert checkout.problem == {"kind": "git", "message": "the session's folder: not a git repository", "raw": NOT_REPO}


def test_outside_a_repository_the_diff_tab_says_it_once():
    # Catches: `not a git repository: nothing to compare` followed by a note saying it
    # again (`/home/user/books: not a git repository`).
    rig, row = DiffRig(), DiffRig.session()                                  # git: «not a git repository»
    panel = asyncio.run(rig.changes.groups(row))                             # the Diff tab
    said = " ".join([panel["label"], *(n["message"] for n in panel["notes"])])  # everything the tab says
    assert said.count("not a git repository") == 1 and panel["notes"] == []  # once, in the summary line


def test_a_watcher_that_cannot_start_is_said_in_the_apps_words():
    # changes.py:188. Catches: the watcher's own text (with the checkout's absolute path) in the Diff tab's note.
    rig, row = DiffRig(), DiffRig.session()                                  # a checkout
    rig.repository(ordinary(b"src/a.py"), numstat=b"1\t0\tsrc/a.py\x00")     # one change
    raw = "the watcher cannot start on /home/user/project-1: [Errno 28] No space left on device"  # the real shape

    async def start(roots, ignored):
        """The system's watch limit, as the real watcher says it (its start)."""
        raise WatchUnavailable(raw)                                          # with its absolute path
    rig.watch.start = start                                                  # the use case calls it by attribute

    async def body():
        rig.select(row)                                                      # selected
        await rig.changes.follow(row)                                        # rooted, without a watcher
        for _ in range(10):                                                  # the start fails beside the first read
            await asyncio.sleep(0)                                           # one turn
        return rig.diff_panel()["notes"]                                     # the tab's notes
    (note,) = asyncio.run(body())                                            # one, the raw words under the pointer
    assert note["kind"] == "watch" and note["raw"].endswith("\n" + raw)
    assert note["message"] == ("too many programs watch files at once on this computer: Files and the Diff tab are read "
                               "again every 10 s, and the watch is tried again every 60 s")


def test_a_status_that_cannot_run_is_said_in_the_apps_words():
    # changes.py:232. Catches: `git cannot run: [Errno 2] … '/home/…'` in the Diff tab's note.
    rig, row = DiffRig(), DiffRig.session()                                  # a checkout
    rig.repository(ordinary(b"src/a.py"))                                    # rev-parse answers
    real = rig.git.run                                                       # git as scripted

    async def status_fails(cwd, subcommand, *args):
        """`git status` cannot be started; every other line as scripted."""
        if subcommand == "status":                                           # the tab's call
            raise FileNotFoundError(2, "No such file or directory", cwd)     # the system's words and path
        return await real(cwd, subcommand, *args)                            # the rest
    rig.git.run = status_fails                                               # the use case calls it by attribute
    notes = asyncio.run(rig.changes.groups(row))["notes"]                    # the Diff tab
    assert notes == [{"kind": "git", "message": "git cannot run",
                      "raw": "[Errno 2] No such file or directory: '/home/user/project-1'"}]


def test_a_transcript_that_cannot_be_read_is_said_in_the_apps_words():
    # changes.py:265. Catches: the system's text and the configuration folder's absolute path in the note.
    rig, row = DiffRig(), DiffRig.session()                                  # a checkout
    rig.repository(ordinary(b"src/a.py"))                                    # one change

    async def gone(session_id):
        """A configuration folder that is not there (a wrong `CLAUDE_CONFIG_DIR`)."""
        raise FileNotFoundError(2, "No such file or directory", "/home/user/made-up-config")
    rig.reader.find_transcript = gone                                        # every read fails
    notes = asyncio.run(rig.changes.groups(row))["notes"]                    # the Diff tab
    assert notes == [{"kind": "transcript", "message": "the transcript could not be read",
                      "raw": "[Errno 2] No such file or directory: '/home/user/made-up-config'"}]


class GonePty(FakePty):
    """A pty whose child cannot start: the session's folder is gone."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """Refused as the system refuses a child in a folder that is not there."""
        raise FileNotFoundError(2, "No such file or directory", cwd)         # its words and the folder's path


class GoneRig(Rig):
    """The real wiring whose every pty is a `GonePty`."""

    def _new_pty(self) -> FakePty:
        """One pty that cannot open, kept."""
        pty = GonePty()                                                      # refuses to open
        self.ptys.append(pty)                                                # in order
        return pty                                                           # to the terminal


def test_an_attach_that_cannot_start_is_said_in_the_apps_words(tmp_path):
    # terminal.py:299. Catches: `could not attach: [Errno 2] No such file or directory: '/home/…'` in the pane.
    async def body():
        rig = GoneRig(tmp_path, [entry("0000000a", cwd=GONE)])               # one session whose folder went
        await launcher.start(rig.backend)                                    # the start sequence
        rig.join(Sink())                                                     # a page opens
        await rig.table.call("select", {"session": "0000000a", "open": True}, PAGE_CALLER)  # ↵: the explicit open
        return rig.hub.state()["terminal"]["card"]                           # what the pane says
    card = asyncio.run(body())                                               # one run
    assert (card["title"], card["lines"]) == ("Could not attach", ["The session's folder is gone, or claude "
                                                                   "cannot run there."])
    assert clean(" ".join([card["title"], *card["lines"]]))                # neither the error nor the path
