"""Paths longer than the system takes without a mark (259 characters), on the real system: a checkout's, Claude Code's
and the app's own. Everything is made with the mark, under the test's own folder.

A machine can lift that limit for the programs that ask for it, and Python asks
(https://docs.python.org/3.14/using/windows.html#removing-the-max-path-limitation). Where it does, these would pass
without the mark as well: what the machine does is printed, and `lab_long.py` runs them again with the limit in force.
"""
import asyncio                                                               # the readers are coroutines
import os                                                                    # two links
import winreg                                                                # what this machine does with long paths
from pathlib import Path                                                     # files

import pytest                                                                # a read that must fail

from ade.adapters.claude.transcript_reader import TranscriptReader           # under test
from ade.adapters.control_file import ControlFile                            # the control file
from ade.adapters.log import Log                                             # the app's log
from ade.adapters.record_store import RecordStore                            # a store of the data folder
from ade.adapters.settings_store import SettingsStore                        # the settings and the palettes
from ade.adapters.windows import claim, files                                # the claim; the checkout's reader
from ade.adapters.windows.env import BELOW, WinEnv                           # the folders
from ade.model.path_form import MOST                                         # the longest path without a mark
from ade.model.record import Record                                          # an empty one
from ade.model.tree import FILE, DirEntry                                    # what a listing holds

SWITCH = r"SYSTEM\CurrentControlSet\Control\FileSystem"                      # where the machine says it
SESSION = "0b0b0b0b-0000-4000-8000-00000000made"                             # as long as a session's id


def lifted() -> bool:
    """Whether this machine lifts the limit for a program that asks."""
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, SWITCH) as key:           # read only
        try:
            return bool(winreg.QueryValueEx(key, "LongPathsEnabled")[0])     # 1: lifted
        except FileNotFoundError:                                            # never set
            return False                                                     # in force


def marked(path: Path) -> Path:
    """An absolute path with the mark, written here on its own: the checks do not lean on what they check."""
    return Path(f"\\\\?\\{path}")                                            # its slashes are that system's


def form(path: Path) -> str:
    """A path in the app's form."""
    return str(path).replace("\\", "/")                                      # its other slash


def test_what_this_machine_does_with_a_long_path(tmp_path):
    # Catches: the rest of this file passing for a reason that has nothing to do with the app.
    deep = tmp_path / ("a" * 120) / ("b" * 120)                              # past the limit with any name in it
    marked(deep).mkdir(parents=True), (marked(deep) / "file.txt").write_text("made up")  # made with the mark
    print(f"the limit on long paths is {'lifted' if lifted() else 'in force'} on this machine")  # said in the report
    if lifted():                                                             # nothing to see here
        assert (deep / "file.txt").read_text() == "made up"                  # as the system promises
        return                                                               # the rest proves less
    with pytest.raises(OSError):                                             # «not there»
        (deep / "file.txt").read_text()                                      # without the mark


def test_a_deep_checkout_is_listed_searched_and_read(tmp_path):
    # Catches: a file deep in `node_modules` that is «not there», a picture that is not drawn, a folder of just the
    # length a listing no longer takes, or a printed path that is not found one folder down.
    reader, short = files.WinFsReader(), tmp_path / "c"                      # under test; a checkout
    for length in (254, 255, 256, 258, 259, 260, 300):                       # around the two limits, and past them
        folder = short / ("d" * (length - len(str(short)) - 1 - 40)) / ("e" * 39)  # exactly that long
        assert len(str(folder)) == length                                    # as said
        marked(folder).mkdir(parents=True)                                   # made with the mark
        (marked(folder) / "è.txt").write_text("made up", encoding="utf-8")   # one file in it
        assert asyncio.run(reader.list_dir(form(folder), form(short))) == [DirEntry("è.txt", FILE)], length  # there
        assert asyncio.run(reader.list_folders(form(folder.parent))) == [folder.name], length  # and its folder
        assert asyncio.run(reader.read_text(f"{form(folder)}/è.txt", 99)) == ("made up", False), length  # read
        assert asyncio.run(reader.read_bytes(f"{form(folder)}/è.txt", 4)) == (b"made", True), length  # as a picture
        assert asyncio.run(reader.resolve(f"{form(folder)}/È.TXT")) == f"{form(folder)}/è.txt", length  # its own name
        held = asyncio.run(reader.folders_holding(form(short), f"{folder.name}/è.txt", 9))  # one folder down
        assert (folder.parent.name, f"{form(folder)}/è.txt") in held, length  # where it is


