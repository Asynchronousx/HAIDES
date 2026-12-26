"""No text reaches the disk of the third system before it was judged as text (`model.hostile_path`), through the whole
backend (`third_rig`): every command that takes a path is given every text of the one table (`hostile_texts`), then the
ways in that are no command: a transcript, a theme, a link on the disk. What was asked is read by Python's own rules of
that system's paths (`ntpath`), not by the app's. There, to look is to act: a pointer resting on `\\\\host\\share` would
sign in to that machine.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # a theme, as its writer writes it
import ntpath                                                                # that system's paths as Python reads them
from pathlib import Path                                                     # the fake environment's home

import pytest                                                                # one test a command

from ade.model.path_form import WINDOWS, inner, is_absolute                  # the system; its one form
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from ade.usecases.file_acts import STARTS                                    # the refusal's words
from ade.usecases.folders import FolderPicker                                # the dialog's use case
from tests.fakes.folder_dialog import FakeFolderDialog                       # the dialog, made up
from tests.start_choice import CHOICE                                        # every start's model and effort
from tests.usecases.hostile_texts import FORMS, PLAIN, TEXTS                 # the one table
from tests.usecases.resume_rig import sid                                    # a conversation no row holds
from tests.usecases.third_rig import (A, APP, HOME, OTHER, SID, SIDE, ThirdEnv, ThirdFs, ThirdRig,  # the backend
                                      back, placed)                          # there
from tests.usecases.worked_rig import lines, worked                          # file tools' calls with their results

IN_A, PAST = {"session": A}, {"session_id": sid("00000c01")}                 # the session asked about; one resumed
SHOWN = {                                                                    # command → its path, its other arguments:
    "open-file": ("path", {}), "reveal-file": ("path", {}), "open-default": ("path", {}),  # what the page read from
    "ls": ("path", IN_A), "file": ("path", IN_A), "file-diff": ("path", IN_A), "worktree": ("path", {}),  # a screen, a
    "diff-unfold": ("path", {"unfolded": True}), "filter-folder": ("folder", {}),  # list, a transcript, or a field as
    "link": ("text", {}), "open-link": ("text", {}), "reveal-link": ("text", {}),  # it is typed, a key at a time
    "folders": ("typed", {}), "resumable": ("folder", {}), "reference": ("path", {"first": 1}),
    "file-formatted": ("path", IN_A), "file-picture": ("path", IN_A), "start-choice": ("folder", {}),
    "models": ("folder", {})}
NAMED = {                                                                    # what a person names whole, then presses
    "start": ("folder", CHOICE), "resume": ("folder", PAST), "trust": ("folder", PAST), "agent-view": ("folder", CHOICE),
    "import-palette": ("value", {"source": "vscode"})}                       # a network folder may be meant
MADE = {"account-add"}                                                       # makes its folder when it is not there
UNREAD = {"open-file", "diff-unfold", "filter-folder"}                       # keep or compare the text, ask nothing
PLAINLY = {"worktree": back(OTHER), "resumable": back(SIDE), "folders": "D:\\", "open-default": "README.md",
           "file-formatted": "README.md",  # else
           "start-choice": back(SIDE), "models": back(SIDE)}                                        # a.py
SHARES = {t for form in ("a network folder", "a network folder with the other slash") for t in FORMS[form][1]
          if is_absolute(inner(t, WINDOWS), WINDOWS)}                        # a machine and a folder of it, named whole


def acts(path: str) -> bool:
    """Whether asking that system about `path` does more than read a file or a folder of a drive."""
    drive, root, rest = ntpath.splitroot(path)                               # Python's own reading
    return drive[1:2] != ":" or not root or ntpath.isreserved(rest)          # another machine, a device; no one place


def beyond(asked: list[str], text: str) -> set[str]:
    """What was asked that is hostile, but for the one network folder that `text`, a person's own, names whole."""
    own = ntpath.splitroot(inner(text, WINDOWS))[0] if text in SHARES else None  # `//host/share`
    return {path for path in asked if acts(path) and ntpath.splitroot(path)[0] != own}  # another's, or a device


