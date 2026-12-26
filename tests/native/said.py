"""What a run on a machine of the lab says of itself: one line a step, how long it took and how it went; the facts it
found. A step that fails is said and the next one goes on, so that a machine paid by the minute answers all that it can;
what is known is written after each step, so that a run that is cut off has said it."""
from __future__ import annotations

import json                                                                  # a fact that is no text
import sys                                                                   # where a run is said
import time                                                                  # how long a step takes
import traceback                                                             # where it failed
from contextlib import contextmanager                                        # a step
from pathlib import Path                                                     # the two files
from typing import Callable, Iterator                                        # what looks at a failure; a step's type

SHORT = 420                                                                  # a fact in the summary, in characters


class NotSo(Exception):
    """What a step waited for or looked at is not so: its words say what, and what was there."""


class Story:
    """The steps of one run, in order, and its facts."""

    def __init__(self, folder: Path):
        """`folder` takes `SUMMARY.txt` and `facts.txt`. A step's name and a fact hold any sign, and what this process says goes
        into a log: there the third host's own letters are 256, and the first sign beyond them would end the run."""
        if hasattr(sys.stdout, "reconfigure"):                               # the process's own stream, not a check's
            sys.stdout.reconfigure(encoding="utf-8")                         # before its first word
        self.folder, self.rows, self.facts, self.begun = folder, [], [], time.monotonic()  # nothing yet
        self.looks: "Callable[[], None] | None" = None                       # takes a picture at a step that fails
        folder.mkdir(parents=True, exist_ok=True)                            # brought back whole

    @contextmanager
    def step(self, name: str) -> Iterator[None]:
        """One step: an error in it is said with its place, and is not raised again."""
        begun = time.monotonic()                                             # from here
        print(f"-- {name}", flush=True)                                      # what is being done, should it hang
        try:
            yield                                                            # the step
        except Exception as error:                                           # noqa: BLE001  a step may fail in any way
            self.rows.append(f"FAILED {time.monotonic() - begun:6.1f} s  {name}: {type(error).__name__}: {str(error)[:900]}")
            traceback.print_exc()                                            # whole, in the script's own output
            self.looked()                                                    # as things stand now
        else:
            self.rows.append(f"ok     {time.monotonic() - begun:6.1f} s  {name}")  # it went
        self.write()                                                         # now

    def looked(self) -> None:
        """What the screen shows as a step fails, when somebody can take it; that this fails is said and stops nothing."""
        try:
            _ = self.looks and self.looks()                                  # by whoever has the eyes
        except Exception:                                                    # noqa: BLE001  the step's own reason counts
            traceback.print_exc()                                            # beside it

    def fact(self, name: str, value: object) -> None:
        """Something found, as it is."""
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)  # on one line
        self.facts.append((name, text.strip()))                              # kept in order
        print(f"   {name}: {text.strip()}", flush=True)                      # and said
        self.write()                                                         # now

    @property
    def whole(self) -> bool:
        """Every step went."""
        return not any(row.startswith("FAILED") for row in self.rows)        # none failed

    def write(self) -> None:
        """Both files, as things stand."""
        head = [f"{'WHOLE' if self.whole else 'NOT WHOLE'}: {len(self.rows)} steps in {time.monotonic() - self.begun:.0f} s"]
        short = [f"{name}: {text if len(text) <= SHORT else text[:SHORT] + ' …'}" for name, text in self.facts]  # cut
        (self.folder / "SUMMARY.txt").write_text("\n".join([*head, *self.rows, "", *short]) + "\n", encoding="utf-8")
        (self.folder / "facts.txt").write_text("\n\n".join(f"{name}:\n{text}" for name, text in self.facts), encoding="utf-8")
