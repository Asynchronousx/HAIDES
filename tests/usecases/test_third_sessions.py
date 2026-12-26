"""Sessions on the third system through the whole backend (`third_rig`): where one is started and which row is its own,
a folder's past conversations, the agent view's row across two starts, the folder field, the desktop's dialog, a
palette's file, a shell's name. Each program gives a path its own way; what the app keeps, compares and answers is one
form, and the disk is only asked about whole paths in it.
"""
import asyncio                                                               # the use cases are async
from pathlib import Path                                                     # the fake environment's folders

import pytest                                                                # the cases

from ade.model import own as rules                                           # the real claim policy
from ade.model.path_form import WINDOWS                                      # the system
from ade.usecases.folders import FolderPicker                                # the dialog's use case
from tests.fakes.folder_dialog import FakeFolderDialog                       # the dialog, made up
from tests.start_choice import CHOICE                                        # every start's model and effort
from tests.usecases.resume_rig import line, sid                              # a past conversation's lines and id
from tests.usecases.rig import Sink, entry                                   # a page's socket; a list entry
from tests.usecases.shell_rig import KEYS, ShellRig                          # the person's own shells
from tests.usecases.tab_shell_rig import TabShellRig                         # the Shell tab's
from tests.usecases.test_start import launches_add                           # a launch that lists a new session
from tests.usecases.third_rig import APP, B, HOME, OTHER, SIDE, ThirdEnv, ThirdFs, ThirdRig, back  # the backend there

C = "0000000c"                                                               # a session started here
THEME = '{"name": "made-up", "type": "dark", "include": "./base.json", "colors": {}}'  # its colours are the base's
BASE = Path(__file__).resolve().parents[1] / "fixtures" / "vscode-theme-open.json"  # a whole theme
PROGRAM = "C:\\Program Files\\PowerShell\\7\\pwsh.exe"                       # a person's shell there


async def turns(rig, seconds: int = 0) -> None:
    """The loop's turns, then a second of the fake clock, `seconds` times."""
    for _ in range(seconds + 1):                                             # at least once
        for _turn in range(20):                                              # enough for a chain of awaits
            await asyncio.sleep(0)                                           # one turn
        await rig.clock.advance(1.0 if seconds else 0)                       # time passes


@pytest.mark.parametrize("folder", ["C:\\Users\\made\\app", "c:\\USERS\\made\\app\\", "/c/Users/made/app", APP])
def test_a_start_runs_in_the_folder_and_finds_its_own_row(tmp_path, folder):
    # Catches: a start whose new session is never recognised («not started», while it runs) because the list writes its
    # folder another way than the person did; or one run in a folder spelled as no program reads it.
    async def body():
        rig = ThirdRig(tmp_path)                                             # A in the same folder already
        await rig.start()                                                    # listed
        launches_add(rig, [entry(C, cwd=back(APP))])                         # as Claude Code will list it
        begun = await rig.lifecycle.start_for_caller(folder, None, select=False, caller="made-up", **CHOICE)
        assert begun.row.key == C and begun.error is None                    # its own row
        assert ("run_launch", APP) in rig.cli.calls                          # in that folder, as the disk spells it
    asyncio.run(body())


@pytest.mark.parametrize("folder", ["app", "~\\app", "C:app", "C:", "\\Users\\made\\app", "/usr/x"])
def test_a_start_with_no_one_place_is_refused_before_the_disk(tmp_path, folder):
    # Catches: a session started in the drive's current folder, or in the root of whichever drive the app stands on.
    async def body():
        rig = ThirdRig(tmp_path)                                             # nothing read yet
        with pytest.raises(ValueError, match="must be an absolute path"):    # in the app's words
            await rig.lifecycle.start_for_caller(folder, None, select=False, caller="made-up", **CHOICE)
        assert rig.fs.asked == [] and rig.cli.calls == []                    # no read, no launch
    asyncio.run(body())


@pytest.mark.parametrize("folder", [
    "C:\\Users\\made\\con", "C:\\Users\\made\\app.\\", "/c/Users/made/app:x", "\\\\files\\people\\nul"])
def test_a_start_in_a_name_the_system_reads_otherwise_says_so(tmp_path, folder):
    # Catches: a person told that a folder «must be an absolute path» when it is one, and its name is the trouble.
    async def body():
        rig = ThirdRig(tmp_path)                                             # nothing read yet
        with pytest.raises(ValueError, match="cannot be used: a name the system reads as something else"):  # why
            await rig.lifecycle.start_for_caller(folder, None, select=False, caller="made-up", **CHOICE)
        assert rig.fs.asked == [] and rig.cli.calls == []                    # no read, no launch
    asyncio.run(body())


