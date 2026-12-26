"""A start that the system refused: there is no terminal to show, so its words stand on a card."""
from __future__ import annotations

from ade.model import pane                                                   # the card
from ade.model.command_line import CommandLine                               # what was to run, and where
from ade.model.unstarted import unstarted                                    # why, and what to do
from ade.usecases.terminal import Terminal                                   # the pane


def refused(terminal: Terminal, line: CommandLine, error: OSError) -> str:
    """The pane shows «Not started» with the reason; the same words for whoever asked."""
    said = unstarted(line.argv[0], line.cwd, error)
    terminal.put_card(pane.card(pane.NOT_STARTED, reason=said))
    return said
