"""What this system says when a name changes on its disk, level by level: the event as the library gets it and what it
makes of it (`watchfiles`, its own words), what our helper and our filter let through, and when the tree is right.

    .venv/bin/python -m tests.macos.lab_rename

For a machine that is thrown away afterwards; it judges nothing: the checks are `tests/contract/test_tree_follows.py`.
It writes in a folder of its own among the temporary ones, and leaves it there."""
from __future__ import annotations

import asyncio                                                               # the tree follows on a loop
import contextlib                                                            # a call this system does not have
import ctypes                                                                # the system's own `realpath`
import os                                                                    # the raw text; a link; the disk's case
import platform                                                              # which system answers
import re                                                                    # the library's words, cut down
import statistics                                                            # how long the tree took
import subprocess                                                            # the raw watcher; the Finder's script
import sys                                                                   # this interpreter
import tempfile                                                              # a folder of its own
import time                                                                  # a pause for the last event
import unicodedata                                                           # an accent written the other way
from pathlib import Path                                                     # the folders

from tests.contract.followed import MOVES, Followed, checkout                # the rig; the ways

HERE = "import os, sys; print(os.getcwd())"                                  # where a process says it stands
WORDS = """import fcntl, os, sys
fd = os.open(sys.argv[1], os.O_RDONLY)
print(fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024)).rstrip(bytes(1)).decode())
"""                                                                          # the path the system has for what is open
RAW = """import sys, threading
from watchfiles._rust_notify import RustNotify
notify, stop = RustNotify([sys.argv[1]], True, False, 300, True, False), threading.Event()
print("raw: watching", file=sys.stderr, flush=True)
while True:
    said = notify.watch(1600, 300, 1000, stop)
    if said != "timeout": print("raw: batch", sorted(said), file=sys.stderr, flush=True)
"""                                                                          # the library with its own notes on
EVENT = re.compile(r'raw-event=Event \{ kind: (.*?), paths: \["(.*?)"[^\]]*\].*\} change=(\d)')  # a change, as the library notes it


class Raw:
    """The library alone on `folder`, in a process of its own, its notes in a file."""

    def __init__(self, folder: str, notes: Path):
        """Watching, once it says so."""
        self.notes = notes                                                   # where they are
        self.child = subprocess.Popen([sys.executable, "-c", RAW, folder], stderr=notes.open("wb"))  # its own process
        end = time.monotonic() + 20                                          # bounded
        while b"raw: watching" not in notes.read_bytes() and time.monotonic() < end:  # not yet
            time.sleep(0.05)                                                 # its start

    def said(self, folder: str) -> "list[str]":
        """Its notes since the start, each cut down to the event, the path and the change it became (1 added, 2 modified,
        3 deleted); it is ended. A file that was only read is left out."""
        self.child.kill(), self.child.wait()                                 # nothing more is needed
        lines = self.notes.read_text(encoding="utf-8", errors="replace").replace(folder, "<top>").splitlines()  # each a note
        news = lines[next((at for at, line in enumerate(lines) if "raw: watching" in line), 0) + 1:]  # from there on
        return [EVENT.sub(r"\1 \2 -> \3", line)[:200] for line in news if "Access(" not in line]  # short


def finder(folder: Path) -> None:
    """The Finder's own rename, as a person does it in a window."""
    line = f'tell application "Finder" to set name of (POSIX file "{folder}/a.txt" as alias) to "by the Finder.txt"'
    said = subprocess.run(["osascript", "-e", line], capture_output=True, text=True, timeout=45)  # its answer
    print("   the Finder:", (said.stdout + said.stderr).strip()[:200])       # what it said


def spelled(cwd: str) -> None:
    """How each of them writes the folder told as `cwd`: this interpreter, the system's own two ways, a program that
    stands in it, git, and a shell that went there by that name."""
    own = ctypes.CDLL(None).realpath                                         # the system's, not this interpreter's
    own.restype, own.argtypes = ctypes.c_char_p, (ctypes.c_char_p, ctypes.c_char_p)  # a text of its own, never given back
    print("   told as:     ", repr(cwd), "\n   this python: ", repr(os.path.realpath(cwd)))  # links followed
    print("   realpath(3): ", repr((own(os.fsencode(cwd), None) or b"").decode()))  # the system's
    shell = f'cd "{cwd}" && echo "$PWD" && /bin/pwd && {sys.executable} -c "{HERE}" && node -p "process.cwd()"'  # by its name
    for name, line in (("F_GETPATH:   ", [sys.executable, "-c", WORDS, cwd]), ("a program:   ", [sys.executable, "-c", HERE]),
                       ("git:         ", ["git", "rev-parse", "--show-toplevel", "--show-prefix"]),
                       ("a shell:     ", ["sh", "-c", shell])):              # each asked in that folder
        ran = subprocess.run(line, cwd=cwd, capture_output=True, text=True)  # its answer
        print(f"   {name}", (ran.stdout.split("\n") if ran.stdout else ran.stderr.strip()[-160:]))  # each line of it


