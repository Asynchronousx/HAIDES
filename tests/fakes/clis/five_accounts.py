"""`--scene tests.fakes.clis.five_accounts`: thirty sessions on six accounts of five coding CLIs, as the drawing of the
window with several CLIs has them, and `--scene tests.fakes.clis.two_accounts` with two accounts of Claude Code alone.

Claude Code's usual account is called «personal» and one more is «work»; the others are the CLIs of `ade/clis`, by their
own files (names, signs), and `your-cli`, which a file of the person's describes and nobody drew a sign for. Nothing of
any of them is run: behind each stands a `tests/fakes/source.FakeSource`, and their programs are empty files. Two rows
are pinned, two wait for the person, two finished while nobody looked, two are open in another terminal. After another
scene (`whole`), a session of the usual account that has the name of one there is that one: its diff, its files, its
pages and its subagents stay.
"""
from __future__ import annotations

from dataclasses import replace                                              # a real source's names on a fake one
from pathlib import Path                                                     # the app's folder
from shutil import which                                                     # the stand-in terminal's programs

from ade.model.changes import Counts                                         # `+n,-n`
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.cli_models import Model                                       # what a start can be given
from ade.model.model_list import NOTHING, ModelList                          # all of an account's
from ade.model.record import OPEN, Entry, Record                             # a pinned one, as the last run wrote it
from ade.model.row import Row                                                # a session
from ade.model.source import LINE, full_key                                  # its pane opens by a line; a row's key
from ade.model.source_list import AddedSource                                # an account a person added
from ade.usecases.changes import Changes                                     # who counts a row's lines
from ade.usecases.held_accounts import HeldAccounts                          # who makes the described CLIs' accounts
from ade.usecases.held_build import HeldAdapters                             # what the launcher is given of them
from ade.adapters.descriptions import OWN, Descriptions                      # their files, really read
from tests.fakes.cli_lines import FakeCliLines                               # their short lines, never run
from tests.fakes.held_store import FakeHeldStore                             # nothing kept of them
from tests.fakes.outlive import FakeOutlive                                  # no server is started
from tests.fakes.source import FakeSource                                    # an account with nothing behind it

HOME, T = "/home/user", 1794970000000                                        # the fake home; a made-up start, ms
USUAL, WORK, CODEX, OPENCODE, AGY, YOURS = "", "claude@work", "codex", "opencode", "agy", "your-cli"  # their ids
ADDED = (AddedSource(WORK, "claude", "work", f"{HOME}/.claude-work"), AddedSource(CODEX, "codex", "Codex", None),
         AddedSource(OPENCODE, "opencode", "OpenCode", None), AddedSource(AGY, "agy", "Antigravity", None),
         AddedSource(YOURS, "your-cli", "your-cli", None), AddedSource("my-cli", "my-cli", "my-cli", None),
         AddedSource("pi", "pi", "Pi", None),
         AddedSource("codex@second", "codex", "second codex", f"{HOME}/.codex-second"))  # as they came
YOUR_CLI = 'name = "your-cli"\nlabel = "your-cli"\nprogram = "your-cli"\nversions = []\n[lines]\nstart = []\n'  # signless
EFFORTS = ("low", "medium", "high", "xhigh", "max")                          # of each model of Claude Code's
OFFERS = {WORK: tuple(Model(word, word, EFFORTS) for word in ("haiku", "sonnet", "opus", "fable")),
          CODEX: tuple(Model(word, word, ()) for word in ("gpt-5.5", "gpt-5.5-codex", "gpt-5.4-mini")),
          AGY: tuple(Model(word.replace(" ", "-"), word, ()) for word in ("gemini pro high", "gemini pro low",
                                                                          "gemini flash"))}  # OpenCode: no choice of any
