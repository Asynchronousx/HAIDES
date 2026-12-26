"""The second host's folder dialog, for `adapters/macos/folder_dialog`: the system's own panel, opened by a script of
`/usr/bin/osascript`. One of the app's helpers (`self_exec.HELPERS`), so it runs by the app's own interpreter, or by the
packaged app itself, with the first host's helper's protocol (`adapters/_folder_dialog_gtk`):

    <the helper's line> <folder>    the dialog, opened at <folder>: the chosen folder's absolute path on one line and
                                    exit 0; cancelled, nothing and exit 1; any failure, its words on standard error and
                                    exit 2

The script is written in the system's own JavaScript and opens the panel itself: the ready-made question for a folder is
drawn over the browser that asked for it, but the keyboard stays with that browser until a press on the dialog. A program
with no place in the Dock and no menus may take it, so the script says that it is one, first, and that it has started: from
then on the system tells the panel to a program that reads the screen aloud. The panel's own answer is a C `long`, which that
language hands over as text («Longs will be converted to strings in JavaScript», Apple's release notes for it,
https://developer.apple.com/library/archive/releasenotes/InterapplicationCommunication/RN-JavaScriptForAutomation/Articles/OSX10-10.html),
so it is made a number before it is compared.

The folder reaches the script as an argument (`run(argv)`), never inside its text, so no character of a path can
change what the script does. It imports nothing outside the standard library. It ends when its standard input closes
(the backend ended) or when it is told to (its bound was reached, the backend stops): `osascript`, whose window the
dialog is, is ended with it.
"""
from __future__ import annotations

import os                                                                    # the input's descriptor; the path's bytes
import signal                                                                # the backend's word to end
import subprocess                                                            # osascript, the one child
import sys                                                                   # the arguments, the pipes, the exit code
import threading                                                             # the watch on standard input
from typing import Sequence                                                  # the command line

CHOSEN, CANCELLED, FAILED = 0, 1, 2                                          # the exit codes the adapter reads
OSASCRIPT = "/usr/bin/osascript"                                             # the system's, never the PATH's
SCRIPT = "\n".join((                                                         # one line of it a line here
    'ObjC.import("AppKit");',                                                # the system's own library
    "function run(argv) {",                                                  # the folder is the one argument
    "  const here = $.NSApplication.sharedApplication, panel = $.NSOpenPanel.openPanel;",  # this program; its dialog
    "  here.setActivationPolicy($.NSApplicationActivationPolicyAccessory);",  # no place in the Dock: it may be in front
    "  panel.message = 'Choose a folder';",                                  # over the folders
    "  panel.prompt = 'Choose';",                                            # its button
    "  panel.canChooseFiles = false;",                                       # a folder,
    "  panel.canChooseDirectories = true;",                                  # nothing else,
    "  panel.canCreateDirectories = true;",                                  # and one may be made there
    "  panel.directoryURL = $.NSURL.fileURLWithPath(argv[0]);",              # where it opens
    "  here.finishLaunching;",                                               # started: its window is told to who reads it aloud
    "  here.activateIgnoringOtherApps(true);",                               # the keys, from the browser that asked
    "  return Number(panel.runModal) === 1 ? panel.URL.path.js : '';",       # 1: chosen; else cancelled, an empty line
    "}"))


def argv(start: str) -> list[str]:
    """`osascript`'s line: the language, the script, then `start` as its one argument."""
    return [OSASCRIPT, "-l", "JavaScript", "-e", SCRIPT, start]              # never inside the script


def answer(code: int, stdout: str, stderr: str) -> tuple[int, str]:
    """`osascript`'s end as the protocol's: (exit code, what to print). A chosen folder's trailing slash dropped; a path
    that holds a line end is refused, since only its first line would be read, which is another folder."""
    path = stdout.removesuffix("\n")                                         # its answer's own line end
    if code == 0 and not path:                                               # the person pressed Cancel, or Esc
        return CANCELLED, ""                                                 # nothing chosen
    if code == 0 and path.startswith("/"):                                   # chosen
        if "\n" in path:                                                     # not one line
            return FAILED, "the chosen folder's path cannot be given on one line"  # as the first host's says it
        return CHOSEN, path.rstrip("/") or "/"                               # the folder, as the disk spells it
    return FAILED, stderr.strip() or f"osascript answered {code}"            # its words


class Ending:
    """The one child, and that the backend wants it ended: its input closed, or it sent the signal."""

    def __init__(self) -> None:
        """No child yet, nothing asked."""
        self.asked = threading.Event()                                       # the backend's end, not a failure
        self.child: subprocess.Popen | None = None                           # osascript, once it runs

    def now(self, *_signal: object) -> None:
        """End the child; one that starts at this moment is ended by `choose`, which looks again."""
        self.asked.set()                                                     # first: read after the child is held
        if self.child is not None:                                           # it runs
            self.child.terminate()                                           # the dialog goes with it

    def watch(self) -> None:
        """Wait for the end of standard input (read in a daemon thread). The descriptor is read itself, never
        `sys.stdin`'s buffer, as the first host's helper does: a thread blocked on the buffer holds its lock at the
        interpreter's shutdown."""
        try:
            while os.read(0, 4096):                                          # until the end of the input
                pass                                                         # nothing is ever sent
        except OSError:                                                      # closed under the read, or unreadable
            pass                                                             # the same end
        self.now()                                                           # nobody waits for an answer


def choose(start: str) -> int:
    """The dialog at `start`; its answer printed, its code returned."""
    ending = Ending()                                                        # the backend's way to close it
    signal.signal(signal.SIGTERM, ending.now)                                # sent the moment the input closes
    try:
        ending.child = subprocess.Popen(argv(start), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE)              # the one child
    except OSError as error:                                                 # osascript cannot run
        print(f"{OSASCRIPT}: {error.strerror or error}", file=sys.stderr)    # said
        return FAILED                                                        # failed
    if ending.asked.is_set():                                                # asked while it started
        ending.now()                                                         # ended at once
    threading.Thread(target=ending.watch, daemon=True).start()               # the input's end ends it
    out, err = ending.child.communicate()                                    # its whole answer, then its end
    code, said = answer(ending.child.returncode, os.fsdecode(out), err.decode("utf-8", "replace"))  # the protocol's
    if ending.asked.is_set() and code != CHOSEN:                             # ended by the backend
        return CANCELLED                                                     # a cancel says nothing
    if code == CHOSEN:                                                       # a folder
        sys.stdout.buffer.write(os.fsencode(said) + b"\n")                   # one line, as the disk spells it
        sys.stdout.flush()                                                   # out before the exit
    elif code == FAILED:                                                     # its words
        print(said, file=sys.stderr)                                         # on standard error
    return code                                                              # the protocol's code


def main(args: Sequence[str]) -> int:
    """One absolute folder; anything else is a failure."""
    if len(args) == 1 and args[0].startswith("/"):                           # where it opens
        return choose(args[0])                                               # the dialog
    print("usage: <absolute folder>", file=sys.stderr)                       # said
    return FAILED                                                            # failed


if __name__ == "__main__":                                                   # `python -m …`, from source
    sys.exit(main(sys.argv[1:]))                                             # its code is the answer
