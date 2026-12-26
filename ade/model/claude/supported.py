"""Which Claude Code this app was built for, and what the window says when the one it finds is not that (the
first-run words). Pure: `usecases/readiness` reads the facts through `adapters/claude/cli`
(`version`, `login`), this module judges them, and every word a person reads of them lives here and nowhere else.

Three verdicts, in this order: Claude Code absent (not installed, or not on the PATH this app sees), too old (older
than `FLOOR`), not signed in (`claude auth status` says so beyond doubt). Before them, one of a Claude Code that is
there and whose `--version` does not answer, or fails (`broken`: `model.broken_cli`'s words). What cannot be judged is no verdict: the
window says nothing rather than something false. A version line of another shape and a version newer than
`TESTED_UP_TO` are no verdict either; the use case says each once in the log at start. Each verdict has one line for
the bar and a card (a title, lines whose last is the command to run), each with the one thing to do, quoted from
Claude Code's own documentation (the probe of 2026-11-29). Not signed in, the card offers Claude Code's own login too.
"""
from __future__ import annotations

import re                                                                    # the version line's shape

from ade.model import broken_cli                                             # one that is there and does not work
from ade.model.command_line import CliResult                                 # how its check line ended
from ade.model.path_form import LINUX, WINDOWS                               # the system left out: today's; the one with PowerShell
from ade.model.source import LOGIN, PROGRAM, Verdict                         # what is said, and its one command
from ade.model.typed_line import with_folder                                 # a folder in a shell's line

Version = tuple[int, int, int]                                               # major, minor, patch
FLOOR: Version = (2, 1, 317)                                                 # the oldest supported (probed): every
# command the app runs, as it uses it. The session commands alone need 2.1.257 (changelog: «Changed `claude --resume
# <session-id> --bg` to continue that session under its own ID»; `--all` with `id` and `state` 2.1.169, `fable` 2.1.170);
# 2.1.317 because the app now runs `claude auth status` at each start (changelog 2.1.317: «Fixed `claude auth status`
# exiting before a slow token refresh was saved, which could sign you out on the next run»)
TESTED_UP_TO: Version = (2, 1, 358)                                          # the version this app was built and checked on
ABSENT, TOO_OLD, NOT_LOGGED_IN = "claude-absent", "claude-too-old", "claude-not-logged-in"  # the three kinds
INSTALL = "curl -fsSL https://claude.ai/install.sh | bash"                   # https://code.claude.com/docs/en/setup,
                                                                             # «Native Install (Recommended)»: the first
                                                                             # two systems' line,
INSTALL_POWERSHELL = "irm https://claude.ai/install.ps1 | iex"               # and the third's, for PowerShell
UPDATE = "claude update"                                                     # cli-reference: «Update to latest version»
LOG_IN = "claude auth login"                                                 # `claude auth --help`: «Sign in to your
                                                                             # Anthropic account»
# An account's own folder is named by this variable (https://code.claude.com/docs/en/authentication)
FOLDER = "CLAUDE_CONFIG_DIR"                                                 # set before `LOG_IN`
RUN = "run this in a terminal:"                                              # what comes before a command
RUN_POWERSHELL = "run this in PowerShell:"                                   # before one that its other shell does not know
_SHAPE = re.compile(r"(\d+)\.(\d+)\.(\d+)(?=\s|$)")                          # `2.1.332 (Claude Code)`, at the start


def parse_version(text: str) -> Version | None:
    """The version `claude --version` printed (`2.1.332 (Claude Code)` → (2, 1, 332)); None for a line of another
    shape: no version is guessed from it."""
    found = _SHAPE.match(text)                                               # three numbers at the line's start
    return None if found is None else (int(found[1]), int(found[2]), int(found[3]))  # as a tuple


def shown(version: Version) -> str:
    """A version as Claude Code writes it: `2.1.332`."""
    return ".".join(str(part) for part in version)                           # dotted


def beyond_tested(version: Version | None) -> bool:
    """True for a version newer than `TESTED_UP_TO`: one log line at start, nothing in the window."""
    return version is not None and version > TESTED_UP_TO                    # an unreadable line is not «newer»