ASKS, ALLOW = "input needed", "permission prompt"                            # what a session waits for
WORKS, WAITS, DONE = ("working", "busy"), ("blocked", "waiting"), ("done", "idle")  # its state and its status
ROWS = (                                                                     # as listed: whose, name, folder, state, more
    (USUAL, "tidy the retry test", "shop", WAITS, {"for": ALLOW, "since": 12, "counts": (12, 3), "pin": 2}),
    (CODEX, "move the settings file", "shop", WAITS, {"for": ASKS, "since": 3, "pin": 1}),
    (USUAL, "write the api guide", "guide", WORKS, {"counts": (48, 6)}),
    (WORK, "round the invoice totals and the tax lines", "books", WORKS, {"counts": (9, 9)}),
    (YOURS, "shorter names for the filters", "shop", WORKS, {}),
    (WORK, "split the config reader", "books", DONE, {"counts": (120, 84), "ready": True}),
    (CODEX, "why is the first page so slow on a phone", "site", DONE, {"ready": True}),
    (OPENCODE, "a dark look for the charts", "site", WORKS, {"counts": (31, 0)}),
    (WORK, "update the lint rules", "books", DONE, {}),
    (WORK, "read the import log", "ledger", DONE, {"elsewhere": True}),
    (USUAL, "release notes for march", "guide", DONE, {}),
    (CODEX, "one test for the date parser", "shop", DONE, {"counts": (22, 1)}),
    (WORK, "customers without an address", "ledger", DONE, {}),
    (OPENCODE, "the map on small screens", "site", DONE, {}),
    (AGY, "a script that resizes pictures", "tools", DONE, {}),
    (WORK, "sort the archive by year", "ledger", DONE, {}),
    (USUAL, "clean up the old branches", "shop", DONE, {}),
    (USUAL, "translate the help page", "guide", DONE, {}),
    (CODEX, "compare the two parsers", "shop", DONE, {"elsewhere": True}),
    (WORK, "how do the reports add up", "ledger", DONE, {}),
    (OPENCODE, "a smaller start page", "site", DONE, {}),
    (USUAL, "backup before the move", "tools", DONE, {}),
    (AGY, "explain the build steps", "tools", DONE, {}),
    (WORK, "rename the price fields", "books", DONE, {}),
    (CODEX, "keyboard for the date field", "site", DONE, {}),
    (WORK, "find the slow query", "ledger", DONE, {}),
    (USUAL, "notes from the review", "guide", DONE, {}),
    (OPENCODE, "icons for the menu", "site", DONE, {}),
    (USUAL, "a list of open questions", "guide", DONE, {}),
    (AGY, "try the new test runner", "tools", DONE, {}),
)


MINE, PI = "my-cli", "pi"                                                    # a second CLI with no sign of its own; a fifth drawn one
MORE = ((MINE, "a word for the empty list", "shop", WAITS, {"for": ASKS, "since": 5}),
        (MINE, "count the open files", "tools", DONE, {}), (PI, "a shorter setup page", "guide", DONE, {}))  # in the scenes
                                                                             # that have them


def entry(n: int, name: str, folder: str, state: tuple[str, str], more: dict) -> dict:
    """The `n`th row as `claude agents --json --all` would list it: the first one started last, so that it is on top."""
    session = f"00000000-0000-4000-8000-{n:012x}"                            # its conversation
    said = {"pid": 7000 + n, "cwd": f"{HOME}/{folder}", "startedAt": T - 1000 * n, "sessionId": session, "name": name,
            "status": state[1]}
    if more.get("elsewhere"):                                                # open in another terminal
        return {**said, "kind": "interactive"}
    return {**said, "id": f"{n:08x}", "kind": "background", "state": state[0],
            **({"waitingFor": more["for"]} if "for" in more else {})}        # what it waits for


def listed(ids: "tuple[str, ...]", before: "list[dict]") -> "dict[str, list[tuple[dict, dict]]]":
    """The rows of these accounts: whose → each one's entry and what else is said of it, numbered as in `ROWS`; one of
    the usual account is the session of `before` that has its name, if there is one."""
    rows: "dict[str, list[tuple[dict, dict]]]" = {one: [] for one in ids}
    there = {one["name"]: {key: one[key] for key in ("id", "sessionId", "cwd")} for one in before if one.get("id")
             and one.get("name")}                                            # those another scene gave facts to
    for n, (whose, name, folder, state, more) in enumerate((*ROWS, *MORE), 1):
        if whose in rows:                                                    # one of them
            same = there.get(name, {}) if whose == USUAL else {}
            rows[whose].append(({**entry(n, name, folder, state, more), **same}, more))
    return rows


