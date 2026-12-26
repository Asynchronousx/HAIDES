"""`adapters/descriptions`: the files that describe the CLIs, from the app's folder and the person's. The folders are
made up, under `tmp_path`.
"""
import asyncio                                                               # the read is a coroutine
import os                                                                    # a pipe, a link, rights
from pathlib import Path                                                     # files

import pytest                                                                # one temporary folder

from ade.adapters.descriptions import FILES_MAX, LONGEST, SHIPPED, Descriptions  # under test
from ade.model.cli_description import DescriptionError                       # how one is refused
from tests.fakes.env import FakeEnv                                          # a made-up config folder

TEXT = 'name = "{name}"\nlabel = "{label}"\nprogram = "{name}"\nversions = []\n[lines]\nstart = []\n'  # the least


@pytest.fixture
def folders(tmp_path):
    """The app's folder and the person's `clis/`, both there and empty, and what reads them."""
    shipped, env = tmp_path / "shipped", FakeEnv(tmp_path)                   # the two places
    own = env.app_dirs().config / "clis"                                     # the person's
    shipped.mkdir()
    own.mkdir(parents=True)
    return shipped, own, Descriptions(env, shipped)


def put(folder: Path, name: str, label: str = "Label", text: "str | None" = None) -> Path:
    """A description in `folder`; `text`: another content for the file."""
    path = folder / f"{name}.toml"                                           # its name
    path.write_text(TEXT.format(name=name, label=label) if text is None else text, encoding="utf-8")
    return path


def test_both_folders_are_read(folders):
    """The app's and the person's, one list in the order of the names."""
    # Catches: a person's own file that is never read.
    shipped, own, read = folders
    put(shipped, "zed"), put(shipped, "abc"), put(own, "mine")               # two and one
    found = asyncio.run(read.read())
    assert [one.name for one in found.good] == ["abc", "mine", "zed"] and found.bad == ()


def test_a_place_comes_before_a_name(folders):
    """Two files say where they stand, two do not; the person's own is one of those."""
    shipped, own, read = folders
    for name, place in (("abc", ""), ("late", "place = 2\n"), ("soon", "place = 1\n")):
        file = put(shipped, name)                                            # as the others here
        file.write_text(place + file.read_text(encoding="utf-8"), encoding="utf-8")  # a top key, before any table
    put(own, "aaa")
    # Catches: the names' order whatever a file says, or one without a place before those that have one.
    assert [one.name for one in asyncio.run(read.read()).good] == ["soon", "late", "aaa", "abc"]


def test_a_persons_own_file_wins(folders):
    """One name in both folders: the person's is used; while that one is broken, the app's is, and it is named."""
    # Catches: a change of the person's that has no effect, or a slip in it that takes the CLI away.
    shipped, own, read = folders
    put(shipped, "abc", "The app's"), put(own, "abc", "Mine")                # the same name twice
    assert [one.label for one in (asyncio.run(read.read())).good] == ["Mine"]
    broken = put(own, "abc", text='name = "abc"\nlabel = 3\n')               # a slip in it
    found = asyncio.run(read.read())                                         # read again at each call
    assert [one.label for one in found.good] == ["The app's"]
    assert [(bad.path, bad.message) for bad in found.bad] == [
        (str(broken), "label: is not a name of 1 to 40 characters")]


def test_one_broken_file_hides_no_other(folders, tmp_path):
    """No TOML, no text, too long, a pipe, a folder, a link to nothing, no rights: each named, the good one read."""
    # Catches: a list left empty by one bad file; a pipe in the folder that holds the start of the app for ever.
    shipped, own, read = folders
    put(shipped, "good")
    put(own, "a-toml", text="name = ")                                       # not TOML
    (own / "b-text.toml").write_bytes(b"\xff\xfe\x00")                       # not UTF-8
    put(own, "c-long", text="# " + "x" * LONGEST)                            # past the bound
    os.mkfifo(own / "d-pipe.toml")                                           # a read of it would wait
    (own / "e-folder.toml").mkdir()                                          # no file
    (own / "f-link.toml").symlink_to(tmp_path / "nothing")                   # leads nowhere
    put(own, "g-rights").chmod(0)                                            # may not be read
    found = asyncio.run(read.read())
    assert [one.name for one in found.good] == ["good"]
    said = {Path(bad.path).name: bad.message for bad in found.bad}           # each by its file
    assert list(said) == ["a-toml.toml", "b-text.toml", "c-long.toml", "d-pipe.toml", "e-folder.toml", "f-link.toml",
                          "g-rights.toml"]
    assert said["a-toml.toml"].startswith("not TOML: ") and said["b-text.toml"] == "not UTF-8 text"
    assert said["c-long.toml"] == f"longer than {LONGEST} bytes"
    assert said["d-pipe.toml"] == said["e-folder.toml"] == "not a regular file"
    assert said["f-link.toml"].startswith("cannot be read: ") and said["g-rights.toml"].startswith("cannot be read: ")


