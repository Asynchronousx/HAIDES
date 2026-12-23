"""The desktop's autostart entry (`adapters/autostart`), on folders of the test's own: `on` writes it
with `Exec`, `TryExec`, `Path` (the expected lines written out here, never split by the adapter's own
reader), leaves an identical one unchanged, refuses when `ade` does not import there or a value cannot
be written; `off` removes only its own; `status` in each of its five cases. The interpreter is a small script that
runs this test's own interpreter, placed at paths with a space, `$`, `%` and `\\`.
"""
import asyncio                                                               # `on` is async
import os                                                                    # the entry's mode
import stat                                                                  # its mode
import sys                                                                   # this interpreter
from pathlib import Path                                                     # folders

import pytest                                                                # the cases

from ade import __main__ as entry                                            # `ade --autostart …`
from ade.adapters import autostart as module                                 # under test
from ade.adapters import host                                                # the host, forced
from ade.adapters.backend_start import FOLDER                                # the folder that holds the package
from ade.adapters.env import Env                                             # over a made-up environment
from tests.desktop_rig import own_folders                                    # the test's own folders

SCRIPT = '#!/bin/sh\nexec {python} "$@"\n'                                   # runs this test's interpreter
PATH = "/made-up/bin:/usr/bin"                                               # the PATH the entry carries
COMMENT = "Comment=The HAIDES backend, started without a window; the command haides opens its window"


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder."""
    return own_folders(monkeypatch, tmp_path)                                # never the person's


def interpreter_at(folder: Path) -> str:
    """A script named `python` in `folder` that runs this test's interpreter: its path is the one written."""
    folder.mkdir(parents=True, exist_ok=True)                                # made here
    script = folder / "python"                                               # the interpreter's name
    script.write_text(SCRIPT.format(python=sys.executable), encoding="utf-8")  # an absolute path, no shell word
    script.chmod(0o755)                                                      # runnable
    return str(script)                                                       # as written in the entry


def adapter(own, interpreter: str, folder: Path = FOLDER, **values) -> module.Autostart:
    """The adapter over a made-up environment: the test's folders, `PATH`, and `values` (the config variable)."""
    environ = {"HOME": own["HOME"], "XDG_CONFIG_HOME": own["XDG_CONFIG_HOME"], "PATH": PATH, **values}
    return module.Autostart(Env(environ), interpreter, folder)                # the real class


def written(own) -> Path:
    """Where the entry is: `$XDG_CONFIG_HOME/autostart/haides.desktop`."""
    return Path(own["XDG_CONFIG_HOME"]) / "autostart" / "haides.desktop"     # the specification's §2.1


def test_on_writes_the_entry_as_decided(own, tmp_path):
    # Catches: a login backend with no `claude` and the wrong config folder (the two values not
    # carried), an entry that starts nothing once the checkout moved (no `TryExec`), or one that imports `ade` from
    # wherever the desktop starts it (no `Path`).
    python = interpreter_at(tmp_path / "venv" / "bin")                       # a plain path
    said = asyncio.run(adapter(own, python, CLAUDE_CONFIG_DIR="/made-up/claude config").on())
    assert written(own).read_text(encoding="utf-8") == "\n".join([
        "[Desktop Entry]", "Type=Application", "Name=HAIDES", COMMENT,
        f'Exec=env "CLAUDE_CONFIG_DIR=/made-up/claude config" PATH=/made-up/bin:/usr/bin {python} -m ade --no-window',
        f"TryExec={python}", f"Path={FOLDER}", "Terminal=false", "X-GNOME-Autostart-enabled=true",
        "X-Ade-Managed=true"]) + "\n"
    assert stat.S_IMODE(written(own).stat().st_mode) == 0o644                 # the desktop reads it
    assert sorted(p.name for p in written(own).parent.iterdir()) == ["haides.desktop"]  # no temporary file left
    assert said == (f"haides starts with the desktop from the next login, without a window ({written(own)}); "
                    "`haides --autostart off` switches it off.")                # the folder is not under the home here


