"""`model.hostile_path`: the texts that are never looked up as a path, one form a test over one table
(`tests.usecases.hostile_texts`), and the files that are never handed to another program by their name."""
import ntpath                                                                # that system's paths as Python reads them

import pytest                                                                # one test a form

from ade.model.hostile_path import ELSEWHERE, NAME, barred, starts           # the rules
from ade.model.path_form import LINUX, MACOS, WINDOWS, inner                 # the systems; the one form
from ade.model.paths import clean_clicked                                    # a click's text
from tests.usecases.hostile_texts import FORMS, PLAIN, TEXTS                 # the table


@pytest.mark.parametrize("form", FORMS)
def test_a_form_is_refused_where_looking_is_acting_and_is_a_plain_path_elsewhere(form):
    # Catches: one way to write another machine's folder, a device or a stream that reaches the disk; or a file of the
    # first two systems (`con.txt`, `a:b`) that opens no more.
    word, texts = FORMS[form]                                                # the rule's word for it
    for text in texts:                                                       # each way to write it
        assert barred(inner(text, WINDOWS), WINDOWS) == word, text           # refused, and why
        assert barred(text) is barred(text, LINUX) is barred(text, MACOS) is None, text  # a path there


@pytest.mark.parametrize("text", PLAIN)
def test_a_plain_path_is_never_refused(text):
    # Catches: a file that opens nothing there because its name looks like a device's, or a path's own `.` and `..`
    # read as a name's last dot.
    assert barred(inner(text, WINDOWS), WINDOWS) is None                     # looked up as any other


def test_a_click_opens_nothing_the_rule_refuses():
    # Catches: a click's text judged before its quotes, its dot and its `:12` are taken off, so that what is left is
    # looked up unread; or a sentence's last dot that keeps a file from opening.
    for text in TEXTS:                                                       # each hostile text, clicked
        found = clean_clicked(text, WINDOWS)                                 # what is left of it, if anything
        assert found is None or barred(found.value, WINDOWS) is None, text   # never one that is refused
    for text in ("\\\\host\\share\\a.txt:12", '"\\\\host\\share\\a.txt"', "Read(//host/share/a.txt)", "`src\\nul`",
                 "(con.txt:3:1)", "a.txt:x:12", "Update(\\\\host\\share\\a.txt:12)", "\\\\?\\UNC\\h\\s\\a.txt."):
        assert clean_clicked(text, WINDOWS) is None, text                    # whatever stands around it
    assert clean_clicked("a.txt.", WINDOWS).value == clean_clicked("a.txt:3", WINDOWS).value == "a.txt"  # a sentence's


def test_a_folder_already_trusted_lets_its_own_machine_through_and_no_other():
    # Catches: a checkout on a network folder where no file opens; or one that opens the door to every machine, or to
    # another share of its own.
    near = "//files/people/app"                                              # a session runs there
    for path in ("//files/people/app/a.py", "//FILES/people/other/a.py", "//files/people", "C:/a.py", "src/a.py"):
        assert barred(path, WINDOWS, near) is None, path                     # the same share, a drive, a relative path
    for path in ("//files/admin/a.py", "//files2/people/a.py", "//files", "//./pipe/x", "//?/x", "//files/people2/a"):
        assert barred(path, WINDOWS, near) == ELSEWHERE, path                # any other
    assert barred("//files/people/app/nul", WINDOWS, near) == NAME           # and its names are judged


def test_only_the_names_below_the_trusted_folder_are_judged():
    # Catches: a checkout under a folder with an odd name where nothing opens; or that name let through anywhere else,
    # the folder itself included, with or without its last slash.
    near = "C:/aux/app"                                                      # made by a program that could
    assert barred("c:/AUX/app/src/a.py", WINDOWS, near) is barred("C:/aux/app/", WINDOWS, "C:/aux") is None  # below it
    for path in ("C:/aux/other/a.py", "C:/aux/app-side/a.py", "C:/aux/app/src/nul"):  # beside it; a device below it
        assert barred(path, WINDOWS, near) == NAME, path                     # judged from the drive
    for path in ("C:/a/con", "C:/a/con/", "//files/people/nul/"):            # a folder a person named, on any machine
        assert barred(path, WINDOWS, near=path) == NAME, path                # judged as a whole


def test_the_rule_agrees_with_pythons_own_reading_of_a_name():
    # Catches: a name judged with the slash or the drive that stands before it, so that `a:b` alone passes for a drive.
    for name in {name for text in (*TEXTS, *PLAIN) for name in inner(text, WINDOWS).split("/")}:  # every name of both
        assert (barred(f"C:/x/{name}/y", WINDOWS) is not None) == ntpath.isreserved("C:\\x\\" + name), name


@pytest.mark.parametrize("name", [
    "run.bat", "RUN.BAT", "tool.lnk", "a.js", "src/a.py", "a.txt.exe", ".cmd", "setup.msi", "a.ps1", "page.hta", "x.scr",
    "a.reg", "a.url", "a.vbs", "a.jar", "a.sh", "a.settingcontent-ms", "a.search-ms"])
def test_a_file_that_opening_would_start_is_known_by_its_name(name):
    # Catches: «open with the default program» that runs what a session wrote; an ending in capitals, or after another
    # one, taken for a document.
    assert starts(name, WINDOWS) is True                                     # where a name is enough
    assert starts(name) is starts(name, MACOS) is False                      # where the file itself is looked at


@pytest.mark.parametrize("name", [
    "README.md", "a.txt", "Makefile", "bat", "a.bat.txt", "a.html", "a.png", "a.json", "a.csv", "a.pdf", "a.toml"])
def test_a_document_is_not_taken_for_a_program(name):
    # Catches: a document that opens nowhere there, because a part of its name reads as a program's ending.
    assert starts(name, WINDOWS) is False                                    # shown by its program
