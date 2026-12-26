"""The native build's tools (`packaging/native_tools.py`, `native.claimed`): a file is kept only with its pinned hash, a
folder is made again when what it is made from changed, and no folder of the person's is taken for the build's. Nothing
is fetched: the publisher is a made-up answer.
"""
import hashlib                                                               # a made-up pin
import io                                                                    # an answer's bytes
import tarfile                                                               # an archive with a way out
import zipfile                                                               # Electron's

import pytest                                                                # refusals

from tests.unit.native_scripts import VALUES, native, native_config, native_tools, systems  # the tools, the entry

BODY = b"an archive"                                                         # what the publisher sends
PIN = hashlib.sha256(BODY).hexdigest()                                       # as the row pins it


def answering(monkeypatch, body: bytes) -> list:
    """The publisher answers `body` to every address; the addresses asked, as they come."""
    asked = []                                                               # recorded
    monkeypatch.setattr(native_tools.urllib.request, "urlopen", lambda url, timeout: asked.append(url) or io.BytesIO(body))
    return asked                                                             # read by the check


def test_a_file_is_fetched_once_and_kept_under_its_publishers_name(monkeypatch, tmp_path):
    # Catches: a fetch at every build, a name that differs from the one the builder looks for.
    asked = answering(monkeypatch, BODY)                                     # the right file
    first = native_tools.fetched("https://example.org/a%2Bb.zip", PIN, tmp_path / "kept")  # not there yet
    assert (first.name, first.read_bytes()) == ("a+b.zip", BODY)             # as it is called
    assert native_tools.fetched("https://example.org/a%2Bb.zip", PIN, tmp_path / "kept") == first  # there now
    assert asked == ["https://example.org/a%2Bb.zip"]                        # asked once
    first.write_bytes(b"cut")                                                # damaged on the disk
    assert native_tools.fetched("https://example.org/a%2Bb.zip", PIN, tmp_path / "kept").read_bytes() == BODY  # again


def test_a_file_with_another_hash_is_refused_and_not_kept(monkeypatch, tmp_path):
    # Catches: a tool of the build that is not the one its publisher released.
    answering(monkeypatch, b"another archive")                               # not what was pinned
    with pytest.raises(native_tools.BuildError, match=PIN):                  # both hashes said
        native_tools.fetched("https://example.org/a.zip", PIN, tmp_path)     # refused
    assert list(tmp_path.iterdir()) == []                                    # nothing left behind


def test_a_folder_is_made_again_when_what_it_is_made_from_changed(tmp_path):
    # Catches: yesterday's libraries frozen today, or half of a folder used as if it were whole.
    made = []                                                                # each filling
    fill = lambda to: (made.append(to.name), (to / "a").write_text("a"))     # noqa: E731  one file
    folder = native_tools.fresh(tmp_path / "tools", "one", fill)             # not there yet
    (folder / "old").write_text("of the first")                              # something of that version
    assert native_tools.fresh(folder, "one", fill) == folder and made == ["tools"]  # used again
    native_tools.fresh(folder, "two", fill)                                  # another list
    assert made == ["tools", "tools"] and not (folder / "old").exists()      # from nothing
    with pytest.raises(OSError):                                             # a filling that fails half way
        native_tools.fresh(folder, "three", lambda to: (to / "b" / "c").write_text("c"))  # no such folder
    native_tools.fresh(folder, "three", fill)                                # asked again
    assert len(made) == 3                                                    # not taken for whole


def test_an_archive_writes_nothing_outside_its_folder(tmp_path):
    # Catches: an archive whose entry climbs out of the build's folder.
    bad, info = tmp_path / "bad.tar.gz", tarfile.TarInfo("../outside")       # one entry, one step up
    with tarfile.open(bad, "w:gz") as archive:                               # written here
        archive.addfile(info, io.BytesIO(b""))                               # empty
    (tmp_path / "in").mkdir()                                                # where it is unpacked
    with pytest.raises(tarfile.FilterError):                                 # the standard library's own refusal
        native_tools.unpacked(bad, tmp_path / "in")                          # asked
    assert not (tmp_path / "outside").exists()                               # nothing written


def test_electrons_own_app_is_left_out_and_every_other_entry_kept(tmp_path):
    # Catches: Electron's welcome page shipped with the app; a link turned into a file, or a program that lost its mode.
    link = zipfile.ZipInfo("Electron.app/Framework")                         # a link, as this format holds one
    link.external_attr = 0o120777 << 16                                      # its mode
    program = zipfile.ZipInfo("Electron.app/electron")                       # a program
    program.external_attr = 0o100755 << 16                                   # that may be started
    with zipfile.ZipFile(tmp_path / "a.zip", "w") as archive:                # as Electron's
        archive.writestr(link, "Versions/A")                                 # where it leads
        archive.writestr(program, "run")                                     # its bytes
        archive.writestr("version", "1.2.3")                                 # a note
        archive.writestr("Electron.app/Resources/default_app.asar", "its own app")  # what is left out
    native_tools.without_its_own_app(tmp_path / "a.zip", tmp_path / "b.zip")  # asked
    with zipfile.ZipFile(tmp_path / "b.zip") as archive:                     # read back
        found = {entry.filename: (entry.external_attr >> 16, archive.read(entry)) for entry in archive.infolist()}
    assert found == {"Electron.app/Framework": (0o120777, b"Versions/A"), "Electron.app/electron": (0o100755, b"run")}


