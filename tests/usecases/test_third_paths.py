"""Files on the third system through the whole backend (`third_rig`): a session, git, a person and the watcher each
write a path their own way, and it is one path in the window. A path a session printed and a person clicked opens the
right file or nothing. Everywhere here the disk and git accept a whole path in the app's one form and nothing else
(`ThirdFs`, `ThirdGit`), so a conversion forgotten anywhere is a failure of the test that reaches it.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # the cases

from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the systems' names
from ade.model.tree import ADDED, FsEvent                                    # a change on disk
from ade.usecases.view import ViewHub                                        # who names the system
from tests.fakes.clock import FakeClock                                      # no time passes
from tests.fakes.log import FakeLog                                          # nothing is written
from tests.fakes.settings_store import FakeSettingsStore                     # nothing is stored
from tests.usecases.changes_rig import edit, jsonl, ordinary, untracked      # a transcript's lines; git's
from tests.usecases.third_rig import A, APP, B, HOME, OTHER, SID, SIDE, ThirdRig, back  # the backend there
from tests.usecases.worked_rig import lines, worked                          # file tools' calls with their results

OPENS = [                                                                    # as a session prints it → the file shown
    ("C:\\Users\\made\\app\\src\\a.py", "src/a.py"),                         # whole, as Claude Code writes it
    ("C:\\Users\\made\\app\\src\\a.py:12", "src/a.py"),                      # with a line
    ("C:/Users/made/app/src/a.py:12:3", "src/a.py"),                         # git's slash, a line and a column
    ("c:\\users\\MADE\\app\\src\\A.py", "src/a.py"),                         # other capitals: one file on that disk
    ("/c/Users/made/app/src/a.py", "src/a.py"),                              # Git Bash
    ("\\\\?\\C:\\Users\\made\\app\\src\\a.py", "src/a.py"),                  # the long form
    ("src\\a.py", "src/a.py"), ("src/a.py", "src/a.py"), (".\\src\\a.py:3:1", "src/a.py"),  # from the folder
    ("..\\app\\src\\a.py", "src/a.py"),                                      # up, and back into it
    ("~\\app\\src\\a.py", "src/a.py"),                                       # from the home
    ("a.py", "src/a.py"),                                                    # one folder down, held once
    ("Update(src\\a.py:12)", "src/a.py"), ("Read(C:\\Users\\made\\app\\src\\a.py)", "src/a.py"),  # in a tool's line
    ("(src\\a.py:12),", "src/a.py"), ('"C:\\Users\\made\\app\\README.md".', "README.md"),  # as prose quotes it
]
NOTHING = [                                                                  # nothing is shown, whatever is on the disk
    "C:\\Users\\made\\notes.txt", "..\\notes.txt", "~\\notes.txt",           # there, but outside the checkout
    "C:\\Users\\made\\app-side\\side.py",                                    # another checkout, whose name begins alike
    "D:\\Users\\made\\app\\src\\a.py", "D:\\", "D:\\a.py", "E:\\a.py",       # another drive's; a drive not there
    "D:\\work\\other\\other.py",                                             # another session's
    "C:\\Users\\made\\app\\src\\b.py", "src\\b.py",                          # not there
    "Read(C:src\\a.py)", "Update(D:\\a.py)", "Read(\\Users\\made\\app\\src\\a.py)",  # nor between a tool's brackets
    "C:src\\a.py", "C:", "\\Users\\made\\app\\src\\a.py", "/Users/made/app/src/a.py",  # no one place
    "file:///C:/Users/made/app/src/a.py", "vscode:src\\a.py",                # an address of another kind
]


def run(tmp_path, body, **args) -> None:
    """`body(rig)` over a rig of its own."""
    asyncio.run(body(ThirdRig(tmp_path, **args)))                            # one loop


@pytest.mark.parametrize("text,path", OPENS)
def test_a_printed_path_opens_its_file_however_it_is_written(tmp_path, text, path):
    # Catches: a link that opens nothing there: a drive's letter read as an address's scheme, a backslash kept in a
    # name, a file that git and the session spell in two cases refused as outside its own checkout.
    async def body(rig):
        await rig.start()                                                    # A followed
        assert await rig.done("link", text=text) == {"kind": "file", "target": path}  # underlined
        await rig.done("open-link", text=text)                               # clicked
        assert rig.hub.view.file == path                                     # the right file
        await rig.done("reveal-link", text=text)                             # Shift+click
        assert rig.files.revealed == [f"{APP}/{path}"]                       # in its folder, a whole path
    run(tmp_path, body)


@pytest.mark.parametrize("text", NOTHING)
def test_a_printed_path_that_is_not_the_checkouts_opens_nothing(tmp_path, text):
    # Catches: a file outside the checkout opened (a name that begins alike, another drive), or a text that names no
    # one place read from wherever the backend stands.
    async def body(rig):
        await rig.start()                                                    # A followed
        assert (await rig.done("link", text=text)) is None                   # no underline
        assert (await rig.call("open-link", text=text))["ok"] is False       # refused, in words
        assert rig.hub.view.file is None and rig.files.revealed == []        # nothing shown, nothing opened
    run(tmp_path, body)


def test_a_path_outside_that_is_there_is_shown_in_its_folder_only(tmp_path):
    # Catches: a document printed by the session, outside its checkout, that a click cannot find; or one opened.
    async def body(rig):
        rig.files.there.add(f"{HOME}/notes.txt")                             # on that disk
        await rig.start()                                                    # A followed
        for text in ("C:\\Users\\made\\notes.txt", "..\\notes.txt", "~\\notes.txt:3", "/c/Users/made/notes.txt"):
            assert await rig.done("link", text=text) == {"kind": "outside", "target": f"{HOME}/notes.txt"}, text
            await rig.done("reveal-link", text=text)                         # its folder
        assert rig.files.revealed == [f"{HOME}/notes.txt"] * 4 and rig.hub.view.file is None  # never opened
    run(tmp_path, body)


def test_a_files_own_acts_take_either_slash(tmp_path):
    # Catches: a row of Files that opens but cannot be shown, read or opened elsewhere there, because one act reads the
    # path another way than the others.
    async def body(rig):
        rig.files.there.add(f"{APP}/src/a.py")                               # as the file manager finds it
        await rig.start()                                                    # A followed
        await rig.done("open-file", path=".\\src\\a.py")                     # the file pane
        assert rig.hub.view.file == "src/a.py"                               # one spelling in the view
        assert [n["path"] for n in (await rig.done("ls", session=A, path="src\\"))["nodes"]] == ["src/a.py"]
        assert (await rig.done("file", session=A, path="src\\a.py"))["lines"]  # its text
        assert (await rig.done("open-default", path=".\\README.md"))["target"] == "README.md"  # another program
        assert (await rig.done("reveal-file", path="src\\a.py"))["target"] == "src/a.py"  # the file manager
        assert rig.adapters.default_app.opened == [f"{APP}/README.md"]       # one whole path
        assert rig.files.revealed == [f"{APP}/src/a.py"]                     # each
        for path in ("C:\\Users\\made\\app\\src\\a.py", "..\\notes.txt", "src\\..\\..\\notes.txt"):  # whole, or out
            for name in ("open-file", "open-default", "reveal-file"):        # the three of a row
                assert (await rig.call(name, path=path))["ok"] is False, (name, path)  # refused before any read
        assert (await rig.call("file", session=A, path="..\\notes.txt"))["error"] == "outside the checkout"
    run(tmp_path, body)


def test_what_the_session_wrote_meets_what_git_reports(tmp_path):
    # Catches: every file of the session under «other changes» or «no change now», because its transcript writes `\\`
    # and other capitals and git writes `/` and the disk's.
    async def body(rig):
        rig.checkout(APP, rig.trees, ordinary(b"src/a.py"), ordinary(b"other.md"), untracked(b"made/"))  # git's
        rig.wrote("C:\\Users\\made\\app\\src\\A.py", "c:\\users\\made\\app\\made\\new.py", "/c/Users/made/app/README.md",
                  "D:\\work\\other\\other.py")                               # Claude Code's
        await rig.start()                                                    # A followed
        diff = rig.panels["diff"]                                            # as pushed
        assert [e["path"] for e in diff["first"]] == ["src/a.py", "made/"]   # this session's, as git spells them
        assert [e["path"] for e in diff["second"]] == ["other.md"]           # another's
        assert diff["listed"] == ["README.md", f"{OTHER}/other.py"]          # touched, no change now; outside
    run(tmp_path, body)


def test_a_subagent_is_the_sessions_however_its_folder_is_written(tmp_path):
    # Catches: every subagent called «elsewhere» there and the files it edited left out of the session's own, because
    # its folder is compared as another system writes one; or one in a worktree of its own taken for the session's.
    async def body(rig):
        nested = f"{APP}/.claude/worktrees/made-up"                          # where Claude Code puts a worktree
        path = rig.reader.write(SID, jsonl(edit(back(f"{APP}/src/a.py"), back(APP))))  # the conversation's own
        rig.reader.add_subagent(path, "a1", jsonl(edit("c:\\users\\MADE\\app\\README.md", "c:\\users\\MADE\\app")))
        rig.reader.add_subagent(path, "a2", jsonl(edit(back(f"{nested}/other.md"), back(nested))))  # its own copy
        rig.checkout(APP, rig.trees, *(ordinary(name) for name in (b"src/a.py", b"README.md", b"other.md")))  # git's
        await rig.start()                                                    # A followed
        assert [(s["agent"], s["elsewhere"]) for s in rig.panels["strip"]] == [("a1", False), ("a2", True)]
        diff = rig.panels["diff"]                                            # as pushed
        assert [e["path"] for e in diff["first"]] == ["src/a.py", "README.md"]  # the session's, its helper's included
        assert [e["path"] for e in diff["second"]] == ["other.md"]           # changed here by somebody else
    run(tmp_path, body)


def test_the_watcher_and_the_tree_speak_of_one_folder(tmp_path):
    # Catches: a file created there that Files never shows, because the watcher spells the folder another way.
    async def body(rig):
        await rig.start()                                                    # A followed
        await rig.done("ls", session=A, path="src")                          # unfolded
        row = next(r for r in rig.sessions.rows() if r.key == A)             # the row followed
        rig.fs.add_file("src/new.py", "made up")                             # created
        await rig.backend.tree.on_events(row, [FsEvent(ADDED, "C:/users/made/APP/src/new.py")])  # as it is told
        shown = rig.panels["files"]["listings"]["src"]["nodes"]              # as pushed
        assert [n["path"] for n in shown] == ["src/a.py", "src/new.py"]      # drawn
    run(tmp_path, body)


def test_a_worktree_is_picked_however_its_folder_is_written(tmp_path):
    # Catches: the switch that refuses a folder it lists itself, or that shows the pick as another folder than git's.
    async def body(rig):
        await rig.start()                                                    # A followed
        rows = await rig.done("worktrees", session=A)                        # git's list
        assert [(r["folder"], r["shown"], r["own"]) for r in rows] == [(APP, "~/app", True), (SIDE, "~/app-side", False)]
        for path in (back(SIDE), "c:\\users\\made\\APP-side\\", "/c/Users/made/app-side", SIDE):  # each way
            await rig.done("worktree", path=path)                            # picked
            await rig.settled()                                              # its tree read
            assert rig.panels["files"]["root"] == SIDE, path                 # as git spells it
            await rig.done("worktree", path=back(APP).lower())               # the session's own, named
            await rig.settled()                                              # back
            assert rig.panels["files"]["root"] == APP                        # shown again
        for path in ("C:Users\\made\\app-side", "\\Users\\made\\app-side", "D:\\Users\\made\\app-side"):  # no such one
            assert (await rig.call("worktree", path=path))["ok"] is False, path  # refused
    run(tmp_path, body)


def test_a_checkout_worked_in_is_listed_once_and_claude_codes_own_files_never(tmp_path):
    # Catches: one repository listed twice because two calls spelled it differently, the session's own checkout listed
    # as another one, or Claude Code's own memory folder taken for a checkout.
    async def body(rig):
        own = f"{HOME}/.claude/projects/x/MEMORY.md"                         # under Claude Code's config folder
        rig.fs.add_file(own, "made up")                                      # on that disk
        rig.fs.add_checkout(f"{HOME}/.claude/projects/x")                    # and a checkout, to be worth a look
        rig.reader.write(SID, lines(
            worked("t1", "Write", "D:\\work\\other\\other.py"), worked("t2", "Edit", "d:/WORK/other/other.py"),
            worked("t3", "Edit", "c:\\users\\made\\app\\src\\a.py"), worked("t4", "Write", back(own))))  # its calls
        await rig.start()                                                    # A followed
        rows = await rig.done("worktrees", session=A)                        # with the folders worked in
        assert [r["folder"] for r in rows] == [APP, SIDE, OTHER] and rows[2]["worked"] is True  # once
        await rig.done("worktree", path="d:\\work\\OTHER")                   # picked
        await rig.settled()                                                  # its tree read
        assert rig.panels["files"]["root"] == OTHER                          # shown
    run(tmp_path, body)


def test_another_worktree_and_another_checkout_show_their_changes(tmp_path):
    # Catches: a pick there in which git is not run, because the paths in its `.git` were read as another system's.
    async def body(rig):
        rig.checkout(SIDE, rig.trees, ordinary(b"side.py"))                  # a change in the one
        rig.checkout(OTHER, (), ordinary(b"other.py"))                       # and in the other
        rig.reader.write(SID, lines(worked("t1", "Write", "D:\\work\\other\\other.py")))  # A worked in it
        await rig.start()                                                    # A followed
        await rig.done("worktrees", session=A)                               # with the folders worked in
        for folder, name in ((SIDE, "side.py"), (OTHER, "other.py")):        # each of the two
            await rig.done("worktree", path=back(folder))                    # picked
            await rig.settled()                                              # read
            panel = rig.panels["diff"]                                       # as pushed
            changed = [e["path"] for e in (*panel["first"], *panel["second"])]  # whoever changed it
            assert (changed, panel["notes"]) == ([name], []), folder         # its change, and nothing to say
    run(tmp_path, body)


@pytest.mark.parametrize("cwd", ["c:\\users\\made\\APP", "C:/Users/made/app/", "/c/Users/made/app"])
def test_a_row_written_another_way_is_the_same_checkout(tmp_path, cwd):
    # Catches: a session whose folder the list spells in its own way shown with no files, no changes and no worktree.
    async def body(rig):
        for top in ("C:/users/made/APP", APP):                               # git answers as it is run, or as on disk
            rig.checkout(top, rig.trees, ordinary(b"src/a.py"))              # one change
        rig.wrote("C:\\Users\\made\\app\\src\\a.py", cwd=cwd)                # the session's
        await rig.start()                                                    # A followed
        assert [e["path"] for e in rig.panels["diff"]["first"]] == ["src/a.py"]  # its change
        rows = await rig.done("worktrees", session=A)                        # its worktrees
        assert [(r["folder"], r["own"], r["picked"]) for r in rows] == [(APP, True, True), (SIDE, False, False)]
        await rig.done("open-link", text="C:\\Users\\made\\app\\src\\a.py")  # and its files
        assert rig.hub.view.file == "src/a.py"                               # opened
    run(tmp_path, body, cwd=cwd)


def test_the_window_is_told_the_system_and_shows_a_folder_from_the_home(tmp_path):
    # Catches: a page that cannot know how a path is written there, a folder under the home shown whole, or the entry
    # Claude Code gave changed where it is kept as given.
    async def body(rig):
        await rig.start()                                                    # both rows
        state = rig.hub.state()                                              # as pushed
        rows = {r["key"]: r for r in state["rows"]}                          # by key
        assert state["host"] == WINDOWS                                      # named
        assert [rows[A][k] for k in ("cwd", "cwd_shown", "folder")] == [APP, "~/app", "app"]  # its folder's name
        assert [rows[B][k] for k in ("cwd", "cwd_shown", "folder")] == [OTHER, OTHER, "other"]  # under no home
        assert rows[A]["raw"]["cwd"] == back(APP)                            # as given
        assert state["panels"]["files"]["root"] == APP                       # what the page adds a row's path to
    run(tmp_path, body)


def test_the_first_system_is_never_named_and_the_second_is():
    # Catches: one more part in the state of today's system: every page and every recorded state of it would differ.
    hub = ViewHub(FakeClock(), FakeSettingsStore(), FakeLog())               # as the launcher builds it
    before = dict(hub.state())                                               # with no system told
    hub.use_host(LINUX)                                                      # today's, told
    assert (hub.host, hub.state()) == (LINUX, before) and "host" not in before  # nothing changed
    hub.use_host(MACOS)                                                      # the second
    assert (hub.host, hub.state()) == (MACOS, {**before, "host": MACOS})     # named, and nothing else


def test_the_page_is_told_which_keys_paste_in_a_session_on_the_third_system():
    # Catches: the page left to know the systems' keys by itself, or sending a paste's key to the program.
    hub = ViewHub(FakeClock(), FakeSettingsStore(), FakeLog())               # as the launcher builds it
    before = dict(hub.state())                                               # with no system told
    hub.use_host(WINDOWS)                                                    # the third
    assert hub.state() == {**before, "host": WINDOWS, "paste_keys": ["ctrl+v", "ctrl+shift+v"]}
