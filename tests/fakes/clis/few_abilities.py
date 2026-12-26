"""`--scene tests.fakes.clis.few_abilities`, with the scene that gives the rows, before or after it: the page over a
coding CLI that offers little. The one source is Claude Code's, its rows and its lines as they are, but it
declares no account and no way out of one, no agent view, no page a session published, no way to bring a session here,
no delete, no worktree of a session's own and no choice of a model or an effort. Nothing else changes; no `claude` is run.
"""
from __future__ import annotations

from dataclasses import replace                                              # the same source, with less
from pathlib import Path                                                     # the app's folder

import ade.adapters.claude.source as claude                                  # what Claude Code declares
from ade.model.source import DELETE                                          # the act left out

LESS = {"account": False, "agent_view": False, "carry": False, "pages": False, "bring": False, "worktree": False,
        "logout": False, "models": (), "efforts": ()}


def prepare(adapters, root: Path) -> None:
    """The declaration the source is built with, made shorter."""
    claude.CAN = replace(claude.CAN, acts=claude.CAN.acts - {DELETE}, **LESS)  # read once, as the backend is built
