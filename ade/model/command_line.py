"""A command line of a coding CLI, how it ended, and its two failures: the words every use case and every adapter
share, whichever CLI is behind them. Pure: nothing runs here. (The table's own commands are `model/command`.)
"""
from __future__ import annotations

from dataclasses import dataclass                                            # a line, a result

PROMPT_MARK = "<prompt>"                                                     # what a logged line shows for the prompt
ABSENT_CODES = (126, 127)                                                    # it cannot start: a shell's two codes


@dataclass(frozen=True)
class CommandLine:
    """A command line and the folder it runs in: the two are never apart."""
    argv: tuple[str, ...]                                                    # the executable first; no shell
    cwd: str                                                                 # the working directory
    prompts: tuple[int, ...] = ()                                            # which arguments hold a prompt, for a line
                                                                             # that has it before a `--` or with none

    def redacted(self) -> tuple[str, ...]:
        """The line for the log: each argument with a prompt, and everything after a bare `--` (the first prompt),
        replaced by `PROMPT_MARK`."""
        said = tuple(PROMPT_MARK if n in self.prompts else one for n, one in enumerate(self.argv))  # where it is told
        if "--" not in said:                                                 # no prompt behind one
            return said                                                      # as it is
        return said[:said.index("--") + 1] + (PROMPT_MARK,)                  # up to the `--`, then the mark


NOT_THERE = 127                                                              # the exit code of a line that could not be
                                                                             # run at all, as a shell reports it


@dataclass(frozen=True)
class CliResult:
    """How a command of a CLI ended, as written."""
    line: CommandLine                                                        # what was run, and where
    code: int | None                                                         # its exit code; None when it timed out
    stdout: str                                                              # as printed
    stderr: str                                                              # as printed: shown as written, never rephrased


class CliError(RuntimeError):
    """A command that failed where an answer was needed; `result` holds what it printed."""

    def __init__(self, message: str, result: CliResult):
        """`message` is the error's own text; `result` the whole outcome."""
        super().__init__(message)                                            # the message
        self.result = result                                                 # the raw output, for the state's `rows_problem`


class ListShapeError(CliError):
    """A list that did not print what a list prints: the raw output is shown, never a silent empty list."""
