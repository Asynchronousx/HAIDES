"""The third-party notices of a package built natively (`packaging/notices.py` with `--output`): the parts one system
alone carries are in its own text, with their project's licence, and in no other; each text names the list its versions
are of and where Electron's two files lie. Made-up packages; the repository's own file is checked by `test_notices.py`.
"""
import json                                                                  # the window's lock
from pathlib import Path                                                     # files

from tests.unit.test_notices import notices                                  # the maker, loaded once

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
sources = notices.sources                                                    # its readers
# What a library says of itself: a name filled to four bytes, then the value, two bytes a letter
STATED = "FileVersion".encode("utf-16-le") + b"\0\0\0\0" + "1.25.2609.30003".encode("utf-16-le") + b"\0\0"


def site(tmp_path: Path, stated: bytes = STATED) -> Path:
    """A folder of installed packages that holds the console's, its library stating a version."""
    info = tmp_path / "pywinpty-3.1.2.dist-info"                             # as an installer writes it
    info.mkdir()                                                             # its metadata
    (info / "METADATA").write_text("Metadata-Version: 2.4\nName: pywinpty\nVersion: 3.1.2\nLicense: MIT\n", encoding="utf-8")
    (tmp_path / "winpty").mkdir()                                            # its files
    (tmp_path / "winpty" / "conpty.dll").write_bytes(b"MZ\0" + stated)       # the library
    return tmp_path                                                          # read by the maker


def test_the_consoles_two_files_are_named_with_their_own_projects_licence(tmp_path):
    # Catches: Microsoft's two files shipped under the licence of the package that carries them, or without a word.
    entries = sources.console_entries(site(tmp_path), {"pywinpty": "3.1.2"}, "MIT License\nCopyright (c) Microsoft\n")
    assert [(e.group, e.name, e.version, e.licence) for e in entries] == [
        ("console", "conpty.dll and OpenConsole.exe", "1.25.2609.30003", "MIT")]  # as the library states it
    assert "Copyright (c) Microsoft" in entries[0].texts[0].body             # the project's own text
    assert sources.console_entries(tmp_path, {"aiohttp": "3.14.5"}, "") == []  # no other list carries them


def test_a_library_that_states_no_version_gives_none(tmp_path):
    # Catches: a version made up, or a reader that stops on a file without one.
    assert sources.stated_version(b"MZ" + "text".encode("utf-16-le") * 40) == ""  # no such resource, other letters
    entries = sources.console_entries(site(tmp_path, b""), {"pywinpty": "3.1.2"}, "MIT")  # asked of such a file
    assert entries[0].version == ""                                          # `check` names a part without a version


def test_the_licence_kept_is_the_consoles_projects_own():
    # Catches: another project's text in the place of Microsoft's.
    text = (REPO / "packaging" / "licences" / "microsoft-terminal-LICENSE.txt").read_text(encoding="utf-8")  # the copy
    assert "Copyright (c) Microsoft Corporation. All rights reserved." in text and "MIT License" in text  # as published


def test_a_text_says_whose_list_it_is_of_and_where_electrons_files_lie():
    # Catches: a package whose notices name another system's list, or a place where its files are not.
    lock = json.loads((REPO / "shell" / "package-lock.json").read_text(encoding="utf-8"))  # the window's
    entries = [sources.electron_entry(lock, "in the app's own folder"),      # where this system has them
               sources.Entry("python", "aiohttp", "3.14.5", "Apache-2.0 AND MIT", ())]  # one library
    text = notices.render(entries, "requirements-other.txt")                 # its own text
    assert "packaging/requirements-other.txt pins" in text and "packaging/requirements.txt" not in text  # its list
    assert "LICENSES.chromium.html, in the app's own folder" in text         # its place
    assert "## The terminals' library" not in text                           # a group without a part is left out