def test_a_row_listed_late_is_the_launchs_own(tmp_path):
    # Catches: a session the person started here shown as another program's, because the claim on its folder compares
    # two spellings letter for letter.
    async def body():
        rig = ThirdRig(tmp_path, claim=rules.claimed)                        # nobody's row is own until started here
        await rig.sessions.poll_once()                                       # two strangers
        launches_add(rig, [])                                                # the launch lists nothing new
        start = asyncio.create_task(rig.lifecycle.start_for_caller("/c/users/made/app", None, select=False,
                                                                   caller="made-up", **CHOICE))
        await turns(rig, 8)                                                  # its reads, a second apart
        assert (await start).row is None                                     # not found
        rig.cli.entries = [*rig.cli.entries, entry(C, cwd="c:\\users\\MADE\\app")]  # listed late, in its own spelling
        await rig.sessions.poll_once()                                       # the next read
        return [r["key"] for r in rig.hub.state()["rows"]]                   # what is drawn
    assert asyncio.run(body()) == [C]


def test_a_click_opens_a_session_in_its_folder_as_listed_now(tmp_path):
    # Catches: a pane that opens there in a folder spelled as the list prints it, which no other part of the app takes
    # for the row's: a click, which reads the list again, would hand it on as it is.
    async def body():
        rig = ThirdRig(tmp_path)                                             # A and B run
        rig.cli.entries.append(entry(C, pid=None, state="stopped", cwd=back(APP)))  # and one that does not
        await rig.start(select=B)                                            # listed
        pane = rig.backend.terminal                                          # the one terminal
        pane.resize(pane.join(Sink()), 100, 30)                              # a page, its widget fitted
        rig.cli.entries[-1]["cwd"] = "/c/Users/made/app-side"                # it moved since, written another way
        await rig.done("select", session=C, now=True)                        # a click
        opened = [(p.opened.argv[1:], p.opened.cwd) for p in rig.ptys if p.opened]  # each pty of the pane
        assert opened == [(("attach", C), SIDE)]                             # in the folder it is in now
    asyncio.run(body())


def test_a_folders_past_conversations_whatever_their_spelling(tmp_path):
    # Catches: the start panel's «past conversations» empty there, or holding only the ones recorded with one spelling
    # of the folder; or another folder's whose name begins alike.
    async def body():
        rig = ThirdRig(tmp_path)                                             # the backend
        said = {"00000a08": back(APP), "00000a09": "c:\\users\\MADE\\app", "00000a0b": "/c/Users/made/app",
                "00000a0a": back(SIDE)}                                      # each conversation's folder, as recorded
        for tag, cwd in said.items():                                        # one file each
            rig.reader.write(sid(tag), line(cwd, f"made-up question {tag}"), project="C--Users-made-app")
        await rig.start()                                                    # listed
        found = await rig.done("resumable", folder="c:/users/made/app/")     # as a person types it
        return sorted(r["name"] for r in found["rows"]), {r["folder"] for r in found["rows"]}
    assert asyncio.run(body()) == (["00000a08", "00000a09", "00000a0b"], {"app"})


def test_the_agent_view_keeps_its_folder_across_two_starts(tmp_path):
    # Catches: the view's row gone at the next start there: the folder it was left in is absolute on that system only.
    async def body():
        rig = ThirdRig(tmp_path / "one")                                     # the first start
        await rig.start()                                                    # listed
        assert await rig.done("agent-view", folder="c:\\users\\made\\APP") == {"kind": "agents", "folder": APP}
        left = rig.adapters.store                                            # what it wrote
        again = ThirdRig(tmp_path / "two", store=left)                       # the next start over it
        again.hub.restore()                                                  # as it was left
        assert again.hub.view.agents == rig.hub.view.agents and again.hub.view.agents.folder == APP  # the same row
        assert (await rig.call("agent-view", folder="Users\\made\\app"))["ok"] is False  # no one place
    asyncio.run(body())


FIELD = [                                                                    # typed → what a start takes, the names listed
    ("C:\\Users\\ma", "C:/Users/ma", ["made"]), ("c:/users/", "C:/users/", ["made"]),  # either slash, any case
    ("/c/Users/made/a", "C:/Users/made/a", ["app", "app-side"]),             # Git Bash
    ("~\\app", f"{HOME}/app", ["app", "app-side"]), ("app", f"{HOME}/app", ["~/app"]),  # the home; a session's
    ("C:\\", "C:/", ["Users"]), ("D:\\", "D:/", ["work"]), ("D:\\w", "D:/w", ["work"]),  # a drive's root
    ("\\\\files\\people\\", "//files/people/", []), ("//files/", "//files/", []),  # never read: another machine
    ("/usr", "/usr", []), ("\\x", "\\x", []), ("", None, [OTHER, "~/app"]),  # no place; nothing: the sessions' folders
]


@pytest.mark.parametrize("typed,start,names", FIELD)
def test_the_folder_field_reads_what_is_typed(tmp_path, typed, start, names):
    # Catches: the field that offers nothing after `C:\\`, writes a path the start then refuses, or asks another
    # machine at every key while a network folder is typed.
    async def body():
        rig = ThirdRig(tmp_path)                                             # sessions in two folders
        await rig.start()                                                    # listed
        rig.fs.asked.clear()                                                 # counted from here
        found = await rig.done("folders", typed=typed)                       # one key later
        assert (found["absolute"], found["names"]) == (start, names)         # what a start takes; the list
        assert not any(path.startswith("//") for path in rig.fs.asked)       # no other machine asked
    asyncio.run(body())