def test_a_folder_that_no_build_made_is_never_taken(tmp_path):
    # Catches: `--out` with a folder of the person's own: the build makes `python`, `tools`, `packages` in it again.
    (tmp_path / "python").mkdir()                                            # the person's
    with pytest.raises(native_tools.BuildError, match="no earlier build made"):  # said
        native.claimed(tmp_path)                                             # refused
    assert [path.name for path in tmp_path.iterdir()] == ["python"]          # untouched
    ours = native.claimed(tmp_path / "new" / "build")                        # made
    (ours / "python").mkdir()                                                # by the build
    assert native.claimed(ours) == ours                                      # its own, the next time


def test_what_the_builder_writes_for_an_update_alone_is_taken_away(monkeypatch, tmp_path):
    # Catches: a package whose folder holds a description of an update nobody can fetch (the builder writes one beside this
    # system's archive and has no word to leave it out), or a file of another name taken away with it.
    tools = native_tools.Tools("py", ("node", "npm"), ("node", "b"), "e")    # none is started
    job = native.Job(systems.MACOS, VALUES, native_config.Places(tmp_path), tools)  # a made-up product's
    monkeypatch.setattr(native, "configuration", lambda *_: {})              # not what is looked at
    left = ["Orchard-1.2.3-macos-arm64.dmg", "Orchard-1.2.3-macos-arm64.zip", "another.blockmap"]  # what the builder makes
    job.places.work.mkdir(), job.places.packages.mkdir()                     # the build's own
    made = [*left, f"{left[1]}.blockmap"]                                    # the one that nobody asked for
    monkeypatch.setattr(native, "ran", lambda *_: [(job.places.packages / name).touch() for name in made])
    native.packed(job, False)                                                # packed
    assert sorted(path.name for path in job.places.packages.iterdir()) == sorted(left)  # that one is gone, no other
    assert systems.MACOS.unwanted == (f"{systems.MACOS.packages[1]}.blockmap",)  # its archive's, in the table


IMAGE, ARCHIVE = "Orchard-1.2.3-macos-arm64.dmg", "Orchard-1.2.3-macos-arm64.zip"  # what a Mac's build gives


@pytest.fixture
def mac(monkeypatch, tmp_path):
    """A Mac's build up to its last step, with a builder that does what `told` says at each start: the files it makes,
    then whether it fails. `lines` is what it was started with."""
    told, lines = [], []                                                     # each start; what each was given
    job = native.Job(systems.MACOS, VALUES, native_config.Places(tmp_path), native_tools.Tools("py", ("npm",), ("b",), "e"))

    def ran(line, *_):
        """One start."""
        lines.append([str(word) for word in line])                           # its words
        names, fails = told.pop(0)                                           # as the test says
        for name in names:                                                   # made
            (job.places.packages / name).write_text("whole", encoding="utf-8")  # not empty
        if fails:                                                            # its exit code
            raise native.BuildError("builder ended with code 1")             # as `native_tools.ran` says it
    monkeypatch.setattr(native, "ran", ran), monkeypatch.setattr(native, "configuration", lambda *_: {})
    job.places.work.mkdir(), job.places.packages.mkdir()                     # the build's own
    return job, told, lines                                                  # for one test


def test_a_disk_image_that_the_system_holds_is_tried_once_more(mac):
    # Catches: a whole build given up, and made again from the start, because a scanner held the image's new volume.
    job, told, lines = mac                                                   # a builder that fails once
    (job.places.packages / IMAGE).write_text("an earlier build's", encoding="utf-8")  # of the same version
    told += [([ARCHIVE], True), ([ARCHIVE, IMAGE], False)]                   # held; let go
    assert native.packed(job, False) == []                                   # nothing is missing
    assert len(lines) == 2 and lines[1] == [*lines[0], "--prepackaged", str(job.app)]  # the app is not packed again


def test_without_the_image_the_rest_stays_and_is_said(mac, monkeypatch, capsys):
    # Catches: «FAILED» as the last word over an app and an archive that are whole, so that nobody starts them.
    job, told, _lines = mac                                                  # a builder that fails twice
    told += [([ARCHIVE], True), ([ARCHIVE, IMAGE], True)]                    # the second time in the middle of the image
    for step in ("freeze", "icon", "window_copy", "notices_text"):           # what was made before
        monkeypatch.setattr(native, step, lambda *_: "")                     # is not looked at here
    monkeypatch.setattr(native, "prepared", lambda *_: job)                  # nor the tools
    seen = []                                                                # what the inspection is asked for
    monkeypatch.setattr(native, "checked", lambda _job, _listing, names: seen.append(names) or [])  # whole
    job.places.work.rmdir()                                                  # the build makes it
    assert native.main(["--out", str(job.places.out)]) == 1                  # a release has its image
    said = capsys.readouterr()                                               # every word
    last = said.out.strip().splitlines()[-1]                                 # one line
    assert f"no {IMAGE}" in last and f"open '{job.app}'" in last and "--folder" in last  # what, how, how without
    assert "FAILED" not in said.out + said.err and seen == [[ARCHIVE]]       # what is there was inspected
    assert (job.places.packages / "SHA256SUMS").read_text(encoding="utf-8").split()[1:] == [ARCHIVE]  # and summed
    assert not (job.places.packages / IMAGE).exists()                        # no half of an image left


@pytest.mark.parametrize("made", [[], [IMAGE]])
def test_any_other_failure_ends_the_build_at_once(mac, made):
    # Catches: a failure of the app itself, or of the archive, taken for a held image: a second build over a broken one.
    job, told, lines = mac                                                   # a builder that fails before the archive
    told += [(made, True)]                                                   # one start only
    with pytest.raises(native.BuildError, match="code 1"):                   # its own word
        native.packed(job, False)                                            # not tried again
    assert len(lines) == 1                                                   # once
