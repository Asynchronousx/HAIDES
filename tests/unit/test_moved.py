"""`_moved`: a written file moved over the old one, and what another program holding it open for a moment costs."""
import errno                                                                 # another system's number
import os                                                                    # the move put in place

import pytest                                                                # the error raised

from ade.adapters import _moved                                              # under test


def failure(code):
    """The error of the host that has such numbers, as `os.replace` raises it there."""
    error = PermissionError(errno.EACCES, "held")                            # Python's own number for it
    error.winerror = code                                                    # the system's
    return error


def test_a_file_held_for_a_moment_is_replaced_all_the_same(monkeypatch):
    # Catches: a setting lost because a client read the file at that instant, or a wait with no end.
    tries, waits = [], []                                                    # each move; each pause
    monkeypatch.setattr(_moved.threading, "Event", lambda: type("E", (), {"wait": lambda self, s: waits.append(s)})())

    def moved(times, error):
        """`os.replace` that fails `times` times with `error`, then moves."""
        def move(source, target):
            """One try."""
            tries.append((source, target))                                   # counted
            if len(tries) <= times:                                          # still held
                raise error                                                  # as the system says it
        return move                                                          # in the place of the real one
    monkeypatch.setattr(os, "replace", moved(3, failure(5)))                 # held three times
    _moved.moved("new", "old")                                               # moved
    assert tries == [("new", "old")] * 4 and waits == list(_moved.PAUSES_S[:3])  # one more after each pause
    tries.clear(), waits.clear()                                             # again
    monkeypatch.setattr(os, "replace", moved(99, failure(5)))                # held for good
    with pytest.raises(PermissionError):                                     # the system's own error
        _moved.moved("new", "old")                                           # given up
    assert waits == list(_moved.PAUSES_S) and sum(waits) < 1                 # in less than a second
    tries.clear()                                                            # once more
    monkeypatch.setattr(os, "replace", moved(99, PermissionError(errno.EPERM, "another reason")))  # not held
    with pytest.raises(PermissionError):                                     # at once
        _moved.moved("new", "old")                                           # nothing to wait for
    assert len(tries) == 1                                                   # one try
