"""A `claude` that replays fixtures: the session list of `tests/fixtures/agents-list-run-p.json` (2.1.322).

Nothing is run. The lines are built by the real adapter's own builders, so a fake line cannot differ from a real
one; each run is recorded with its line and folder, and answers what the test scripted for it.
"""
from __future__ import annotations

import asyncio                                                               # a check held by a test
import json                                                                  # the fixture
from pathlib import Path                                                     # its place
from typing import Mapping                                                   # the inline settings

from ade.adapters.claude.cli import EXECUTABLE, SIGNED_OUT, ClaudeCli, _line, _session  # the adapter, its checks
from ade.model.claude.options import Options                                 # what a session was started with
from ade.model.command_line import CliError, CliResult, CommandLine          # a line; how it ended; its failure

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "agents-list-run-p.json"  # three entries of run P
TESTED = "2.1.332 (Claude Code)"                                             # `version`'s line, unscripted
SIGNED_IN = {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"}  # `auth_status`, unscripted
UNTRUSTED = ("Workspace not trusted. Run `claude` in {} once and accept the trust prompt, then retry.\n")  # run P's


class FakeClaudeCli:
    """`entries` is what the next `list_raw` returns (or `list_error` is raised); `calls` records every call as
    (name, cwd) and `lines` every line run. `outcomes[name]` scripts `run_launch`, `stop`, `remove`, `respawn`
    and `logs`: a (code, stdout, stderr) answer, or a `CliError` to raise; unscripted, a run answers code 0. The two
    checks of the first-run words are scripted there too (`outcomes["version"]`: the line, or a `CliError`; `outcomes["login"]`:
    True, False or None) and recorded apart, in `checks`, so that no test of the commands sees them; `held`, when a
    test sets it, makes `version` wait for it (a check under way). The account row's read is scripted the same way
    (`outcomes["auth_status"]`: the object `auth status` printed, or None; a list gives one item a call, its last one
    kept) and recorded in `checks`. A resume in a folder of `untrusted` answers Claude Code's trust refusal (code 1)
    before any script. `installed` is what `installed_program` answers (None until a test sets a path)."""
    ADAPTER = ClaudeCli                                                      # checked against it

    def __init__(self, entries: list[dict[str, object]] | None = None):
        """With None, the fixture's entries."""
        self.entries = json.loads(FIXTURE.read_text(encoding="utf-8"))["data"] if entries is None else entries
        self.list_error: CliError | None = None                              # raised by `list_raw` when set
        self.outcomes: dict[str, object] = {}                                # name → (code, stdout, stderr) or CliError
        self.calls: list[tuple[str, str]] = []                               # what was asked, and where
        self.lines: list[CommandLine] = []                                   # every line run, with its folder
        self.checks: list[tuple[str, str]] = []                              # every check asked, and where
        self.held: asyncio.Event | None = None                               # set by a test: `version` waits for it
        self.untrusted: set[str] = set()                                     # folders whose resume Claude Code refuses
        self.installed: str | None = None                                    # the program a run would start; None: none
        self._builder = ClaudeCli(env=None)                                  # the real line builders; they read no env

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The current entries, as copies: a caller cannot change the fixture."""
        self.calls.append(("list_raw", cwd))                                 # recorded with its folder
        self.lines.append(_line(cwd, "agents", "--json", "--all"))           # the line the real one runs
        if self.list_error is not None:                                      # a failing or misshapen list
            raise self.list_error                                            # as the real one raises it
        return [dict(entry) for entry in self.entries]                       # as Claude Code wrote them

    def launch_argv(self, cwd: str, settings: Mapping[str, object], model: str | None, effort: str | None,
                    prompt: str | None = None) -> CommandLine:
        """The real adapter's line, its model and effort checked as there (None: no flag)."""
        return self._builder.launch_argv(cwd, settings, model, effort, prompt)  # built by the real code

    def attach_argv(self, session: str, cwd: str) -> CommandLine:
        """The real adapter's line."""
        return self._builder.attach_argv(session, cwd)                       # built by the real code

    def agents_argv(self, cwd: str, settings: Mapping[str, object], model: str | None = None,
                    effort: str | None = None) -> CommandLine:
        """The real adapter's line for Claude Code's agent view, its model and effort checked as there."""
        return self._builder.agents_argv(cwd, settings, model, effort)       # built by the real code

    async def run_launch(self, line: CommandLine) -> CliResult:
        """Record the line; only a launch line is accepted, as by the real adapter."""
        if line.argv[:2] not in ((EXECUTABLE, "--bg"), (EXECUTABLE, "respawn")):                            # the real adapter's refusal
            raise ValueError(f"not a launch line: {line.redacted()}")        # the same message
        return self._answer("run_launch", line)                              # scripted

    async def resume(self, session_id: str, cwd: str, settings: Mapping[str, object],
                     name: str | None = None) -> CliResult:
        """`claude --resume <id> --bg [--name <label>] --settings …`, the real adapter's line, recorded.
        Scripted through `outcomes["resume"]` as the others are; a fourth item, an entry, is listed
        from the next read on (the background entry the resume gives: the same `sessionId`, or another one for a
        copy)."""
        return await self.run_resume(self.resume_argv(session_id, cwd, settings, name))  # the real line, checked

    async def run_resume(self, line: CommandLine) -> CliResult:
        """Record a resume's line, as `resume`, and answer as `outcomes["resume"]` says; no other line is accepted."""
        if line.argv[:2] != (EXECUTABLE, "--resume"):                        # the real adapter's refusal
            raise ValueError(f"not a resume line: {line.redacted()}")        # the same message
        cwd = line.cwd                                                       # the resume's folder
        self.calls.append(("resume", cwd))                                   # recorded with its folder
        self.lines.append(line)                                              # the exact line
        if cwd in self.untrusted:                                            # a folder Claude Code does not trust
            return CliResult(line, 1, "", UNTRUSTED.format(cwd))             # its refusal, as the real one prints it
        outcome = self.outcomes.get("resume", (0, "", ""))                   # unscripted: a plain success
        if isinstance(outcome, CliError):                                    # scripted failure to start
            raise outcome                                                    # as the real one raises it
        code, stdout, stderr, *listed = outcome                              # the answer; an entry, maybe
        self.entries = [*self.entries, *(dict(entry) for entry in listed)]   # listed from the next read on
        return CliResult(line, code, stdout, stderr)                         # with the line it answers

    def resume_argv(self, session_id: str, cwd: str, settings: Mapping[str, object],
                    name: str | None = None) -> CommandLine:
        """The real adapter's line of a resume, checked as there."""
        return self._builder.resume_argv(session_id, cwd, settings, name)    # built by the real code

    def carry_argv(self, file: str, cwd: str, settings: Mapping[str, object], name: str | None = None,
                   mode: str | None = None, effort: str | None = None, model: str | None = None,
                   more: Options = ()) -> CommandLine:
        """The real adapter's line of a conversation of another account, checked as there."""
        return self._builder.carry_argv(file, cwd, settings, name, mode, effort, model, more)  # built by the real code

    def go_on_argv(self, session_id: str, cwd: str, settings: Mapping[str, object] | None = None,
                   name: str | None = None, mode: str | None = None, model: str | None = None,
                   effort: str | None = None, more: Options = ()) -> CommandLine:
        """The real adapter's line of the same conversation, checked as there."""
        return self._builder.go_on_argv(session_id, cwd, settings, name, mode, model, effort, more)  # built by the real code

    def restart_argv(self, session: str, cwd: str) -> CommandLine:
        """The real adapter's line of a row that starts again."""
        return self._builder.restart_argv(session, cwd)                      # built by the real code

    async def stop(self, session: str, cwd: str) -> CliResult:
        """`claude stop <id>`, recorded."""
        return self._answer("stop", _line(cwd, "stop", _session(session)))   # the real line

    async def remove(self, session: str, cwd: str) -> CliResult:
        """`claude rm <id>`, recorded; a refusal is a result, as in the real adapter."""
        return self._answer("remove", _line(cwd, "rm", _session(session)))   # the real line

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """`claude respawn <id>`, recorded."""
        return self._answer("respawn", _line(cwd, "respawn", _session(session)))  # the real line

    async def logs(self, session: str, cwd: str) -> CliResult:
        """`claude logs <id>`, recorded."""
        return self._answer("logs", _line(cwd, "logs", _session(session)))   # the real line

    async def version(self, cwd: str) -> str:
        """`claude --version`, recorded in `checks`; `outcomes["version"]`: the line, or a `CliError` to raise
        (127: absent); unscripted, the version this app was tested up to."""
        self.checks.append(("version", cwd))                                 # recorded with its folder
        if self.held is not None:                                            # a test holds the check
            await self.held.wait()                                           # until it lets go
        outcome = self.outcomes.get("version", TESTED)                       # scripted, or a recent one
        if isinstance(outcome, CliError):                                    # cannot start, or failed
            raise outcome                                                    # as the real one raises it
        return outcome                                                       # the first line, as written

    async def auth_status(self, cwd: str) -> dict | None:
        """`claude auth status --json`, recorded in `checks`; `outcomes["auth_status"]`: the object, or None, or a list
        of them taken in turn (the last one stays); unscripted, signed in with no address."""
        self.checks.append(("auth_status", cwd))                             # recorded with its folder
        outcome = self.outcomes.get("auth_status", SIGNED_IN)                # scripted, or signed in
        if isinstance(outcome, list):                                        # one answer a call
            outcome = outcome.pop(0) if len(outcome) > 1 else (outcome[0] if outcome else None)  # the last one stays
        return dict(outcome) if isinstance(outcome, dict) else outcome       # a copy: the script stays as written

    def login_argv(self, cwd: str) -> CommandLine:
        """The real adapter's line, `claude auth login`."""
        return self._builder.login_argv(cwd)                                 # built by the real code

    def logout_argv(self, cwd: str) -> CommandLine:
        """The real adapter's line, `claude auth logout`."""
        return self._builder.logout_argv(cwd)                                # built by the real code

    async def logout(self, cwd: str) -> CliResult:
        """That line, recorded in `checks`; `outcomes["logout"]`: how it ended; done, nobody is signed in from
        then on."""
        self.checks.append(("logout", cwd))                                  # recorded with its folder
        ran = self.outcomes.get("logout", CliResult(self.logout_argv(cwd), 0, "", ""))  # scripted, or done
        if ran.code == 0:
            self.outcomes.update(auth_status=SIGNED_OUT, login=False)        # as both checks say it
        return ran

    async def installed_program(self) -> str | None:
        """`installed` as a test set it (None by default); nothing is run, nothing recorded."""
        return self.installed                                                # the settable text

    async def login(self, cwd: str) -> bool | None:
        """`claude auth status --json`, already reduced as the real one reduces it; recorded in `checks`;
        `outcomes["login"]`: True, False or None; unscripted, signed in."""
        self.checks.append(("login", cwd))                                   # recorded with its folder
        return self.outcomes.get("login", True)                              # never raises, as the real one

    async def standing(self, cwd: str) -> tuple[bool | None, str | None]:
        """`login`, scripted and recorded as it is, with `outcomes["folder"]`: the folder the answer names (None: not
        said)."""
        return await self.login(cwd), self.outcomes.get("folder")            # one check, as the real one's

    def _answer(self, name: str, line: CommandLine) -> CliResult:
        """Record the call and its line, then answer as scripted."""
        self.calls.append((name, line.cwd))                                  # recorded with its folder
        self.lines.append(line)                                              # the exact line
        outcome = self.outcomes.get(name, (0, "", ""))                       # unscripted: a plain success
        if isinstance(outcome, CliError):                                    # scripted failure to start
            raise outcome                                                    # as the real one raises it
        code, stdout, stderr = outcome                                       # a scripted answer
        return CliResult(line, code, stdout, stderr)                         # with the line it answers
