"""`windows.pc`'s report on any host: who and where the person is does not reach it, and nothing makes it wait for
ever."""
import asyncio                                                               # a step that stands still
import errno                                                                 # how a refusal is numbered
import sys                                                                   # which system it says it is
from pathlib import Path                                                     # the person's folder
from types import SimpleNamespace                                            # a made-up answer

import pytest                                                                # a check that fails

from ade.adapters.windows import files                                       # what reads the person's folders
from tests.windows import pc, real_places                                    # under test


def test_the_report_holds_nobodys_name_folder_or_secret(tmp_path, monkeypatch):
    # Catches: the one file a person brings back from their PC, with their name, their folders, their account's number,
    # their address or a key of theirs in the words of a check that failed.
    monkeypatch.setattr(Path, "home", lambda: Path("C:\\Users\\Ada B"))      # as that system writes it
    monkeypatch.setattr(pc, "ROOT", Path("C:/Users/Ada B/Desktop/win-check/app"))  # where the check lies
    who = {"USERNAME": "Ada", "COMPUTERNAME": "HAL", "USERDOMAIN": "hal", "MADE_API_KEY": "sk-12.34",  # and a key
           "TEMP": "C:\\Users\\ADAB~1\\Temp"}                                # where that system cuts a name short
    for name, value in who.items():                                          # as that system gives them
        monkeypatch.setenv(name, value)                                      # each
    report = pc.Report(tmp_path / "report.md")                               # under test
    home, here = "C:\\Users\\Ada B\\x 'c:\\\\users\\\\ada b\\\\y'", "C:/Users/Ada B/Desktop/win-check/app/z"  # as said
    report.add("one", f"{home} {here}\nADA on Hal", True)                    # two lines
    report.add("two", "S-1-5-21-1-22-333-1001 has sk-12.34, a.b@made.example and Adams at the hall", False)
    report.add("three", "", None), report.add("four", "c:/users/adab~1/temp/a", True)  # one not run; written at once
    text = (tmp_path / "report.md").read_text("utf-8")                       # what is brought back
    assert "| one | <home>\\x '<home>\\\\y' <here>/app/z <name> on <pc> | ok |" in text  # one row a check
    assert "| two | <account> has <secret>, <mail> and Adams at the hall | NOT OK |" in text  # no other word is harmed
    assert "| three |  | not run |" in text and "| four | <temp>/a | ok |" in text  # no failure; no part of a name


def test_the_parts_print_their_accents_whole_whatever_the_pcs_own_letters_are(tmp_path, monkeypatch):
    # Catches: «La versione � incompatibile» in the report: a part writes the PC's own code page into a pipe, and what
    # it printed is read here as UTF-8.
    (tmp_path / "real_words.py").touch()                                     # one part
    monkeypatch.setattr(pc, "HERE", tmp_path)                                # the only one
    monkeypatch.setattr(pc, "LINE", ("-c", r"print('La versione \xe8 incompatibile')"))  # all that it does: a word of it
    for name, value in {"LC_ALL": "C", "PYTHONCOERCECLOCALE": "0", "PYTHONUTF8": "0"}.items():  # a PC without «è»
        monkeypatch.setenv(name, value)                                      # as the parts would have it
    pc.parts(pc.Report(tmp_path / "report.md"))                              # under test
    assert "La versione è incompatibile" in (tmp_path / "report.md").read_text("utf-8")  # as it was written


def test_a_look_at_the_persons_own_folders_names_none_of_their_files_when_it_fails(tmp_path, monkeypatch, capsys):
    # Catches: the name of a file in the person's Documents, or where they are, in the report that is brought back: the
    # system's own words for a refusal name the file.
    (tmp_path / "A private plan.txt").write_text("made up")                  # the one file there

    async def refused(_self, path, _most):
        """A read that fails, in the system's words."""
        raise OSError(errno.EINVAL, "made up", path)                         # with the file's name
    monkeypatch.setattr(files, "_marks", lambda path: 0x20)                  # an ordinary file, as that system says it
    monkeypatch.setattr(files.WinFsReader, "read_bytes", refused)            # the one read of that check
    monkeypatch.setattr(real_places, "place", lambda number: str(tmp_path))  # as if these were the Documents
    monkeypatch.setattr(real_places, "kind", lambda path: "an ordinary folder")  # that system's own look
    with pytest.raises(AssertionError) as said:                              # it fails
        real_places.test_a_folder_of_the_persons_own_is_read_as_any_other("Documents")  # that check
    text = str(said.value) + capsys.readouterr().out                         # all that it says
    assert text.startswith(f"Documents: OSError {errno.EINVAL} in ") and "refused" in text  # what, and where
    assert "private" not in text and str(tmp_path) not in text               # and of which file it does not say
    assert said.value.__suppress_context__                                   # nor does what is drawn around it


def test_a_step_that_stands_still_is_named_in_the_report_and_the_session_is_removed(tmp_path, monkeypatch):
    # Catches: a window that waits for ever, a report without the answers there were, or the check's own session left
    # among the person's.
    asked = []                                                               # what Claude Code was told

    async def answered(*words):
        """Any command of Claude Code: done."""
        asked.append(words)                                                  # kept
        return SimpleNamespace(stdout=b"2.1.354", code=0)                    # its version, or no matter

    async def there(*_):
        """The session started, and is not listed after its removal."""
        return True                                                          # so the steps begin

    async def still(report, _claude):
        """The first step: one answer, then nothing."""
        report.add("one answer", "there", True)                              # known by then
        await asyncio.sleep(60)                                              # longer than a step may take here

    made = SimpleNamespace(ask=answered, row=lambda: asyncio.sleep(0, {}), name="0a1b2c3d")  # its Claude Code
    for name, one in {"started": there, "listed": still, "STEP_S": 0.05, "ROOT": tmp_path / "app",
                      "Claude": lambda folder: made}.items():                # no program is run
        monkeypatch.setattr(pc, name, one)                                   # each
    monkeypatch.setattr(Path, "home", lambda: tmp_path)                      # nobody's
    monkeypatch.setattr(sys, "getwindowsversion", lambda: SimpleNamespace(build=1), raising=False)  # that system's own
    assert pc.main([str(tmp_path / "report.md"), "--yes", "--session"]) == 1  # not all is well
    text = (tmp_path / "report.md").read_text("utf-8")                       # what is brought back
    assert "| one answer | there | ok |" in text and "stood still for 0.05 s | NOT OK |" in text  # both said
    assert "«still»" in text and asked[-2:] == [("stop", made.name), ("rm", made.name)]  # which step; its own session


def test_a_pc_that_does_not_list_its_processes_holds_up_nobody(monkeypatch):
    # Catches: the last question of the check left without its answer because the PC refuses a list that adds to it.
    def refused():
        """The PC's list, which is not given."""
        raise PermissionError(13, "made up")                                 # as that system's calls fail
    monkeypatch.setattr(pc, "running", refused)                              # nothing is asked
    assert pc.programs_now() == {}                                           # not known