async def tried(name: str, *rest) -> "float | None":
    """One move told; an error of the app's is an answer as well."""
    try:
        return await told(name, *rest)                                       # the seconds, or None
    except Exception as error:                                               # noqa: BLE001 - whatever the app says
        print(f"\n== {name}: {type(error).__name__}: {error}")              # said, and the next one goes on
        return None                                                          # not right


async def told(name: str, folder: Path, cwd: str, move, watched: "str | None" = None) -> "float | None":
    """One move under every level at once; the seconds until the tree was right."""
    raw = Raw(watched or str(folder), folder.parent / "raw.txt")             # the system's own words
    async with Followed(cwd, "src", "src/deep", "docs") as session:          # the app's
        await asyncio.sleep(0.6)                                             # what came before is over
        session.batches.clear()                                              # from here
        await asyncio.to_thread(move, folder)                                # done
        took = await session.settled()                                       # the tree
        await asyncio.sleep(0.6)                                             # a last event
        print(f"\n== {name}: " + ("NOT WITHIN 10 s" if took is None else f"right after {took:.2f} s"))  # the answer
        for line in raw.said(str(folder))[:12]:                              # the first ones say it
            print("  ", line)                                                # the event, the path, what it became
        for batch in session.batches:                                        # ours
            print("   ours:", [(event.kind, event.path.replace(str(folder), "<top>")) for event in batch][:8])
        if took is None or session.shown() != session.held():                # wrong: both, whole
            print("   the tree:", session.shown(), "\n   the disk:", session.held())  # compared by whoever reads
    return took                                                              # for the middle one


def places(top: Path) -> "list[tuple[str, Path, str]]":
    """The same folder told to the app in other words: through a link, in letters of another case, its accent written the
    other way, in a hidden folder; and one that is no repository."""
    made = [(name, checkout((top / f"place-{at}" / folder).resolve())) for at, (name, folder) in enumerate([
        ("through a link", "one"), ("in another case", "Two"), ("its accent the other way", "perch\u00e9"),
        ("under a hidden folder", ".claude/worktrees/w1"), ("no repository", "plain")])]  # five of them
    out = []                                                                 # how each is told
    for name, folder in made:                                                # each
        cwd = str(folder)                                                    # as it is
        if name == "through a link":                                         # another way to it
            cwd = str(folder.parent / "link")                                # its place
            os.symlink(folder, cwd)                                          # leads there
        if name == "in another case":                                        # the same on most disks of this system
            cwd = str(folder.parent / "tWO")                                 # as a person may type it
        if name.startswith("its accent"):                                    # two signs for one letter
            cwd = str(folder.parent / unicodedata.normalize("NFD", folder.name))  # the same to that disk
        if name == "no repository":                                          # git does not know it
            (folder / ".git").rename(folder.parent / "git")                  # taken away
        out.append((name, folder, cwd))                                      # to be tried
    return out                                                               # those the disk takes are used


async def main() -> None:
    """Every move, every way to name the folder."""
    print(platform.platform(), platform.machine(), "python", platform.python_version())  # who answers
    top, took = Path(tempfile.mkdtemp(prefix="lab-rename-")), []             # its own folder
    print("in", top, "->", top.resolve())                                    # a link on this system
    for at, (name, move) in enumerate({**MOVES, "by the Finder": finder}.items()):  # each way
        folder = checkout((top / str(at)).resolve() / "checkout")            # a new one each
        if name == "by the Finder" and sys.platform != "darwin":             # there is none
            continue                                                         # not here
        took.append(await tried(name, folder, str(folder), move))            # its answer
    for name, folder, cwd in places(top):                                    # each way to say where it is
        if not os.path.isdir(cwd):                                           # two names on this disk
            print(f"\n== {name}: this disk has no {cwd!r}")                  # said
            continue                                                         # not here
        took.append(await tried(f"a file renamed, the folder told {name}", folder, cwd, MOVES["a file renamed"], cwd))
        with contextlib.suppress(OSError, AttributeError):                   # a system without one of these calls
            spelled(cwd)                                                     # how everybody writes it
    right = [one for one in took if one is not None]                         # the tree followed
    print(f"\n{len(right)} of {len(took)} right; the middle one after {statistics.median(right):.2f} s, "
          f"the longest {max(right):.2f} s")                                 # the sum


if __name__ == "__main__":                                                   # `python -m tests.macos.lab_rename`
    asyncio.run(main())                                                      # one loop