def test_a_link_to_another_computer_is_seen_however_deep_it_stands(tmp_path):
    # Catches: a link to a deep place, as package managers make them, where a second link leads to another computer:
    # without the mark that second one looks like nothing at all, and this machine signs in there.
    below, near = Path("a" * 120, "b" * 120), tmp_path / "near"              # past the limit from here; a short name
    marked(tmp_path / below).mkdir(parents=True)                             # made with the mark
    try:
        os.symlink("\\\\localhost\\C$", marked(tmp_path / below / "net"), target_is_directory=True)  # another PC's
        os.symlink(below / "net", near, target_is_directory=True)            # a link to that link, from where it stands
    except OSError as error:                                                 # an ordinary account may not make one
        print(f"no link can be made by this account ({error.winerror}): not tried here")  # said in the report
        return                                                               # nothing to look at
    with pytest.raises(OSError, match=files.ELSEWHERE):                      # that sentence, and nobody was asked
        asyncio.run(files.WinFsReader().resolve(f"{form(near)}/Windows"))    # a folder that is there, if followed
    assert near.name not in asyncio.run(files.WinFsReader().list_folders(form(tmp_path)))  # nor in a search


def test_a_deep_checkouts_transcripts_are_found_and_read(tmp_path):
    # Catches: a session in a deep folder with no subagents and no Diff group; and a file called as a device, listed
    # with the others and then read for ever.
    config = tmp_path / ".claude"                                            # Claude Code's folder
    project = config / "projects" / ("C--Users-made-" + "up-" * 60)          # named after a checkout's whole path
    helpers = project / SESSION / "subagents"                                # its subagents'
    marked(helpers).mkdir(parents=True)                                      # with the mark, as each file below
    written = {project / f"{SESSION}.jsonl": b"one\n", project / "CON.jsonl": b"two\n",
               helpers / "agent-a10c4cbb094cbabc3.jsonl": b"three\n",
               helpers / "agent-a10c4cbb094cbabc3.meta.json": b'{"agentType": "Explore"}'}  # what is there
    for path, data in written.items():                                       # each file
        marked(path).write_bytes(data)                                       # past the limit
    reader = TranscriptReader(WinEnv({"USERPROFILE": str(tmp_path)}))        # under test

    async def body():
        path, device = await reader.find_transcript(SESSION), await reader.find_transcript("CON")  # by their ids
        listed, found = await reader.newest_transcripts(9), await reader.subagent_files(path)  # and by a listing
        reads = [await reader.read_from(path, 0), await reader.read_end(path), await reader.read_start(device),
                 await reader.read_from(found[0].transcript, 0)]             # each read there is
        return {one.session_id for one in listed.files}, listed.unreadable, [one.meta for one in found], reads
    names, refused, metas, reads = asyncio.run(asyncio.wait_for(body(), 20))  # a device's read would not end
    assert names == {SESSION, "CON"} and refused == 0 and metas == [{"agentType": "Explore"}]  # all of them
    assert reads == [(b"one\n", 4), (b"one\n", 0), b"two\n", (b"three\n", 6)]  # each file's own
    print(f"a subagent's file was read at {len(str(helpers)) + 36} characters")  # said in the report


@pytest.mark.parametrize("long", [False, True], ids=["an ordinary folder", "a folder past the limit"])
def test_the_apps_own_files_wherever_its_folder_is(tmp_path, long):
    # Catches: a setting, a palette, the record or the control file that cannot be written, or a backend that cannot
    # claim its folder, on a PC whose person has a long one.
    local = tmp_path / ("a" * 100) / ("b" * 100) / ("c" * 60) if long else tmp_path / "Local"  # where it is told
    env = WinEnv({"USERPROFILE": str(tmp_path), "LOCALAPPDATA": str(local)})  # by the person's variables
    held = claim.claim(env)                                                  # as a start does: the folder is made
    assert held is not None and claim.claim(env) is None                     # one backend
    settings, name = SettingsStore(env), "n" * 200                           # a palette's longest name
    settings.save_settings({"size": 12}), settings.write_theme(name, {"name": name})  # written whole
    assert settings.load_settings() == {"size": 12} and ".refused-" in settings.set_aside_settings()  # and a copy
    assert settings.list_themes() == [name] and settings.read_theme(name) == {"name": name}  # listed and read
    asyncio.run(RecordStore(env).write(Record("made up", {})))               # the record
    assert asyncio.run(RecordStore(env).read("20261222T000000Z")).record.folder == "made up"  # as written
    Log(env).event("start.environment", state="made up")                     # one line
    control = ControlFile(env)                                               # the client reads it
    control.write("http://127.0.0.1:1234", "made-up")                        # as a backend that serves
    assert control.read().token == "made-up"                                 # as written
    control.remove(), held.release()                                         # a clean end
    assert control.read() is None                                            # nothing left behind
    needed = len(str(local / "haides")) + BELOW > MOST                       # the machine's temporary folder counts too
    assert (needed or not long) and str(env.app_dirs().data).startswith("\\\\?\\") is needed  # the mark only there
