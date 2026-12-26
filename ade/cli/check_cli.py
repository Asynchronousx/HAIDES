"""`haides --check-cli <cli> [--prompt <text>] [--folder <folder>]`: runs a coding CLI as the app would, and prints one
line for each thing HAIDES can do with it: yes or no, what was seen, and for a no what would change it. `<cli>` is the
name of a description, the path of one (`….toml`), or a program: one that a file describes is checked as that file says,
also where it is given by its path, and one that has none yet gets the file to begin with. Claude Code is built in: that
is said, and nothing is run.

For whoever makes a CLI and has read `docs/your-cli.md`. It needs no running app and no window. From source it is typed
in any terminal; a package's `haides` is on the PATH of the app's own shells, so there it is typed in HAIDES's Shell.

Exit codes: 0 when the program starts and says its state (for Claude Code: when it is there), 1 when it does not or
cannot be checked, 2 for a line that cannot be read.
"""
from __future__ import annotations

import argparse                                                              # the line
import asyncio                                                               # the check is a coroutine
import os                                                                    # a folder's links, a PATH
import sys                                                                   # standard error
from pathlib import Path                                                     # a file, a folder
from typing import Sequence                                                  # the arguments

from ade.adapters import hosted, scratch                                     # the host's halves; an empty folder
from ade.adapters.clock import Clock                                         # how long each thing takes
from ade.adapters.descriptions import OWN, SUFFIX, Descriptions              # the files
from ade.adapters.env import Env                                             # where they are looked for
from ade.adapters.product_files import ProductFileError, ProductFiles        # where the page can be read
from ade.adapters.sources import ClaudeAccounts                              # the CLI the app knows with no file
from ade.cli.ade import in_utf8                                              # how the client prints
from ade.model.cli_check.examples import named, right, smallest              # how a file is written
from ade.model.cli_check.findings import Finding                             # what is told
from ade.model.cli_description import BESIDE, Description, DescriptionError  # what a file says
from ade.model.path_form import inner                                        # a folder, in the app's own form
from ade.model.terminal.safe_text import one_line                            # a prompt, on one line
from ade.usecases.check_bench import Asked, Outside                          # what is checked, and by what
from ade.usecases.check_cli import CliCheck                                  # the check itself
from ade.usecases.check_listed import ListedCheck                            # of one that lists its sessions
from ade.usecases.held_build import held_adapters                            # what the app's own CLIs run by

FLAG = "--check-cli"                                                         # `ade/__main__` hands on what follows it
EXIT_WORKS, EXIT_NOT = 0, 1                                                  # its answer; a line that cannot be read: 2
PAGE = "docs/your-cli.md"                                                    # what each line asks of a CLI
SHOWN = 160                                                                  # characters of a prompt


class NotFound(LookupError):
    """Nothing here goes by what was asked for."""


def main(argv: Sequence[str], env: Env | None = None) -> int:
    """The check of one CLI, printed line by line. `env`: the real one by itself."""
    in_utf8()                                                                # also through a pipe, to be kept
    asked = _parser().parse_args(argv)                                       # ends here with 2, or with its help
    try:
        return asyncio.run(_check(asked, env or hosted.env()))
    except (NotFound, OSError) as error:                                     # nothing was run
        print(f"haides: {error}", file=sys.stderr)
    except KeyboardInterrupt:                                                # every terminal of it is closed by now
        print("haides: the check was ended before its last line", file=sys.stderr)
    return EXIT_NOT


def _parser() -> argparse.ArgumentParser:
    """How the line is read."""
    parser = argparse.ArgumentParser(f"haides {FLAG}", allow_abbrev=False, epilog=f"What each line asks of a CLI: "
                                     f"{_page()}", description="Runs a coding CLI as HAIDES does, and says what HAIDES "
                                     "can do with it.")
    parser.add_argument("cli", help="the name of a description, the path of one, or a program that has none yet")
    parser.add_argument("--prompt", metavar="<text>", help="a first prompt, sent to its model; without it nothing is")
    parser.add_argument("--folder", metavar="<folder>", help="where it runs; without it a new, empty temporary folder")
    return parser


async def _check(asked: argparse.Namespace, env: Env) -> int:
    """What was meant, then the check of it."""
    file, env = _file(asked.cli, env), _beside(asked.cli, env)               # None: a program, with nothing said of it
    if file is None and _called(asked.cli) == ClaudeAccounts.cli:            # it needs none
        return _built_in(env)
    try:
        described = Descriptions.at(file) if file else _program(asked.cli, env)
        if asked.prompt is not None and (described.sessions or described).prompt is None:  # nothing is typed for a
            raise DescriptionError(f"{'sessions' if described.sessions else 'lines'}.prompt",  # person, ever
                                   "is missing, and only that line takes a --prompt")
    except DescriptionError as error:                                        # the key, why, and how it is written
        key = "sessions" if error.why == BESIDE else error.key               # what takes its place
        print(f"haides: {file or asked.cli}: {error}\n\nWritten right, for example:\n\n{right(key)}", file=sys.stderr)
        return EXIT_NOT
    if asked.folder and not Path(asked.folder).is_dir():
        raise NotFound(f"there is no folder {asked.folder}")
    given, host = held_adapters(env), hosted.name()
    marks = tuple(one.marks for one in (*(await given.descriptions.read()).good, described))
    outside = Outside(env, Clock(), given.lines, given.outlive, hosted.new_pty(), marks, host)
    folder = os.path.realpath(asked.folder or scratch.made())                # its links followed, as for every start
    what = Asked(described, inner(folder, host), asked.prompt)
    check = (ListedCheck if described.sessions else CliCheck)(what, outside)
    print(*_head(asked, described, file, await check.program(), folder), sep="\n", end="\n\n", flush=True)
    try:
        found = [_told(finding) async for finding in check.findings()]
    finally:                                                                 # also when a person has had enough
        await check.end()
        print("", *_left(check, folder, not asked.folder), sep="\n", flush=True)
    starts, says = (next(one.works for one in found if one.what == what) for what in check.needed)
    print(_end(described, file, starts, says, env), f"What each line asks of a CLI: {_page()}", sep="\n", flush=True)
    return EXIT_WORKS if starts and says else EXIT_NOT