def watched(rig) -> list[str]:
    """Every path handed over from now on: to the disk, git, the file manager, the default program and a palette's
    reader, in one list."""
    asked = rig.fs.asked                                                     # the disk keeps its own
    asked.clear()                                                            # from now on

    def kept(call):
        """`call`, the path it is given kept first."""
        def called(path, *rest):
            """As the fake answers."""
            asked.append(str(path))                                          # in order
            return call(path, *rest)                                         # its own answer
        return called                                                        # in its place
    for holder, names in ((rig.files, ("exists", "reveal")), (rig.adapters.default_app, ("open",)), (rig.git, ("run",)),
                          (rig.adapters.store, ("read_import_file",))):      # each way out
        for name in names:                                                   # each call of it
            setattr(holder, name, kept(getattr(holder, name)))               # listened to
    return asked                                                             # read by the test


def run(tmp_path, body, **args) -> None:
    """`body(rig)` over a rig of its own, its row followed."""
    async def whole():
        """The rig started, then the test."""
        rig = ThirdRig(tmp_path, **args)                                     # the backend
        await rig.start()                                                    # A followed
        await body(rig)                                                      # the test's own
    asyncio.run(whole())                                                     # one loop


async def sent(rig, name: str, text: str, taken: dict) -> dict:
    """The command `name` with `text` as its path, and what it started awaited; its answer."""
    argument, rest = taken[name]                                             # where the text goes
    answer = await asyncio.wait_for(rig.call(name, **{argument: text}, **rest), 5)  # refused, or answered
    await rig.settled()                                                      # what it set off
    assert "asked about" not in str(answer) and "git was run in" not in str(answer), (text, answer)  # a fake's refusal
    return answer                                                            # for the test


def test_every_command_that_takes_a_path_is_in_the_sweep(tmp_path):
    # Catches: a command added later that takes a path and is given no hostile text by any test.
    async def body(rig):
        taking = {spec["name"] for spec in rig.table.listing() if any(a["type"] == "path" for a in spec["args"])}
        assert taking and taking <= {*SHOWN, *NAMED, *MADE}                  # each of them below
    run(tmp_path, body)


@pytest.mark.parametrize("name", SHOWN)
def test_no_hostile_text_a_command_is_given_is_looked_up(tmp_path, name):
    # Catches: a file opened, a folder unfolded, a pointer resting on a word, a key typed in the folder field, that asks
    # another machine, a device or a stream there.
    async def body(rig):
        if name == "start-choice":                                           # with one account it looks for nothing
            more = {"name": "made-up", "folder": back(f"{HOME}/made-up")}    # one more
            assert (await rig.table.call("account-add", more, PAGE_CALLER))["ok"]
        asked = watched(rig)                                                 # from now on
        for text in TEXTS:                                                   # the whole table
            await sent(rig, name, text, SHOWN)                               # whatever it answers
            assert [path for path in asked if acts(path)] == [], text        # nothing but a drive's files was asked
        opened = [*rig.files.revealed, *rig.adapters.default_app.opened, *filter(None, [rig.hub.view.file])]  # shown
        prose = {"open-link": ["README.md"], "reveal-link": [f"{APP}/README.md"]}  # a sentence's last dot, clicked
        assert opened == prose.get(name, [])                                 # is no part of a name; nothing else opened
        for text in PLAIN:                                                   # and the texts that are paths:
            await sent(rig, name, text, SHOWN)                               # whatever it answers
            assert [path for path in asked if acts(path)] == [], text        # asked about as whole paths, or not at all
        asked.clear()                                                        # the sweep does see what is asked:
        await sent(rig, name, PLAINLY.get(name, "src\\a.py"), SHOWN)         # a plain path
        assert bool(asked) is (name not in UNREAD)                           # is looked up
    run(tmp_path, body)


