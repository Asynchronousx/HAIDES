"""Claude Code's history over a test's transcripts, as the launcher builds it: the port the use cases read through,
with the test's own reader behind it.
"""
from __future__ import annotations

from pathlib import Path                                                     # a made-up root

from ade.adapters.claude.conversations import ClaudeConversations            # the history
from ade.adapters.claude.source import ClaudeSource                          # whose it is
from ade.usecases.sources import Sources                                     # what the use cases are given
from tests.fakes.claude_cli import FakeClaudeCli                             # no session, nothing run
from tests.fakes.env import FakeEnv                                          # a made-up home

ROOT = Path("/made-up")                                                      # never touched


def history(reader, forks=None, env=None) -> ClaudeConversations:
    """Claude Code's history over `reader` (and `forks`, its job files; None: no fork's parent is known)."""
    return ClaudeConversations(FakeEnv(ROOT) if env is None else env, reader, forks)  # nothing is read yet


def claude(reader, forks=None, env=None) -> ClaudeSource:
    """Claude Code as a source whose history is `reader`'s."""
    env = FakeEnv(ROOT) if env is None else env                              # one account's
    return ClaudeSource(FakeClaudeCli(), env, history(reader, forks, env))   # it lists nothing


def over(reader) -> Sources:
    """The sources of a use case that only reads histories: Claude Code alone, its transcripts from `reader`."""
    source = claude(reader)                                                  # the default one
    return Sources({source.source.id: source})                               # under its id