def test_the_desktops_dialog_is_opened_and_read_in_one_form(tmp_path):
    # Catches: the dialog opened anywhere because the start is no folder as written, or the folder chosen there written
    # whole into a field that shows folders from the home.
    dialog, fs = FakeFolderDialog(), ThirdFs(APP)                            # the fakes
    picker = FolderPicker(dialog, fs, ThirdEnv(tmp_path, home=Path(back(HOME))))  # as the launcher builds it
    picker.use_host(WINDOWS)                                                 # as the launcher will tell it
    for typed in (None, "C:\\Users\\made\\app\\", "~\\ap", "/c/Users/made", "\\nowhere", "C:app"):  # each opening
        assert asyncio.run(picker.pick(typed)) == {"path": None}             # cancelled
    assert dialog.asked == [HOME, APP, HOME, HOME, HOME, HOME]               # a folder each time, else the home
    dialog.outcomes = [(0.0, "c:\\Users\\made\\app", None)]                  # chosen, as the desktop writes it
    assert asyncio.run(picker.pick(None)) == {"path": APP, "shown": "~/app"}  # as the field reads it
    dialog.outcomes = [(0.0, "D:\\work\\other", None)]                       # on another drive
    assert asyncio.run(picker.pick(None)) == {"path": "D:/work/other", "shown": "D:/work/other"}  # under no home


def test_the_dialog_the_launcher_builds_answers_in_the_one_form(tmp_path):
    # Catches: the launcher's own dialog never told the system, so that a folder chosen there fills the field as the
    # desktop wrote it, and no start takes it.
    async def body():
        rig = ThirdRig(tmp_path)                                             # the real wiring
        rig.backend.settings.folder_dialog = True                            # one was found at the start
        rig.adapters.dialog.outcomes = [(0.0, "c:\\Users\\made\\app", None)]  # chosen, as the desktop writes it
        assert await rig.done("pick-folder") == {"path": APP, "shown": "~/app"}  # as the field reads it
    asyncio.run(body())


def test_a_themes_included_file_is_read_beside_it_only(tmp_path):
    # Catches: a theme that cannot be imported there (its path taken for a relative one, its include not found beside
    # it), or an include that reads a file of another folder or drive.
    async def body():
        rig = ThirdRig(tmp_path)                                             # the backend
        rig.adapters.store.imports = {f"{HOME}/themes/dark.json": THEME, f"{HOME}/themes/base.json": BASE.read_text("utf-8")}
        for path in (back(f"{HOME}/themes/dark.json"), "/c/Users/made/themes/dark.json"):  # as a person writes it
            assert await rig.done("import-palette", source="vscode", value=path)  # its base read beside it
        away = ("..\\\\base.json", "D:\\\\base.json", "\\\\base.json", "/base.json", "sub/base.json")  # another folder
        for include in away:                                                 # each, as a theme writes it
            rig.adapters.store.imports[f"{HOME}/themes/bad.json"] = THEME.replace("./base.json", include)  # as written
            answer = await rig.call("import-palette", source="vscode", value=back(f"{HOME}/themes/bad.json"))
            assert answer["ok"] is False and "is not in the theme's own folder" in answer["error"], include  # refused
        for path in ("themes\\dark.json", "C:dark.json", "\\dark.json"):     # no one place
            assert "absolute path" in (await rig.call("import-palette", source="vscode", value=path))["error"], path
    asyncio.run(body())


@pytest.mark.parametrize("rig_kind,event", [(ShellRig, "shell"), (TabShellRig, "shell_tab")])
def test_a_shell_is_named_without_its_folder(tmp_path, rig_kind, event):
    # Catches: the whole path of a program in the log or in the words of the tab, because its folder is written with
    # the other slash.
    async def body():
        rig = rig_kind(tmp_path)                                             # three rows
        rig.hub.use_host(WINDOWS)                                            # told
        rig.adapters.env.shell_program = lambda: PROGRAM                     # as that environment answers
        await (rig.shown(KEYS[0]) if rig_kind is ShellRig else rig.tab_shown(KEYS[0]))  # one shell
        [p for p in rig.ptys if p.opened and p.opened.argv[0] == PROGRAM][0].end(3)  # it ends at once
        await rig.clock.advance(0)                                           # drawn
        named = [fields["name"] for kind, fields in rig.log.events if kind == f"{event}.started"]  # as logged
        return named, rig.hub.state()[event]["note"]                         # the words of the end
    named, words = asyncio.run(body())                                       # one run
    assert named == ["pwsh.exe"] and words.startswith("shell: pwsh.exe ended")  # the name alone