def _file(what: str, env: Env) -> Path | None:
    """The file that `what` names: by its path, by the name of its CLI, or by that CLI's program, given alone or with its
    folder; None for a program that no file describes."""
    there = Descriptions(env)                                                # the person's own, and the app's
    file = Path(what) if what.endswith(SUFFIX) else there.file_of(what) or there.file_for(_called(what))
    if file is not None and not file.exists():
        raise NotFound(f"there is no file {file}")
    return file


def _called(what: str) -> str:
    """A program's name, as a file writes it: without its folder, nor what one system puts after it."""
    name = Path(what).name
    return name[:-4] if name.lower().endswith((".exe", ".cmd")) else name    # both are four characters


def _beside(what: str, env: Env) -> Env:
    """The environment a program is found in: one given by its path has its folder first on the PATH."""
    path = Path(what)
    if path.name == what or what.endswith(SUFFIX):                           # a name, or a file
        return env
    own = env.environment()
    return hosted.env({**own, "PATH": os.pathsep.join(filter(None, (str(path.parent.absolute()), own.get("PATH"))))})


def _program(what: str, env: Env) -> Description:
    """A program without a file: the least that can be said of it."""
    name = Path(what).name
    if hosted.installed()(name, env.pty_environment()) is None:              # as a run on this system looks for it
        raise NotFound(f"no file describes a CLI named {what}, and there is no such program on the PATH here")
    return Description(name, name, name, (), ())


def _built_in(env: Env) -> int:
    """The CLI that the app knows by itself: said, with where it is; nothing is run."""
    name = ClaudeAccounts.cli
    found = hosted.installed()(name, env.pty_environment(), False)           # as a run on this system finds it
    print(f"{ClaudeAccounts.label} is built into HAIDES and needs no file that describes it: "
          f"{found or f'{name}, which is not on the PATH here'}.\nThis check is for every other CLI: nothing was run.")
    return EXIT_WORKS if found else EXIT_NOT


# ---- what is printed ----------------------------------------------------------------------------------------------
def _head(asked: argparse.Namespace, described: Description, file: Path | None, program: str | None,
          folder: str) -> tuple[str, str]:
    """What is about to be done: first of all whether a model is asked."""
    first = 'This check sends nothing to a model; with --prompt "<text>" it sends that.' if asked.prompt is None else \
        f"This check sends one prompt to a model: «{one_line(asked.prompt, SHOWN)}»."
    by = f"as {file} describes it" if file else "with no file that describes it"
    return first, (f"{described.label}, {by}: {program or f'{described.program}, which is not on the PATH here'}, run "
                   f"in {folder}.")


def _told(finding: Finding) -> Finding:
    """One of its lines, as soon as it is known."""
    print(finding.line, flush=True)
    return finding


def _left(check: CliCheck | ListedCheck, folder: str, new: bool) -> tuple[str, ...]:
    """What is still there after the check."""
    said = [f"The program has not ended yet, though its window is closed: process {pid}." for pid in check.running]
    if new and (check.keeps or not scratch.removed(folder)):                 # a session works there, or it holds files
        return (*said, *check.left, f"The temporary folder stays: {folder}")
    return (*said, *check.left)


def _end(described: Description, file: Path | None, starts: bool, says: bool, env: Env) -> str:
    """What it comes to, and for a program without a file the file to begin with."""
    listed = described.sessions is not None                                  # it runs without us, and its list speaks
    said = "HAIDES can show it, and what it is doing." if starts and says else \
        "HAIDES cannot start a session of it." if listed and not starts else \
        "HAIDES can start a session of it, and does not know what it is doing: its list does not say." if listed else \
        "HAIDES cannot show it, since it does not run." if not starts else \
        "HAIDES can show it, as open and no more: it does not say what it is doing."
    if file is not None or not starts:
        return said
    own = env.app_dirs().config / OWN / f"{named(described.program)}{SUFFIX}"
    return f"{said}\nFor that a file has to describe it. To begin with, {own}:\n\n{smallest(described.program)}\n"


def _page() -> str:
    """Where the page for who makes a CLI can be read."""
    try:
        return f"{ProductFiles().read().repository}/blob/main/{PAGE}"        # on the web: a package has no such file
    except ProductFileError:                                                 # nothing is known but its name
        return PAGE
