"""The process tree of a smoke's app, read from /proc: every pid under a root recorded WHILE it
runs, with its start time and command line (a walk made after the end finds nothing, even when a grandchild
survived re-parented), then each checked gone by its pid AND its start time (a pid reused by another process is not
the same process). Loaded by `smoke_app.py` from its file (packaging/ is no package); standard library only.
"""
from __future__ import annotations

import os                                                                    # /proc's entries
import threading                                                             # the tree, read while it runs
from pathlib import Path                                                     # /proc's files


class Tree:
    """Every process under a root, read from /proc WHILE it runs (pid → start time, command line), by a thread."""

    def __init__(self, root: int):
        """Start reading the tree of `root` every 0.2 s until `stop`."""
        self.root, self.seen, self.commands = root, {}, {}                   # the record
        self._done = threading.Event()                                       # the end of reading
        self._thread = threading.Thread(target=self._loop, daemon=True)      # the reader
        self._thread.start()                                                 # reading

    def _loop(self) -> None:
        """Read until stopped."""
        while not self._done.is_set():                                       # until `stop`
            self.read()                                                      # once
            self._done.wait(0.2)                                             # a pause

    def read(self) -> None:
        """Add the root and every descendant that runs now, each with what it runs by now: one seen between its fork and its
        exec has its parent's words until then, or none."""
        stats = {pid: stat_of(pid) for pid in os.listdir("/proc") if pid.isdigit()}  # every process now
        tree = {str(self.root)}                                              # found so far
        for _ in range(8):                                                   # a few generations deep
            tree |= {pid for pid, st in stats.items() if st and st[0] in tree}  # a child of the tree
        for pid in tree:                                                     # each one
            if not stats.get(pid):                                           # gone meanwhile
                continue
            start = self.seen.setdefault(pid, stats[pid][1])                 # its start time, when first seen
            words = command_of(pid) if start == stats[pid][1] else ""        # "": it ended, or another has its pid
            self.commands[pid] = words or self.commands.get(pid, "")         # what it runs, or ran last

    def stop(self) -> None:
        """Stop reading."""
        self._done.set()                                                     # the loop ends
        self._thread.join(timeout=2)                                         # joined

    def alive(self) -> list[str]:
        """The recorded pids still running as the same process (same start time)."""
        return [pid for pid, start in self.seen.items()                      # each recorded one
                if (stat_of(pid) or (None, None, "X"))[1:] in ((start, s) for s in "RSDTtWIP")]  # running, no zombie

    def backends(self) -> list[str]:
        """The recorded pids that ran the frozen backend's shell mode."""
        return [pid for pid, words in dict(self.commands).items() if "backend/ade --shell" in words]  # a copy: it reads on


def stat_of(pid: str) -> "tuple[str, str, str] | None":
    """A process's parent pid, start time and state letter from /proc (`Z`: a zombie, ended but not reaped), or
    None when it is gone."""
    try:
        text = Path(f"/proc/{pid}/stat").read_text()                         # `pid (name) state ppid …`
    except OSError:                                                          # gone
        return None                                                          # no such process
    fields = text[text.rindex(")") + 2:].split()                             # after the name
    return fields[1], fields[19], fields[0]                                  # ppid; field 22, the start; the state


def command_of(pid: str) -> str:
    """A process's command line, its words joined by spaces ("" when gone)."""
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace").strip()
    except OSError:                                                          # gone
        return ""                                                            # nothing
