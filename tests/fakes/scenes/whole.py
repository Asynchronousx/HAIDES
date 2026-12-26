"""The scene `whole` (`--scene whole`): the panels' scenes composed over the look's
eight rows, so that ONE window shows everything at once. The third row, selected
(«write the api guide», `~/guide`), has its Diff tab (+80,-48, the scene `diff`), its Files tree with a
branch whose name is long enough to wrap, two commits ahead of an upstream, seven published pages and two subagents in its strip (as the scene `files`
gives row 00000002 of the default fixture); the settings panel offers the families and files of the scene `settings`;
the scene `control` says where the control file goes; the real highlighter colours the lines. Every name, line and
value is made up. No layer: a layer's own scene adds its facts beside this one.
"""
from __future__ import annotations

import json                                                                  # transcript lines
from pathlib import Path                                                     # the app's folder

from ade.adapters.git_reader import GitResult                                # an answer of git, extended
from tests.fakes.scenes import control, diff, files, highlighter, settings  # the workers' scenes
from tests.usecases.changes_rig import STATUS                                # C's status line

HEAD = f"# branch.head {diff.BRANCH.decode()}\0".encode()                    # the guide's branch header
LONG = "refactor/made-up-api"                                                # a long branch name (the head may wrap it)
UPSTREAM = f"# branch.head {LONG}\0# branch.upstream origin/{LONG}\0# branch.ab +2 -0\0".encode()  # two ahead


def _line(kind: str, **fields) -> bytes:
    """One transcript line of the guide's session, as Claude Code writes it: JSON, ended."""
    return json.dumps({"type": kind, "cwd": diff.GUIDE, **fields}).encode() + b"\n"


def _talk(n: int) -> bytes:
    """A subagent's transcript: its prompt, its text and one tool call, the call's result."""
    return b"".join([
        _line("user", message={"role": "user", "content": f"made-up question {n}"}),
        _line("assistant", message={"role": "assistant", "content": [
            {"type": "text", "text": f"made-up answer {n}"},
            {"type": "tool_use", "id": f"t{n}", "name": "Grep", "input": {"pattern": f"made-up-{n}"}}]}),
        _line("user", message={"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": f"t{n}", "content": f"made-up result {n}"}]})])


def _pages_and_subagents(reader) -> None:
    """The guide's session: seven published pages after its edits, and two subagents, one ended (`✓`) and one
    running (`◐`, its session's process lives)."""
    path = next(p for p in reader.files if p.name == f"{diff.SESSION}.jsonl")  # the transcript the scene `diff` wrote
    reader.append(path, b"".join(_line("frame-link", sessionId=diff.SESSION, frameUrl=f"https://claude.ai/made-up-page-{i}",
                                       title=f"made-up page {i}", artifactCount=1) for i in range(1, files.PAGES + 1)))
    reader.add_subagent(path, "a0000000000000001", _talk(1),
                        {"agentType": "Explore", "description": "made-up task 1", "finished": True})  # ended: ✓
    reader.add_subagent(path, "a0000000000000002", _talk(2),
                        {"agentType": "general-purpose", "description": "made-up task 2"})  # running: ◐


def _ahead(git) -> None:
    """The guide's branch takes a long name and an upstream it is two commits ahead of (`↑2`)."""
    was = git.answers[STATUS]                                                # the checkout's status, as the scene set it
    git.answers[STATUS] = GitResult(0, was.stdout.replace(HEAD, UPSTREAM), was.stderr, was.cut)  # the headers


def prepare(adapters, root: Path) -> None:
    """The scenes in an order where each keeps what the last one set, then the guide's pages, subagents, upstream."""
    files.prepare(adapters, root)                                            # its checkout's disk and git first
    diff.prepare(adapters, root)                                             # the look's rows; the guide on that disk
    for scene in (settings, control, highlighter):                           # each changes its own fakes only
        scene.prepare(adapters, root)                                        # in turn
    _pages_and_subagents(adapters.transcripts)                               # the pages and the strip
    _ahead(adapters.git)                                                     # the branch beside Files
