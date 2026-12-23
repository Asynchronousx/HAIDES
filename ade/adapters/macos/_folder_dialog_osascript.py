"""The second host's folder dialog, for `adapters/macos/folder_dialog`: the system's own «choose folder», asked of
`/usr/bin/osascript`. Run by the Python the app's environment was made from, isolated (`-I`), by its path, as a file,
with the first host's helper's protocol (`adapters/_folder_dialog_gtk`):

    <base python> -I _folder_dialog_osascript.py --check     exit 0 when `osascript` can be run, else 1; no window
    <base python> -I _folder_dialog_osascript.py <folder>    the dialog, opened at <folder>: the chosen folder's
                                                            absolute path on one line and exit 0; cancelled, nothing
                                                            and exit 1; any failure, its words on standard error
                                                            and exit 2

The folder reaches the script as an argument (`on run argv`), never inside its text, so no character of a path can
change what the script does. It imports nothing of `ade` and nothing outside the standard library. It ends when its
standard input closes (the backend ended, or its bound was reached): `osascript` is ended with it.
"""
from __future__ import annotations

import os                                                                    # whether osascript can run
import subprocess                                                            # osascript, the one child
import sys                                                                   # the arguments, the pipes, the exit code
import threading                                                             # the watch on standard input

CHOSEN, CANCELLED, FAILED = 0, 1, 2                                          # the exit codes the adapter reads
OSASCRIPT = "/usr/bin/osascript"                                             # the system's, never the PATH's
TITLE = "Choose a folder"                                                    # the dialog's prompt
USER_CANCELED = "(-128)"                                                     # AppleScript's «User canceled.»
SCRIPT = ("on run argv",                                                     # the folder is the one argument
          f'POSIX path of (choose folder with prompt "{TITLE}" default location (POSIX file (item 1 of argv)))',
          "end run")                                                         # its answer: the chosen folder


def argv(start: str) -> list[str]:
    """`osascript`'s line: the script, one `-e` a line, then `start` as its one argument."""
    return [OSASCRIPT, *(word for line in SCRIPT for word in ("-e", line)), start]  # never inside the script


def answer(code: int, stdout: str, stderr: str) -> tuple[int, str]:
    """`osascript`'s end as the protocol's: (exit code, what to print). A chosen folder's trailing slash dropped."""
    path = stdout.strip("\n")                                                # one line
    if code == 0 and path.startswith("/"):                                   # chosen
        return CHOSEN, path.rstrip("/") or "/"                               # the folder, as the disk spells it
    if USER_CANCELED in stderr:                                              # the person pressed Cancel
        return CANCELLED, ""                                                 # nothing chosen
    return FAILED, stderr.strip() or f"osascript answered {code}"            # its words


def _watch(child: subprocess.Popen, closed: threading.Event) -> None:
    """End `child` once standard input closes (read until its end, in a daemon thread). The descriptor is read
    itself, never `sys.stdin`'s buffer, as the first host's helper does: a thread blocked on the buffer holds its lock
    at the interpreter's shutdown."""
    while os.read(0, 4096):                                                  # until the end of the input
        pass                                                                 # nothing is ever sent
    closed.set()                                                             # the backend's end, not a failure
    child.terminate()                                                        # the dialog goes with it


def choose(start: str) -> int:
    """The dialog at `start`; its answer printed, its code returned."""
    try:
        child = subprocess.Popen(argv(start), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE)                     # the one child
    except OSError as error:                                                 # osascript cannot run
        print(f"{OSASCRIPT}: {error.strerror or error}", file=sys.stderr)    # said
        return FAILED                                                        # failed
    closed = threading.Event()                                               # set when the input ended
    threading.Thread(target=_watch, args=(child, closed), daemon=True).start()  # the input's end ends it
    out, err = child.communicate()                                           # its whole answer, then its end
    code, said = answer(child.returncode, out.decode("utf-8", "surrogateescape"), err.decode("utf-8", "replace"))
    if closed.is_set() and code != CHOSEN:                                   # ended by the backend
        return CANCELLED                                                     # a cancel says nothing
    if code == CHOSEN:                                                       # a folder
        sys.stdout.buffer.write(os.fsencode(said) + b"\n")                   # one line, as the disk spells it
        sys.stdout.flush()                                                   # out before the exit
    elif code == FAILED:                                                     # its words
        print(said, file=sys.stderr)                                         # on standard error
    return code                                                              # the protocol's code


def main(args: list[str]) -> int:
    """`--check` or one folder; anything else is a failure."""
    if args == ["--check"]:                                                  # can it be used here?
        return CHOSEN if os.access(OSASCRIPT, os.X_OK) else CANCELLED        # no window opened
    if len(args) == 1 and args[0].startswith("/"):                           # one absolute folder
        return choose(args[0])                                               # the dialog
    print("usage: --check | <absolute folder>", file=sys.stderr)             # said
    return FAILED                                                            # failed


if __name__ == "__main__":                                                   # run as a file
    sys.exit(main(sys.argv[1:]))                                             # its code is the answer