def test_the_exec_line_quotes_a_space_a_dollar_a_percent_and_a_backslash(own, tmp_path):
    # Catches: a path the desktop would split, expand or read a field code in (a `%`), or a backslash
    # lost to the string escape that comes before the quoting rule.
    python = interpreter_at(tmp_path / "my env" / "b$in" / "50%" / "back\\slash")  # every case at once
    asyncio.run(adapter(own, python).on())                                   # no config variable: not carried
    lines = written(own).read_text(encoding="utf-8").splitlines()            # as the file holds them
    tmp = str(tmp_path)                                                      # a plain prefix
    assert lines[4] == rf'Exec=env PATH=/made-up/bin:/usr/bin "{tmp}/my env/b\\$in/50%%/back\\\\slash/python" -m ade --no-window'
    assert lines[5] == rf"TryExec={tmp}/my env/b$in/50%/back\\slash/python"  # a string: the backslash doubled


@pytest.mark.parametrize("arg, held", [
    ("plain/path", "plain/path"),                                            # nothing to do
    ("a b", '"a b"'),                                                        # a space: quoted
    ("50%", "50%%"),                                                         # a percent sign: doubled, not quoted
    ('a"b', r'"a\\"b"'),                                                     # a double quote: escaped, then doubled
    ("a`b", r'"a\\`b"'),                                                     # a backtick
    ("a$b", r'"a\\$b"'),                                                     # a dollar sign
    ("a\\b", r'"a\\\\b"'),                                                   # a backslash: four in the file
    ("a'b", "\"a'b\""), ("a~b", '"a~b"'), ("a|b", '"a|b"'), ("a&b", '"a&b"'), ("a;b", '"a;b"'),
    ("a*b", '"a*b"'), ("a?b", '"a?b"'), ("a#b", '"a#b"'), ("a(b", '"a(b"'), ("a)b", '"a)b"'),
    ("a>b", '"a>b"'), ("a<b", '"a<b"'),                                      # the other reserved ones: quoted only
    ("", '""'),                                                              # an empty argument
])
def test_each_reserved_character_of_an_exec_argument(arg, held):
    # Catches: a reserved character of the specification's list left bare.
    assert module.exec_argument(arg) == held


def test_on_twice_leaves_one_entry_unchanged(own, tmp_path):
    # Catches: a second `on` that rewrites the entry (or writes a second one) for nothing.
    python = interpreter_at(tmp_path / "venv" / "bin")                       # a plain path
    asyncio.run(adapter(own, python).on())                                   # written
    before = written(own).stat()                                             # its inode and time
    said = asyncio.run(adapter(own, python).on())                            # again
    after = written(own).stat()                                              # the same file?
    assert (after.st_ino, after.st_mtime_ns) == (before.st_ino, before.st_mtime_ns)  # untouched
    assert sorted(p.name for p in written(own).parent.iterdir()) == ["haides.desktop"]  # one entry
    assert said.startswith("haides already starts with the desktop (") and said.endswith("the entry is unchanged.")


def test_on_is_refused_when_ade_does_not_import_with_that_interpreter_from_that_folder(own, tmp_path):
    # Catches: an entry that fails at login with «No module named ade», with no terminal to say so.
    python, elsewhere = interpreter_at(tmp_path / "venv" / "bin"), tmp_path / "elsewhere"  # runs, but …
    elsewhere.mkdir()                                                        # … a folder with no `ade` in it
    with pytest.raises(module.AutostartRefused, match=r"ade imports from .*, not from .*: nothing was written"):
        asyncio.run(adapter(own, python, folder=elsewhere).on())             # `ade` found elsewhere, or not at all
    with pytest.raises(module.AutostartRefused, match=r"the folder .*made-up.* is not there: nothing was written"):
        asyncio.run(adapter(own, python, folder=tmp_path / "made-up").on())  # a checkout that moved
    with pytest.raises(module.AutostartRefused, match=r"could not be run .*: nothing was written"):
        asyncio.run(adapter(own, str(tmp_path / "made-up" / "python")).on())  # no such interpreter
    assert not written(own).parent.exists()                                  # nothing written, no folder made


