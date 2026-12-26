"""`ade.model.unstarted`: why a program did not start, in words that say what to do, never the system's number."""
import errno                                                                 # what the system answers

import pytest                                                                # a table of cases

from ade.model.unstarted import unstarted

FOLDER = "/home/user/gone"


@pytest.mark.parametrize("error, words", [
    (FileNotFoundError(errno.ENOENT, "No such file or directory", FOLDER), "that folder is gone. Put it back"),
    (NotADirectoryError(errno.ENOTDIR, "Not a directory", FOLDER), "that folder is gone. Put it back"),
    (FileNotFoundError(errno.ENOENT, "No such file or directory", "claude"), "it was not found. Install it"),
    (PermissionError(errno.EACCES, "Permission denied", FOLDER), "that folder is closed to you. "),
    (PermissionError(errno.EACCES, "Permission denied", "claude"), "the system does not let you run it. "),
    (OSError(errno.EMFILE, "Too many open files"), "Too many open files"),
    (ValueError("embedded null byte"), "embedded null byte")])
def test_it_says_which_of_the_two_is_missing_and_what_to_do(error, words):
    # Catches: `[Errno 2] …` on the pane's card; «install it» for a folder that was deleted; the folder named twice.
    said = unstarted("claude", FOLDER, error)
    assert said.startswith(f"claude could not start in {FOLDER}: {words}"), said
    assert "Errno" not in said and said.count(FOLDER) == 1, said