def test_no_hostile_name_of_a_film_or_a_page_is_looked_up(tmp_path):
    # Catches: a press on a film, which looks at the file before it is opened outside, or a view of a page, that asks
    # another machine, a device or a stream there; one that is opened.
    async def body(rig):
        asked = watched(rig)                                                 # from now on
        for text in TEXTS:                                                   # the whole table, each under a harmless ending
            for name, args in (("open-file", {"path": f"{text}.mp4"}), ("open-default", {"path": f"{text}.pdf", "listed": True}),
                               ("file-formatted", {**IN_A, "path": f"{text}.html"})):  # the three that look
                await rig.table.call(name, args, PAGE_CALLER)                # whatever it answers
                assert [path for path in asked if acts(path)] == [], (name, text)  # nothing but a drive's files
        assert rig.adapters.default_app.opened == []                         # nothing opened
        asked.clear(); await rig.table.call("open-file", {"path": "made\\up.mp4"}, PAGE_CALLER)  # the sweep does see it:
        assert asked                                                         # a plain film is looked for
    run(tmp_path, body)


@pytest.mark.parametrize("name", NAMED)
def test_a_person_may_name_a_network_folder_and_nothing_else_hostile(tmp_path, name):
    # Catches: a session started in a device's name or in a folder whose last dot the system drops; or a network folder a
    # person names whole refused with the rest.
    async def body(rig):
        asked = watched(rig)                                                 # from now on
        for text in TEXTS:                                                   # the whole table
            answer = await sent(rig, name, text, NAMED)                      # pressed
            if text in SHARES:                                               # a machine and its folder
                assert beyond(asked, text) == set(), text                    # that one at most
            else:
                assert [path for path in asked if acts(path)] == [] and answer["ok"] is False, text  # refused as text
            asked.clear()                                                    # the next one apart
        await sent(rig, name, "\\\\files\\people\\app", NAMED)                # a plain network folder
        assert asked == ["//files/people/app"] or name == "agent-view"       # asked about: it was named
    run(tmp_path, body)


def test_an_account_is_never_kept_on_another_machine_or_under_a_device_s_name(tmp_path):
    # Catches: a login kept in a folder of the network, or a folder made (or its links followed) in a device's name,
    # because the disk was asked before the text was judged. A network folder is refused here too, named whole or not.
    async def body(rig):
        store, asked = rig.adapters.added, watched(rig)                      # from now on
        rig.adapters.accounts.current = f"{HOME}/.claude"                    # the default account's folder, there
        real = store.real

        async def followed(folders):
            asked.extend(folders)                                            # each of them is looked up
            return await real(folders)
        store.real = followed
        for text in (*TEXTS, back(f"{HOME}/work")):                          # the whole table, then a plain folder
            assert asked == store.made == store.writes == [], text           # nothing of the text before this one
            answer = await rig.table.call("account-add", {"name": "made-up", "folder": text}, PAGE_CALLER)
            assert answer["ok"] is (text not in TEXTS), (text, answer)       # refused as text
        assert asked == [f"{HOME}/work", f"{HOME}/.claude"] and store.made == [f"{HOME}/work"]  # in the one form
    run(tmp_path, body)


def test_the_folder_dialog_opens_at_no_hostile_text(tmp_path):
    # Catches: «browse» pressed over a device's name in the field, which is then read to find where the dialog opens.
    dialog, fs = FakeFolderDialog(), ThirdFs(APP)                            # the fakes
    picker = FolderPicker(dialog, fs, ThirdEnv(tmp_path, home=Path(back(HOME))))  # as the launcher builds it
    picker.use_host(WINDOWS)                                                 # as the launcher will tell it
    for text in TEXTS:                                                       # the whole table
        assert asyncio.run(picker.pick(text)) == {"path": None}, text        # cancelled
        assert beyond(fs.asked, text) == set(), text                         # its own machine at most, when it names one
        fs.asked.clear()                                                     # the next one apart
    assert set(dialog.asked) == {HOME, APP}                                  # the home, or the folder it lies in


