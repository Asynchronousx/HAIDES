"""The scene `no_claude` (the first-run words): Claude Code is not on the PATH this app sees, so `claude
--version` cannot start (127) and neither can the list. The bar says the verdict in place of the raw failure, and the
pane's card says it while nothing is selected. Every value here is made up."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.command_line import CliError, CliResult, CommandLine          # a run that could not start, as raised


def _cannot_start(*args: str) -> CliError:
    """`claude <args…>` that could not start in the fake home: the adapter's error, code 127, as a shell says it."""
    said = "claude could not start in /home/user: [Errno 2] made-up: 'claude'"  # the adapter's words, made up
    return CliError(said, CliResult(CommandLine(("claude", *args), "/home/user"), 127, "", said))  # nothing ran


def prepare(adapters, root: Path) -> None:
    """The check and the list both fail to start."""
    adapters.cli.outcomes["version"] = _cannot_start("--version")            # the check: absent
    adapters.cli.list_error = _cannot_start("agents", "--json", "--all")     # the list: the same cause
