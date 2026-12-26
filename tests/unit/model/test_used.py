"""`model/used`: the folders sessions run in, as the «another folder» field offers them,
with their one order (the most sessions, then the latest start, then the path). Pure. Expected values are written out
here, never produced by the code under test.
"""
from ade.model.claude.entry import row_from_entry                            # a row, as the list is read
from ade.model.used import UsedFolder, used_folders                          # under test


def row(n: int, cwd: str, started: int):
    """A background row in the recorded shape, in `cwd`, started at `started` (ms); not running."""
    return row_from_entry({"id": f"{n:08x}", "cwd": cwd, "kind": "background", "startedAt": started,
                           "sessionId": f"00000000-0000-4000-8000-{n:012x}", "name": f"made-up {n}", "state": "done"})


SHOWN = {"/home/user/a": "~/a", "/home/user/b": "~/b", "/home/user/c": "~/c"}  # as the list writes them


def test_more_sessions_first():
    # Catches: an order by start or by path before the count (a folder with one session above one with two).
    rows = [row(1, "/home/user/b", 900), row(2, "/home/user/a", 100), row(3, "/home/user/a", 200)]
    assert [f.path for f in used_folders(rows, SHOWN)] == ["/home/user/a", "/home/user/b"]


def test_then_the_latest_start():
    # Catches: equal counts ordered by path (`a` before `b`) where `b`'s latest start is later.
    rows = [row(1, "/home/user/a", 100), row(2, "/home/user/b", 300), row(3, "/home/user/a", 200),
            row(4, "/home/user/b", 50)]                                      # two each; `b` started last (300)
    assert [f.path for f in used_folders(rows, SHOWN)] == ["/home/user/b", "/home/user/a"]


def test_then_the_path():
    # Catches: an order that depends on the rows' order when the count and the latest start are the same.
    rows = [row(1, "/home/user/c", 500), row(2, "/home/user/a", 500), row(3, "/home/user/b", 500)]
    assert [f.path for f in used_folders(rows, SHOWN)] == ["/home/user/a", "/home/user/b", "/home/user/c"]


def test_each_folder_once_with_its_count_latest_start_and_shown_form():
    # Catches: a folder listed once per session, the first start kept instead of the latest, or the form the list
    # writes lost (a folder outside every home is written as it is).
    rows = [row(1, "/home/user/a", 100), row(2, "/srv/made-up", 400), row(3, "/home/user/a", 300)]
    assert used_folders(rows, SHOWN) == (UsedFolder("/home/user/a", "~/a", 2, 300),
                                         UsedFolder("/srv/made-up", "/srv/made-up", 1, 400))


def test_no_rows_no_folder():
    # Catches: a used folder made up from nothing (an empty list offers nothing).
    assert used_folders([], SHOWN) == ()
