"""What the window says of a described CLI that cannot serve the app, in the app's words and with the CLI's own name and
line (`model/source.Verdict`). Pure.
"""
from __future__ import annotations

from ade.model import broken_cli                                             # one that is there and does not work
from ade.model.cli_description import Description                            # its names and its lines
from ade.model.command_line import ABSENT_CODES, CliResult                   # how one of its lines ended
from ade.model.path_form import LINUX                                        # the system left out: today's
from ade.model.source import LOGIN, PROGRAM, Verdict                         # what the window draws
from ade.model.typed_line import with_folder                                 # the account of a folder

ABSENT, SIGNED_OUT = "absent", "signed-out"                                  # the two cases a description can tell


def absent(described: Description, label: str) -> Verdict:
    """Its program is not there: not installed, or not where this app looks. `label`: what its account is called."""
    program = described.program                                              # as the person knows it
    return Verdict(ABSENT, f"{label} is not installed, or not on the PATH this app sees: {program}",
                   f"{label} was not found",
                   ("It is not installed, or it is not on the PATH this app sees.", "Its program is called", program),
                   lacks=PROGRAM)


def signed_out(described: Description, label: str, home: str | None = None, host: str = LINUX) -> Verdict:
    """Nobody is signed in to it, or to the account that it keeps in the folder `home`: the line alone would sign in to
    its usual one. `label`: what that account is called."""
    line = " ".join((described.program, *(described.account.login or ())))   # `codex login`
    if home is not None and described.account.variable is not None:          # one that a person added in a folder
        line = with_folder(described.account.variable, home, line, host)     # its folder set first
    return Verdict(SIGNED_OUT, f"{label} is not signed in. To sign in: {line}", f"{label} is not signed in",
                   (f"No account is signed in to {label} here.", "To sign in, run this in a terminal:", line),
                   lacks=LOGIN)


def broken(described: Description, label: str, asked: tuple[str, ...], ran: CliResult, seconds: float) -> Verdict | None:
    """Its program is there and its short line `asked` did not end within `seconds`, was ended by the system, or did not
    find what it runs with. None for any other end: what an exit code of its own means is its file's to say."""
    line = " ".join((described.program, *asked))                             # `codex login status`, as a person types it
    if ran.code is None:                                                     # ended by the app at its bound
        return broken_cli.silent(described.program, label, line, seconds)
    if ran.code < 0 or ran.code in ABSENT_CODES:                             # a signal; a shell's two codes
        return broken_cli.fails(described.program, label, line, ran)
    return None


def slow(label: str, waited: float, most: float) -> str:
    """While a session is being opened: its server has not answered for `waited` seconds; `most`: when it is given up."""
    return f"{label} has not answered for {waited:g} s: the start is given up after {most:g} s"


def no_answer(described: Description, asked: tuple[str, ...], most: float) -> str:
    """The start was given up: nothing its program was asked came to an end."""
    line = " ".join((described.program, *asked))                             # its check line
    return (f"{described.label} does not answer: `{line}` did not end, and the start was given up after {most:g} s. "
            "To see what it waits for, run that line in a terminal.")


def ended_at_once(label: str, code: int | None, words: str) -> str:
    """A start that came to nothing: the program ended before its session was there. `words`: its own for the reason."""
    return f"{label} ended at once, with the code {code}" + (f": «{words}»" if words else "")


def needs_server(described: Description, why: str) -> str:
    """Its server did not start, for this reason (its own words, most often), and its program shows nothing without."""
    return f"{described.label} opens no session without its server, which did not start: {why}"


def not_started_here(described: Description, line: tuple[str, ...]) -> str:
    """HAIDES does not start its server on this system; `line` does."""
    return f"HAIDES does not start {described.label}'s own server on Windows; start it yourself with `{' '.join(line)}`"


def no_server(described: Description, most: float) -> str:
    """Its program answers, and its server did not come up within `most` seconds."""
    return f"{described.label} did not start its server within {most:g} s"