def test_other_files_are_passed_over(folders):
    """A hidden file, a copy an editor keeps, another suffix: not descriptions."""
    # Catches: `abc.toml~` or `.abc.toml.swp` reported as a broken file while the person edits.
    shipped, own, read = folders
    for name in (".hidden.toml", "abc.toml~", ".abc.toml.swp", "notes.txt"):  # what lies beside one
        (own / name).write_text("x", encoding="utf-8")
    found = asyncio.run(read.read())
    assert (found.good, found.bad) == ((), ())


def test_no_folder_of_the_persons(tmp_path):
    """Nobody has made `clis/`: the app's alone, nothing to say. A file in its place is said once."""
    # Catches: an error at the start of every app whose person has no file of their own.
    shipped, env = tmp_path / "shipped", FakeEnv(tmp_path)
    shipped.mkdir(), put(shipped, "abc")
    read = Descriptions(env, shipped)
    found = asyncio.run(read.read())
    assert [one.name for one in found.good] == ["abc"] and found.bad == ()
    own = env.app_dirs().config / "clis"                                     # now a file
    own.parent.mkdir(parents=True), own.write_text("x", encoding="utf-8")
    found = asyncio.run(read.read())
    assert [one.name for one in found.good] == ["abc"]                       # the app's are still there
    assert [(bad.path, bad.message) for bad in found.bad] == [(str(own), "cannot be read: Not a directory")]


def test_too_many_files_are_bounded(folders):
    """Past the bound a file is named and not read."""
    # Catches: a config folder that is a link to something large, read whole at every start.
    shipped, own, read = folders
    for number in range(FILES_MAX + 2):                                      # two more than are read
        put(own, f"m{number:03}")
    found = asyncio.run(read.read())
    assert len(found.good) == FILES_MAX and [Path(bad.path).stem for bad in found.bad] == ["m100", "m101"]


def test_the_apps_own_folder_is_beside_the_code(tmp_path):
    """With no folder given, `ade/clis`: every file in it can be used, in the order a person sees them."""
    # Catches: a description of the app's own that the app refuses, or one that lost its place.
    found = asyncio.run(Descriptions(FakeEnv(tmp_path)).read())
    assert [one.label for one in found.good] == ["Codex", "OpenCode", "Antigravity", "Pi", "Deep Agents Code"] and found.bad == ()
    assert SHIPPED == Path(__file__).resolve().parents[2] / "ade" / "clis"   # where the frozen backend has it too


def test_one_is_found_by_its_name_the_persons_own_first(folders):
    """The file a CLI's name leads to, also while it cannot be used; what no folder has leads nowhere."""
    # Catches: a person who mends their own file and is told of the app's; a name that leads out of the two folders.
    shipped, own, read = folders
    here, mine = put(shipped, "abc"), put(own, "abc", text="name = ")        # the same name twice, one of them broken
    assert read.file_of("abc") == mine and read.file_of("none") is None
    mine.unlink()
    assert read.file_of("abc") == here
    put(own.parent, "out")                                                   # beside the folder, not in it
    assert read.file_of("../out") is None and read.file_of("") is None


def test_one_is_found_by_its_program_too(folders):
    """The file whose `program` it is, whatever the CLI is called there; the person's own first, as for its name."""
    # Catches: a CLI that a file describes taken for one that has none, because its program goes by another name.
    shipped, own, read = folders
    here = put(shipped, "abc", text=TEXT.format(name="abc", label="Abc").replace('program = "abc"', 'program = "abc-cli"'))
    assert read.file_for("abc-cli") == here and read.file_for("abc") is None and read.file_for("") is None
    mine = put(own, "abc", text=here.read_text(encoding="utf-8"))
    assert read.file_for("abc-cli") == mine


def test_one_file_is_read_wherever_it_lies(tmp_path):
    """Whole, or refused with its key and why; a file that cannot be read at all is refused with that."""
    # Catches: a description under work that is taken for the installed one of its name, or a traceback for a typo.
    assert Descriptions.at(put(tmp_path, "abc", "Mine")).label == "Mine"
    for text, key, why in (('name = "abc"\nlabel = 3\n', "label", "is not a name"), ("name = ", "", "not TOML")):
        with pytest.raises(DescriptionError) as refused:
            Descriptions.at(put(tmp_path, "abc", text=text))
        assert refused.value.key == key and refused.value.why.startswith(why)
    (tmp_path / "folder.toml").mkdir()
    (tmp_path / "bytes.toml").write_bytes(b"\xff\xfe\x00")
    for name, why in (("none", "cannot be read: "), ("folder", "not a regular file"), ("bytes", "not UTF-8 text")):
        with pytest.raises(DescriptionError) as refused:
            Descriptions.at(tmp_path / f"{name}.toml")
        assert refused.value.key == "" and refused.value.why.startswith(why)
