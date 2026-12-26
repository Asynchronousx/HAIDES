"""The guide's list (`--scene tests.shots.guide_rows`, after the scene `whole`): a session of each of six coding CLIs.

Three of the scene's own rows stay, the guide's with its diff, its files, its pages and its subagents. The other five
CLIs come by their own descriptions in `ade/clis` (names, signs), a session each. Nothing of them is run: their programs
are empty files, and behind each stands a `FakeSource`. Every name and number is made up.
"""
from __future__ import annotations

from dataclasses import replace                                              # a real source's names on a fake one
from pathlib import Path                                                     # the app's folder

from ade.adapters.descriptions import Descriptions                           # the CLIs' own files, really read
from ade.model.changes import Counts                                         # `+n,-n`
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.source import LINE, full_key                                  # its pane opens by a line; a row's key
from ade.model.source_list import AddedSource                                # a CLI the person added
from ade.usecases.changes import Changes                                     # who counts a row's lines
from ade.usecases.held_accounts import HeldAccounts                          # who makes the described CLIs' accounts
from ade.usecases.held_build import HeldAdapters                             # what the launcher is given of them
from tests.fakes.cli_lines import FakeCliLines                               # their short lines, never run
from tests.fakes.held_store import FakeHeldStore                             # nothing kept of them
from tests.fakes.outlive import FakeOutlive                                  # no server is started
from tests.fakes.source import FakeSource                                    # an account with nothing behind it

HOME, T = "/home/user", 1794508000000                                        # the fake home; before the look's starts
KEPT = ("0000000a", "0000000d", "0000000c")                                  # of the look's rows: Claude Code's three
WORKS, ASKS, DONE = ("working", "busy"), ("blocked", "waiting"), ("done", "idle")  # a state and its status
ROWS = (                                                                     # whose, name, folder, start, state, sums
    ("codex", "Codex", "move the settings file", "shop", 900, ASKS, None),
    ("opencode", "OpenCode", "a dark look for the charts", "site", 700, WORKS, (31, 4)),
    ("agy", "Antigravity", "resize the pictures", "site", 600, WORKS, None),
    ("pi", "Pi", "sort the release notes", "guide", 550, WORKS, (12, 3)),
    ("dcode", "Deep Agents Code", "test for the empty cart", "shop", 450, DONE, (18, 0)))
SUMS: "dict[str, Counts]" = {}                                               # a row's key → what stands beside it


def row_of(whose: str):
    """The one session of this CLI, as it would list it."""
    n, (_, _, name, folder, start, state, _sums) = next((n, one) for n, one in enumerate(ROWS, 1) if one[0] == whose)
    waits = {"waitingFor": "input needed"} if state is ASKS else {}          # it asks a question
    return row_from_entry({"pid": 7500 + n, "id": f"0000050{n}", "cwd": f"{HOME}/{folder}", "kind": "background",
                           "startedAt": T + 1000 * start, "sessionId": f"00000000-0000-4000-8000-00000000050{n}",
                           "name": name, "state": state[0], "status": state[1], **waits})


def _programs(adapters, bins: Path) -> None:
    """The five CLIs on the PATH the app's programs run with, each an empty file; their own descriptions."""
    bins.mkdir(parents=True)                                                 # a folder of the app's own
    for one in ROWS:
        (bins / one[0]).write_text("", encoding="utf-8")                     # never run
        (bins / one[0]).chmod(0o755)                                         # but found
    given = adapters.env.pty_environment                                     # what they run with
    adapters.env.pty_environment = lambda: {**given(), "PATH": f"{bins}:{given().get('PATH', '')}"}
    adapters.held = HeldAdapters(Descriptions(adapters.env), FakeHeldStore(), FakeCliLines(), FakeOutlive())


def prepare(adapters, root: Path) -> None:
    """Three rows of the scene before stay; the five CLIs, a session each, with what stands beside it."""
    adapters.cli.entries = [one for one in adapters.cli.entries if one.get("id") in KEPT]
    adapters.store.settings["quick_commands"] = "asked"                      # as shipped: the checks' app says «always»
    adapters.added.sources = tuple(AddedSource(one[0], one[0], one[1], None) for one in ROWS)  # from the start
    for whose, _, _, folder, _, _, sums in ROWS:
        adapters.fs.add_dir(f"{HOME}/{folder}")                              # its folder exists
        if sums:
            SUMS[full_key(whose, row_of(whose).key)] = Counts(*sums)         # beside the row
    adapters.fs.add_checkout(f"{HOME}/guide")                                # a repository: New session offers `edits`
    _programs(adapters, root / "clis-bin")
    make, counted = HeldAccounts.source, Changes.counts                      # as the app has them

    def source(self, added, beside):
        """A described CLI's account under its real names and its sign, with nothing behind it."""
        real = make(self, added, beside).source                              # its own description, read
        one = FakeSource(added.id, replace(real.can, open=LINE))
        one.source, one.rows = replace(real, can=one.source.can), (row_of(added.id),)
        return one
    HeldAccounts.source = source
    Changes.counts = lambda self, row: SUMS.get(row.key) or counted(self, row)
