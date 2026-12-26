"""The small made-up coding CLI of the third host (`fake_cli.py`) does what its description says of it
(`tests/native/other_cli.THIRD`), asked by `haides --check-cli` itself on whatever system runs this: what fails on a rented
machine is then that machine's or the app's, never this program's."""
import asyncio                                                               # a terminal's loop
import os                                                                    # what stands between two folders of a PATH
import shlex                                                                 # a path in a line of the shell
import sys                                                                   # this interpreter
from pathlib import Path                                                     # files

import pytest                                                                # the cases

from ade.adapters import hosted                                              # this system's terminal
from ade.cli import check_cli                                                # what asks it
from ade.model.cli_check import rest                                         # its waits, shorter here
from ade.model.cli_check.findings import GOES_ON, VIEW                       # what it has no part of
from tests.contract.test_pty_bridge import Seen                              # what a terminal's program did
from tests.desktop_rig import own_folders                                    # the test's own folders
from tests.native import other_cli                                           # its description; how a check is read


def on_a_path(folder: Path) -> None:
    """`madeup` in `folder`: this program, run by its name as this system runs one."""
    script = Path(__file__).with_name("fake_cli.py")                         # as it lies: it loads the file beside it
    if os.name == "nt":                                                      # a program is started there, never a script
        from tests.windows.programs import program                           # its maker, which loads on that system alone
        program(folder, "madeup", script)                                    # `madeup.exe`
        return                                                               # made
    line = f'#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(script))} "$@"\n'  # elsewhere a line of the shell
    (folder / "madeup").write_text(line, encoding="utf-8")                   # as a person's own
    (folder / "madeup").chmod(0o755)                                         # run by its name


def test_it_does_all_that_its_file_says(tmp_path, monkeypatch, capsys):
    # Catches: a made-up program that no longer says its state, its way back or its models as the app reads them.
    home = Path(own_folders(monkeypatch, tmp_path)["HOME"])                  # never the person's
    programs, file, work = tmp_path / "bin", tmp_path / "madeup.toml", tmp_path / "work"  # its own places
    for folder in (home, programs, work):                                    # made by the test
        folder.mkdir()
    on_a_path(programs)                                                      # as its person installs it
    monkeypatch.setenv("PATH", f"{programs}{os.pathsep}{os.environ['PATH']}")  # found there
    monkeypatch.setattr(rest, "STANDS_S", 0.2)                               # a word that stands is known sooner
    file.write_text(other_cli.THIRD, encoding="utf-8")                       # as its person writes it
    assert check_cli.main([str(file), "--prompt", "permission 0.1", "--folder", str(work)]) == 0  # it says what it does
    said = capsys.readouterr().out                                           # line by line
    assert other_cli.lacking(said) == [GOES_ON, VIEW], said                  # it keeps no server and has no view of its own
    assert "with the prompt on its screen" in said and "waits for a permission" in said  # the same session; its question


def test_a_session_of_it_is_there_again_with_what_was_said(tmp_path):
    # Catches: a made-up program that forgets, which the story on the third host would take for a fault of the app.
    line = [sys.executable, str(Path(__file__).with_name("fake_cli.py")), "--session", "0a1b2c3d"]  # one session of it

    async def life(typed: bytes) -> bytes:
        """The program in a terminal until it ended by its own word; all that it drew."""
        pty = hosted.new_pty()()                                             # as the app makes one
        seen = Seen(pty)                                                     # its output and its end
        await pty.open(line, str(tmp_path), {**os.environ, "MADEUP_HOME": str(tmp_path)}, 90, 30)  # its own folder
        await seen.until(lambda: b"\x1b[c" in seen.output)                   # it asks what its terminal is
        pty.feed_pty(b"\x1b[?62c")                                           # the answer
        await seen.until(lambda: b"state idle" in seen.output)               # it takes keys from now on
        pty.feed_pty(typed)                                                  # a person's line, or nothing
        await seen.until(lambda: b"you said how are you" in seen.output)     # answered now, or then
        pty.feed_pty(b"exit\r")                                              # its own word for its end
        await seen.until(lambda: any(kind == "exit" for kind, _ in seen.events))  # it left
        return bytes(seen.output)                                            # everything
    assert b"state done" in asyncio.run(life(b"how are you\r"))              # said in the first life
    assert b"state done" not in asyncio.run(life(b""))                       # and only read in the second


@pytest.mark.parametrize("said, why", [("haides: no file describes a CLI named madeup", "has 0 lines"),
                                       ("yes  starts in a terminal: made up\nno   says what it is doing", "has 2 lines")])
def test_a_check_that_broke_off_is_no_answer(said, why):
    # Catches: a run that takes «nothing was said» for «nothing is missing».
    with pytest.raises(other_cli.NotSo, match=why):                          # said whole
        other_cli.lacking(said)                                              # fewer lines than parts