def _kept(adapters, whose: str, one: dict, more: dict) -> None:
    """What the app itself keeps of a row: that it was pinned, that it finished unseen, since when it waits, its sums."""
    key = full_key(whose, row_from_entry(one).key)                           # as the app holds it
    if "pin" in more:                                                        # minutes ago: the last pinned is on top
        own = Entry(session_id=one["sessionId"], id=one["id"], pid=None, kind="background", name=one["name"], label=None,
                    cwd=one["cwd"], first_started_at=one["startedAt"], last_listed=adapters.clock.now() - 30, state=OPEN,
                    pinned_at=adapters.clock.now() - 60 * (10 - more["pin"]))
        store = adapters.record.of(whose)                                    # its account's own file
        store.record = Record(None, {**store.record.entries, one["sessionId"]: own})
    if more.get("ready"):
        adapters.ready.ready.append(key)                                     # `ready.json`
    if "since" in more:
        adapters.seen.waits[key] = (adapters.clock.now() - 60 * more["since"], None)  # `seen.json`
    if "counts" in more:
        SUMS[key] = Counts(*more["counts"])                                  # beside the row


CLIS = ("codex", "opencode", "agy", "your-cli")                              # the programs of the described ones
SUMS: "dict[str, Counts]" = {}                                               # a row's key → what stands beside it


def _rows(them: "list[tuple[dict, dict]]") -> "tuple[Row, ...]":
    """An account's rows, as its CLI would give them."""
    return tuple(row_from_entry(one) for one, _ in them)


def having(ids: "tuple[str, ...]", usual: str = "personal", clis: "tuple[str, ...]" = CLIS):
    """A scene's `prepare` for these accounts, the usual one called `usual`, with the programs of these described CLIs."""
    def prepare(adapters, root: Path) -> None:
        """The rows, the accounts, and what the app kept of both."""
        rows, bins = listed(ids, adapters.cli.entries), root / "clis-bin"    # by account; where the programs are
        for whose, them in rows.items():
            for one, more in them:
                adapters.fs.add_dir(one["cwd"])                              # its folder exists
                _kept(adapters, whose, one, more)
        adapters.cli.entries = [one for one, _ in rows[USUAL]]               # Claude Code's own list
        adapters.added.sources = tuple(one for one in ADDED if one.id in ids)  # the others, from the start
        adapters.added.folders.update(one.home for one in ADDED if one.home)
        def work(source) -> None:
            """The second account of Claude Code: its rows, its models."""
            source.rows, source.listed = _rows(rows[WORK]), ModelList(OFFERS[WORK])
        adapters.accounts.scripts["work"] = work
        programs(adapters, bins, clis)
        adapters.added.first_name = usual                                    # the name its person gave the usual one
        make, counted = HeldAccounts.source, Changes.counts                  # as the app has them

        def source(self, added, beside):
            """A described CLI's account under its real names and its sign, with nothing behind it."""
            real = make(self, added, beside).source
            one = FakeSource(added.id, replace(real.can, open=LINE))
            one.source, one.rows = replace(real, can=one.source.can), _rows(rows.get(added.id, []))
            one.listed = ModelList(OFFERS[added.id]) if added.id in OFFERS else ModelList(takes=NOTHING)
            return one
        HeldAccounts.source = source
        Changes.counts = lambda self, row: SUMS.get(row.key) or counted(self, row)
    return prepare


def programs(adapters, bins: Path, clis: "tuple[str, ...]" = CLIS) -> None:
    """The PATH the app's programs run with: each of these described CLIs, an empty file, and what the pane's stand-in
    terminal runs; no coding CLI of this computer's. `your-cli` is known by a file of the person's."""
    bins.mkdir(parents=True)
    for name in clis:
        (bins / name).write_text("", encoding="utf-8")
        (bins / name).chmod(0o755)
    for name in ("sh", "stty", "cat"):                                       # what the pane's stand-in terminal runs
        if real := which(name):                                              # where this host has it
            (bins / name).symlink_to(real)                                   # this one alone, not its folder
    own = adapters.env.app_dirs().config / OWN                               # where a person puts a description
    own.mkdir(parents=True, exist_ok=True)
    for name in {"your-cli", *(one for one in clis if one == MINE)}:         # the second one in its scene alone
        (own / f"{name}.toml").write_text(YOUR_CLI.replace("your-cli", name), encoding="utf-8")
    given = adapters.env.pty_environment                                     # what the app's programs run with
    adapters.env.pty_environment = lambda: {**given(), "PATH": str(bins)}
    adapters.held = HeldAdapters(Descriptions(adapters.env), FakeHeldStore(), FakeCliLines(), FakeOutlive())


prepare = having((USUAL, WORK, CODEX, OPENCODE, AGY, YOURS))                  # all of them
