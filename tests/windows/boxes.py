"""The boxes that come up on this machine's screen while a check runs: each is a question that a person would have to
answer, and a program that waits behind one stands still. They are the windows of the system's own class for a dialog
box (https://learn.microsoft.com/en-us/windows/win32/winmsg/about-window-classes)."""
import contextlib                                                            # a stretch that is watched
import ctypes                                                                # the system's calls
import threading                                                             # the one that looks
from ctypes import wintypes                                                  # its own names for numbers

BOX = "#32770"                                                               # the name of that class


def boxes() -> "set[str]":
    """The title of each box that can be seen now."""
    user, found = ctypes.WinDLL("user32"), set()                             # the calls; the answer
    room = ctypes.create_unicode_buffer(300)                                 # where a text is put

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def told(number, _more):
        """One window of this screen."""
        window = wintypes.HWND(number)                                       # as the calls take it
        if user.IsWindowVisible(window) and user.GetClassNameW(window, room, 300) and room.value == BOX:  # a box
            user.GetWindowTextW(window, room, 300)                           # its title
            found.add(room.value)                                            # kept
        return True                                                          # the next one
    user.EnumWindows(told, 0)                                                # every one of them
    return found                                                             # none, usually


@contextlib.contextmanager
def watched():
    """The titles of the boxes that come up while the block runs: a set that fills. A box stays until it is answered,
    or its program ends: four looks a second miss none that a person would see."""
    before, seen, over = boxes(), set(), threading.Event()                   # what stood there already; new; the end

    def look() -> None:
        """What is new, again and again."""
        while not over.wait(0.25):                                           # until the block ends
            seen.update(boxes() - before)                                    # kept, also when it goes
    looks = threading.Thread(target=look, name="boxes", daemon=True)         # beside the check
    looks.start()                                                            # from now
    try:
        yield seen                                                           # to be read after it
    finally:
        over.set(), looks.join()                                             # no more