def verdict(found: bool, version: Version | None, logged_in: bool | None, host: str = LINUX) -> Verdict | None:
    """The verdict on what was read, or None. Not `found` → absent, whatever else, with the line that installs it on
    `host`; found and older than `FLOOR` → too old, whatever `logged_in`; found, its version fine, newer or unreadable,
    and `logged_in` False → not signed in; `logged_in` None (unknown) or True → None."""
    if not found:                                                            # no `claude` this app can run
        return _absent(host)                                                 # the first thing to do
    if version is not None and version < FLOOR:                              # too old for the app's commands
        return _too_old(version)                                             # whatever the sign-in says
    if logged_in is False:                                                   # signed out, beyond doubt
        return _not_logged_in()                                              # the one command that logs in
    return None                                                              # fine, or not known: nothing said


def broken(ran: CliResult, seconds: float, started: bool = True, program: str = "", host: str = LINUX) -> Verdict:
    """Claude Code is there and its check line ended as `ran` says: not within `seconds` (no code), or it failed; with
    `started` False the system could not start `program`. The setup page's line is what mends one that fails."""
    cli, asked, label = ran.line.argv[0], " ".join(ran.line.redacted()), "Claude Code"  # its line, as a person types it
    if ran.code is None:                                                     # ended by the app at its bound
        return broken_cli.silent(cli, label, asked, seconds)
    run, install = _installs(host)                                           # where; what
    mend = (f"To install it again, {run}", install)                          # the one thing to do
    return broken_cli.fails(cli, label, asked, ran, mend) if started else \
        broken_cli.unstarted(cli, label, program, mend)


def _installs(host: str) -> tuple[str, str]:
    """The setup page's own line for that system and the words before it: on the third one PowerShell's, as every line
    that the window gives there."""
    return (RUN_POWERSHELL, INSTALL_POWERSHELL) if host == WINDOWS else (RUN, INSTALL)


def _absent(host: str) -> Verdict:
    """Claude Code was not found: not installed, or not on the PATH this app sees (127 or 126, and no such
    program along the PATH)."""
    run, install = _installs(host)                                           # where; what
    return Verdict(kind=ABSENT,
                   line=f"Claude Code is not installed, or not on the PATH this app sees. To install it: {install}",
                   title="Claude Code was not found",
                   lines=("It is not installed, or it is not on the PATH this app sees.", f"To install it, {run}",
                          install), lacks=PROGRAM)


def _too_old(version: Version) -> Verdict:
    """Claude Code `version` is older than `FLOOR`: both versions, and both ways to update (`claude --help`:
    «package-manager installs update through the package manager»)."""
    found, floor = shown(version), shown(FLOOR)                              # as Claude Code writes them
    said = f"Claude Code {found} is older than {floor}, the oldest this app supports"  # the bar's line, then the way
    return Verdict(kind=TOO_OLD, line=f"{said}. To update it: {UPDATE}", title="Claude Code is too old",
                   lines=(f"Claude Code {found} was found; this app needs {floor} or newer.",
                          f"Installed with a package manager? Update it there. Otherwise {RUN}", UPDATE))


def _not_logged_in() -> Verdict:
    """No account is signed in to the Claude Code this app runs."""
    return Verdict(kind=NOT_LOGGED_IN,
                   line=f"Claude Code is not signed in. To sign in, {RUN} {LOG_IN}",
                   title="Claude Code is not signed in",
                   lines=("No account is signed in to Claude Code here.",
                          f"Sign in… opens Claude Code's own login in the pane. Or {RUN}", LOG_IN),
                   sign_in=True, lacks=LOGIN)                                # the card's control opens it


def signed_out(label: str, folder: str, host: str = LINUX) -> Verdict:
    """Nobody is signed in to an account that was added: `label` is its name in words, `folder` its own. `LOG_IN` alone
    would sign in to the default account, so the line sets the folder first, as the shell of that system writes it."""
    line = login_line(folder, host)                                          # what signs in there
    return Verdict(kind=NOT_LOGGED_IN, line=f"{label} is not signed in. To sign in, {RUN} {line}",
                   title=f"{label} is not signed in",
                   lines=("Nobody is signed in to this account yet.", f"To sign in, {RUN}", line),
                   sign_in=True, lacks=LOGIN)                                # its own login mends it


def login_line(folder: str, host: str = LINUX) -> str:
    """Claude Code's own login for the account of `folder`, as a person types it: in PowerShell on the third system, in
    a POSIX shell on the others."""
    return with_folder(FOLDER, folder, LOG_IN, host)                         # the folder set first
