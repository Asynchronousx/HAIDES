"""`usecases.pictures`: a picture of the checkout for the pane, told by its first bytes, confined as every file of the
pane is, and refused in words when the file or the picture is too large. Any other file has no picture and no word: what
`file` says of it stands."""
import base64                                                                # the answer's bytes
import threading                                                             # where the work runs

import pytest                                                                # the refusals

import ade.usecases.pictures as pictures                                     # its reader watched, once
from ade.model.paths import OutsideRoot                                      # a path that leaves the checkout
from ade.model.picture import HEAD_BYTES, PICTURE_MAX_BYTES                  # the two reads
from tests.unit.model import picture_rig as made                             # picture files
from tests.usecases.tree_rig import ROOT, TreeRig, make_row, run             # the rig

NONE = {"kind": None, "width": 0, "height": 0, "words": "", "data": "", "note": None}  # any other file


def test_a_picture_comes_whole_told_by_its_bytes_not_by_its_name():
    """Each kind, one of them named as a text; a text named as a picture; SVG. Would catch: a kind by the name, a page
    given a script to run as an image, bytes changed on the way."""
    rig, row = TreeRig(), make_row()                                         # an empty checkout
    files = {"a.png": made.png(20, 10), "b.jpeg": made.JPEG, "notes.txt": made.GIF, "c": made.WEBP}  # four pictures
    kinds = {"a.png": "image/png", "b.jpeg": "image/jpeg", "notes.txt": "image/gif", "c": "image/webp"}  # as they are
    for path, data in files.items():                                         # each on disk
        rig.fs.add_file(path, data)                                          # as made
        answer = run(rig.tree.pictures.read(row, path))                      # as the page asks
        sides = (20, 10) if path == "a.png" else made.SIDES                  # as made
        assert (answer["kind"], answer["width"], answer["height"], answer["note"]) == (kinds[path], *sides, None)
        assert base64.b64decode(answer["data"], validate=True) == data and answer["path"] == path  # every byte
        assert answer["words"] == f"{sides[0]} × {sides[1]}, {len(data)} bytes"  # what stands under it
    rig.fs.add_file("words.png", "not a picture\n")                          # a text named as one
    rig.fs.add_file("logo.svg", "<svg onload='window.x = 1'/>")              # a picture that can hold a script
    rig.fs.add_file("empty.png", b"")                                        # nothing in it
    for path in ("words.png", "logo.svg", "empty.png"):                      # none is one of the four
        assert run(rig.tree.pictures.read(row, path)) == {"path": path, **NONE}  # `file` says what they are


def test_a_picture_outside_the_checkout_is_refused_and_nothing_is_read():
    """A climb, an absolute path elsewhere, a link that leads out; a link that stays inside is followed. Would catch:
    pictures as a way round the confinement of `file`."""
    rig, row = TreeRig(), make_row()                                         # an empty checkout
    rig.fs.add_file("/home/user/secret.png", made.png(9, 9))                 # outside it
    rig.fs.add_link("leak.png", "/home/user/secret.png")                     # a link inside, leading out
    rig.fs.add_link("pictures", "/home/user")                                # a folder's
    for path in ("../secret.png", "/home/user/secret.png", "leak.png", "pictures/secret.png"):  # four ways out
        with pytest.raises(OutsideRoot):                                     # refused
            run(rig.tree.pictures.read(row, path))                           # before any read
    assert rig.fs.read == []                                                 # nothing was read
    rig.fs.add_file("art/a.png", made.png(9, 9))                             # inside
    rig.fs.add_link("a.png", f"{ROOT}/art/a.png")                            # and a link to it
    assert run(rig.tree.pictures.read(row, "a.png"))["kind"] == "image/png"  # the same picture


def test_what_is_too_large_or_broken_is_said_and_never_sent():
    """A file over 10 MB, a small one of 2.5 thousand million pixels, a header with no size; the reads bounded. Would
    catch: a page that must hold what no memory has, a picture with no word for why it is not there."""
    rig, row = TreeRig(), make_row()                                         # an empty checkout
    rig.fs.add_file("long.png", made.png(9, 9) + bytes(PICTURE_MAX_BYTES))   # over the bound
    rig.fs.add_file("bomb.png", made.png(50_000, 50_000))                    # a hundred bytes on disk
    rig.fs.add_file("odd\nname\u202e.gif", made.gif((0, 9)))                 # no width, and a name with hidden characters
    said = {path: run(rig.tree.pictures.read(row, path)) for path in ("long.png", "bomb.png", "odd\nname\u202e.gif")}
    notes = {"long.png": "a picture over 10 MB, not shown", "bomb.png": "a picture over 50 million pixels, not shown",
             "odd\nname\u202e.gif": "a picture whose size cannot be read, not shown"}  # why, for each
    assert said == {path: {"path": path, **NONE, "note": f"{path}: {why}"} for path, why in notes.items()}  # no bytes
    assert {most for _path, most in rig.fs.read} == {HEAD_BYTES, PICTURE_MAX_BYTES}  # never without a bound
    rig.fs.add_file("exact.png", made.png(9, 9).ljust(PICTURE_MAX_BYTES, b"\0"))  # as long as the bound
    assert run(rig.tree.pictures.read(row, "exact.png"))["words"] == "9 × 9, 10.0 MB"  # shown


def test_a_folder_a_file_that_is_gone_and_one_that_changes_under_the_read():
    """Would catch: the system's raw words, a folder that fails the pane, a file swapped after its first bytes sent as
    the picture it was."""
    rig, row = TreeRig(), make_row()                                         # an empty checkout
    rig.fs.add_file("folder.png/a.txt", "a\n")                               # a folder named as a picture
    assert run(rig.tree.pictures.read(row, "folder.png")) == {"path": "folder.png", **NONE}  # `file` says it
    with pytest.raises(OSError, match="^gone.png: no such file or folder in the checkout$"):  # the app's words
        run(rig.tree.pictures.read(row, "gone.png"))
    rig.fs.refused.add(rig.fs.add_file("closed.png", made.png(9, 9)))        # not permitted
    with pytest.raises(PermissionError, match="^closed.png: not readable here"):  # the app's words
        run(rig.tree.pictures.read(row, "closed.png"))
    swapped, read = rig.fs.add_file("swapped.png", made.png(9, 9)), rig.fs.read_bytes  # a picture at its first look

    async def then_text(path, most):
        """The real read; the file is another one after it."""
        answer = await read(path, most)                                      # as it was
        rig.fs.files[swapped] = b"a text\n"                                  # written over
        return answer                                                        # for this read
    rig.fs.read_bytes = then_text                                            # from here on
    assert run(rig.tree.pictures.read(row, "swapped.png")) == {"path": "swapped.png", **NONE}  # no picture any more


def test_it_is_read_and_encoded_off_the_loop(monkeypatch):
    """Would catch: ten megabytes looked through on the loop, over a second with nothing served."""
    rig, row, seen, reader = TreeRig(), make_row(), [], pictures.picture_of  # the threads that read a header
    monkeypatch.setattr(pictures, "picture_of", lambda data: seen.append(threading.get_ident()) or reader(data))
    rig.fs.add_file("a.png", made.png(9, 9))                                 # one picture
    run(rig.tree.pictures.read(row, "a.png"))                                # this thread runs the loop
    assert seen and threading.get_ident() not in seen                        # a worker's