@pytest.mark.parametrize("python, values, words", [
    ("relative/python", {}, "must be absolute"),                             # not a path the desktop can run
    ("/made-up/a=b/python", {}, "holds `=`"),                                # `env` would read a variable
    ("/made-up/python", {"PATH": "/a\n/b"}, "newline or another control character"),  # one line per key
    ("/made-up/py\tthon", {}, "newline or another control character"),      # a tab
])
def test_a_value_that_cannot_be_written_is_refused_in_words(own, python, values, words):
    # Catches: a path with `=` or a newline written anyway (a broken entry, or another command).
    with pytest.raises(module.AutostartRefused, match=words):                # before the check
        asyncio.run(adapter(own, python, **values).on())
    assert not written(own).exists()                                         # nothing written


def test_off_removes_its_own_entry_and_leaves_another(own, tmp_path):
    # Catches: an `off` that removes an entry another program wrote under the same name, or that leaves its own.
    python = interpreter_at(tmp_path / "venv" / "bin")                       # a plain path
    asyncio.run(adapter(own, python).on())                                   # written
    assert adapter(own, python).off().startswith("haides no longer starts with the desktop")  # removed
    assert not written(own).exists()                                         # gone
    assert adapter(own, python).off() == "haides does not start with the desktop: there was no entry."
    foreign = "[Desktop Entry]\nType=Application\nName=ade\nExec=made-up\n"  # not this app's
    written(own).write_text(foreign, encoding="utf-8")                       # by another program
    with pytest.raises(module.AutostartRefused, match="was not written by haides: it is left as it is"):
        adapter(own, python).off()                                           # refused
    with pytest.raises(module.AutostartRefused, match="not written by haides is there"):
        asyncio.run(adapter(own, python).on())                               # nor written over
    assert written(own).read_text(encoding="utf-8") == foreign               # left as it is


def test_status_in_each_of_its_five_cases(own, tmp_path):
    # Catches: an entry switched off in the desktop's settings, or one whose interpreter is gone,
    # reported «on»; or another program's entry taken for this app's.
    python = interpreter_at(tmp_path / "venv" / "bin")                       # a plain path
    entry_ = adapter(own, python)                                            # the adapter
    assert entry_.status() == module.OFF                                     # no entry
    asyncio.run(entry_.on())                                                 # written
    assert entry_.status() == module.ON                                      # on
    text = written(own).read_text(encoding="utf-8")                          # as written
    for switched in ("Hidden=true", "X-GNOME-Autostart-enabled=false"):      # the specification's §2.2.1; GNOME's key
        body = text.replace("X-GNOME-Autostart-enabled=true\n", "") + switched + "\n"  # as a settings tool leaves it
        written(own).write_text(body, encoding="utf-8")                      # switched off
        assert entry_.status() == module.SWITCHED_OFF, switched              # said so
    asyncio.run(entry_.on())                                                 # `on` over it
    assert entry_.status() == module.ON and "X-GNOME-Autostart-enabled=true" in written(own).read_text()  # enabled
    os.unlink(python)                                                        # the checkout moved
    assert entry_.status() == module.GONE                                    # its interpreter is gone
    written(own).write_text("[Desktop Entry]\nType=Application\nExec=made-up\n", encoding="utf-8")
    assert entry_.status() == module.FOREIGN                                 # not this app's


def test_ade_autostart_on_status_off_as_typed(own, capsys, monkeypatch):
    # Catches: the flag not reaching the adapter, a refusal that exits 0, or words that name no entry. The first
    # host's entry: the second host's agent is `tests/contract/test_mac_autostart.py`'s.
    monkeypatch.setattr(host, "host", lambda: host.LINUX)                    # this process on the first host
    assert entry.main(["--autostart", "status"]) == 0                        # nothing yet
    assert capsys.readouterr().out == "off: haides does not start with the desktop.\n"
    assert entry.main(["--autostart", "on"]) == 0                            # this interpreter, this folder
    assert "haides starts with the desktop from the next login" in capsys.readouterr().out
    assert entry.main(["--autostart", "status"]) == 0                        # on
    assert capsys.readouterr().out == f"on: haides starts with the desktop, without a window ({written(own)}).\n"
    assert entry.main(["--autostart", "off"]) == 0 and not written(own).exists()  # removed
    written(own).write_text("[Desktop Entry]\nExec=made-up\n", encoding="utf-8")  # another program's
    assert entry.main(["--autostart", "off"]) == 1                           # refused
    assert "was not written by haides: it is left as it is" in capsys.readouterr().err