def test_a_transcript_never_leads_to_another_machine(tmp_path):
    # Catches: the folders a session worked in looked up on every machine its transcript names, by themselves, at each
    # reading.
    async def body(rig):
        asked = watched(rig)                                                 # from now on
        calls = [worked(f"t{i}", "Write", text) for i, text in enumerate((*TEXTS, back(f"{OTHER}/other.py")))]
        rig.reader.write(SID, lines(*calls))                                 # as Claude Code records them
        rows = await rig.done("worktrees", session=A)                        # the folders worked in
        await rig.settled()                                                  # and the changes read again
        assert [r["folder"] for r in rows] == [APP, SIDE, OTHER]             # the plain one is found
        assert asked and [path for path in asked if acts(path)] == []        # nothing else was looked up
    run(tmp_path, body)


def test_a_theme_never_leads_out_of_its_folder(tmp_path):
    # Catches: a theme from the network whose `include` signs in to its writer's machine, or reads a device for ever.
    async def body(rig):
        path, asked = f"{HOME}/themes/bad.json", watched(rig)                # the theme a person chose
        for text in TEXTS:                                                   # as its `include`
            rig.adapters.store.imports[path] = json.dumps({"name": "made-up", "type": "dark", "include": text})
            answer = await rig.call("import-palette", source="vscode", value=back(path))  # imported
            assert answer["ok"] is False and "is not in the theme's own folder" in answer["error"], text  # refused
        assert set(asked) == {path}                                          # the theme itself, and nothing it names
    run(tmp_path, body)


def test_a_session_on_a_network_folder_opens_its_own_files_only(tmp_path):
    # Catches: a checkout on another machine where no file opens; or one that lets another machine's, another share's or
    # a device's name through.
    share = "//files/people/app"                                             # A runs there

    async def body(rig):
        for name, seen in (("open-file", lambda: rig.hub.view.file), ("open-link", lambda: rig.hub.view.file)):  # both
            await sent(rig, name, "src\\a.py", SHOWN | NAMED)                # a row of Files, a click
            assert seen() == "src/a.py", name                                # shown
        nodes = (await rig.done("ls", session=A, path="src"))["nodes"]       # its folders
        assert [n["path"] for n in nodes] == ["src/a.py"]                    # listed
        asked = watched(rig)                                                 # from now on
        for text in TEXTS:                                                   # the whole table
            for name in ("open-file", "ls", "link", "worktree"):             # a row, a folder, a pointer, a pick
                await sent(rig, name, text, SHOWN)                           # whatever it answers
        assert {path for path in asked if not path.startswith(share) and acts(path)} == set()  # no other machine's
        assert not any(ntpath.isreserved(ntpath.splitroot(path)[2]) for path in asked)  # and no device of it
    fs = f"{share}/src/a.py"                                                 # its one file

    async def whole():
        """The rig with the network folder in it, then the test."""
        rig = ThirdRig(tmp_path, cwd=back(share))                            # as Claude Code lists it
        rig.fs.add_file(fs, "made up"), rig.fs.add_checkout(share)           # on that machine, with its repository
        rig.checkout(share, ())                                              # a repository
        await rig.start()                                                    # A followed
        await body(rig)                                                      # the test's own
    asyncio.run(whole())                                                     # one loop


@pytest.mark.parametrize("name", ["run.bat", "src\\tool.LNK", "page.js", "notes.txt"])
def test_a_file_that_opening_would_start_is_never_handed_on(tmp_path, name):
    # Catches: «open with the default program» that runs what a session wrote; or a link with a document's name that
    # leads to one that runs.
    async def body(rig):
        rig.fs.add_link("notes.txt", placed(f"{APP}/run.bat"))               # a document's name, a program behind it
        for made in ("run.bat", "src/tool.LNK", "page.js"):                  # what a session wrote
            rig.fs.add_file(made, "made up")                                 # on that disk
        asked = watched(rig)                                                 # from now on
        answer = await rig.call("open-default", path=name)                   # the row's act
        assert answer["ok"] is False and answer["error"] == f"not opened: {name}: {STARTS}"  # said, by its name
        assert rig.adapters.default_app.opened == []                         # handed to nobody
        assert bool(asked) is (name == "notes.txt")                          # only a link had to be followed
    run(tmp_path, body)
