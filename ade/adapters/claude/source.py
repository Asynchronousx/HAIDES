"""Claude Code as a source of sessions: the port over `ClaudeCli`, whose lines, folders and bounds go through as they
are.

The list, the two checks and the account run in the person's home, as they always did; an act runs in the session's own
folder. What Claude Code refuses comes back as written.

One `Env` stands behind one account: every run and the pane take their variables from it (`environment`), the history
its folder. This is the default account, in the folder the person's own environment names; one that a person added is an
`AddedAccount` (`added_account`), over an `Env` whose config folder is that account's.
"""
from __future__ import annotations

from dataclasses import replace                                              # an ability this account lacks
from typing import Callable, Mapping                                         # the listener of a change; variables

from ade.adapters.claude.cli import CHECK_TIMEOUT_S, EXECUTABLE, ClaudeCli   # the command lines
from ade.adapters.claude.conversations import ClaudeConversations            # its history
from ade.adapters.claude.same import ClaudeSame                              # another account's conversation, itself
from ade.adapters.claude.turns import ClaudeTurns                            # a session's turns
from ade.adapters.claude.program import Program                              # its version, kept for other accounts
from ade.adapters.env import CALLER_VARIABLE, Env                            # the id a session's commands have; the home, the variables
from ade.model.account import AccountView, account_view                      # who is signed in
from ade.model.claude.entry import row_from_entry                            # an entry of the list
from ade.model.claude.supported import FOLDER, beyond_tested, broken, parse_version, shown, verdict  # the versions; a variable
from ade.model.claude.trust import untrusted                                 # the refusal of a folder
from ade.model.cli_cells import cells_of                                     # its sign in cells
from ade.model.cli_models import Model                                       # one a start can be given
from ade.model.command_line import ABSENT_CODES, CliError, CliResult, CommandLine  # a line, and how it ended
from ade.model.model_list import ModelList                                   # all of them
from ade.model.path_form import LINUX, inner                                 # a path's written forms
from ade.model.row import EntryShapeError, Row                               # a session; a changed entry
from ade.model.settings import EFFORTS, LAUNCH_SETTINGS, MODELS, launch_settings  # a start's choices
from ade.model.source import (BACKGROUND, DEFAULT, DELETE, LINE, LISTED, LOGS, PANE, RESTART, STOP, UNREADABLE,
                              UNTESTED, Capabilities, Check, NotOffered, Resume, Source, SourceRead, Start, Verdict)
from ade.model.typed_line import in_folder, with_folder                      # a line as a person types it

LABEL = "Claude Code"                                                        # the name a person reads
SIGN = "M7 2v10M11.65 4.4 2.35 9.6M2.35 4.4 11.65 9.6"                       # the app's own drawing, not its maker's
TREES = "/.claude/worktrees/"                                                # where Claude Code makes a repository's
ACTS = {STOP: "stop", RESTART: "respawn", DELETE: "remove", LOGS: "logs"}    # the port's word → `ClaudeCli`'s method
CAN = Capabilities(open=LINE, live=LISTED, waiting=True, elsewhere=True, survives_pane=True, start=(PANE, BACKGROUND),
                   resume=(PANE, BACKGROUND), acts=frozenset(ACTS), past=True, conversation=True, subagents=True,
                   touched=True, pages=True, fork_parent=True, agent_view=True, bring=True, trust=True, account=True,
                   logout=True, models=MODELS, efforts=EFFORTS, worktree=True, told=True,
                   leads=True, carry=True)                                   # no `joins`: its flow is `bring`

HYPERLINK_ENV: Mapping[str, str] = {"FORCE_HYPERLINK": "1"}                  # with it Claude Code shows a link by its text
                                                                             # alone; else the address follows (2.1.358)


class ClaudeSource:
    """`SessionSource` and `AgentViewSource` over Claude Code."""

    def __init__(self, cli: ClaudeCli, env: Env, conversations: ClaudeConversations):
        """The default source, in the config folder the person's own environment names. Nothing is run."""
        can = CAN if conversations.names_parents else replace(CAN, fork_parent=False)  # no job files are read
        self.source = Source(DEFAULT, EXECUTABLE, LABEL, None, can, cells_of(SIGN), runs=f"{EXECUTABLE} --bg",
                             variable=CALLER_VARIABLE, line=SIGN)            # its rows keep their keys
        self.conversations: ClaudeConversations | None = conversations       # its history
        self.turns = ClaudeTurns(conversations.find)                         # and what was asked and answered in it
        self.same = ClaudeSame(cli, conversations, self._usable,            # and its goes-on with another account's
                               lambda: env.app_dirs().data / "set-aside" / "tasks")
        self.on_change: Callable[[], None] | None = None                     # never called: Claude Code is polled
        self._cli, self._env = cli, env                                      # the lines; the home and the variables
        self._host = LINUX                                                   # whose paths, until told: today's
        self.program = Program()                                             # one program for every account

    def use_host(self, host: str) -> None:
        """The system whose paths Claude Code writes, in its list and in its history: every path of an answer is in its
        inner form (`model.path_form`). Told once, before any read."""
        self._host = host                                                    # the list's
        self.conversations.use_host(host)                                    # and the transcripts'

    async def read_rows(self) -> SourceRead:
        """`claude agents --json --all` in the home, each entry parsed, one at rest in the worktree it had moved into
        (`at_rest`); then the program a start would run."""
        rows, bad = [], []                                                   # parsed; misshapen
        for entry in await self._cli.list_raw(self._home()):                 # every session, whoever started it
            try:
                rows.append(row_from_entry(entry, self._host))               # raw values kept
            except EntryShapeError as error:                                 # a changed shape
                bad.append(error)                                            # shown, never dropped in silence
        rows = await self.conversations.where_left(rows)                     # the list names their first folder
        program = await self._cli.installed_program()                        # once a read; None: none is there
        return SourceRead(tuple(rows), tuple(bad), None if program is None else inner(program, self._host))  # as rows

    async def check(self) -> Check:
        """The version; then, unless the version alone says too old, the sign-in. A `claude` whose `--version` fails or
        does not end is absent only when the PATH has none; one that is there is told as what it is (`_broken`)."""
        home = self._home()                                                  # where both checks run
        try:
            version = parse_version(await self.program.asked(self._cli, home))  # the first line it printed
        except CliError as error:                                            # it did not answer
            return Check(await self._broken(error))                          # why, and the one thing to do
        said = verdict(True, version, None, self._host)                      # what the version alone says
        if said is None:                                                     # not too old: is anyone signed in?
            said = verdict(True, version, await self._cli.login(home), self._host)  # out beyond doubt, or nothing said
        note = UNREADABLE if version is None else UNTESTED if beyond_tested(version) else None  # for the log
        return Check(said, None if version is None else shown(version), note)  # judged

    async def _broken(self, error: CliError) -> Verdict | None:
        """What is said of a `claude` whose `--version` failed as `error` says. Not found: looked for along the PATH, for
        a script that cannot find `node` ends with the same code as one that is not there."""
        ran, started = error.result, not isinstance(error.__cause__, OSError)  # how it ended; whether it began
        there = await self._cli.installed_program() if ran.code is not None else EXECUTABLE  # what hangs is there
        if there is None:                                                    # nothing along the PATH
            return verdict(False, None, None, self._host) if ran.code in ABSENT_CODES else None  # else not known
        return broken(ran, CHECK_TIMEOUT_S, started, there, self._host)      # in words

    def environment(self) -> dict[str, str]:
        """The variables of a pty and of every `claude` run: built in `Env.pty_environment`, handed on unchanged."""
        return self._env.pty_environment()                                   # read at each call

    def open_environment(self, row: Row) -> dict[str, str]:
        """`environment`, and `HYPERLINK_ENV` while the session runs: `claude attach` draws it and decides how its links
        look. An attach that wakes a session may start Claude Code's background service, which hands its own variables
        to every command of its sessions. A value of the person's own stays, whatever it is."""
        given = self.environment()                                           # read at each call
        return {**HYPERLINK_ENV, **given} if row.pid is not None else given  # its process lives, and so the service

    def models(self, ask: bool = True, fresh: bool = False, folder: str | None = None) -> ModelList:
        """A start's closed list, each one with every effort. Claude Code is asked nothing."""
        can = self.source.can                                                # as it is declared
        return ModelList(tuple(Model(word, word, can.efforts) for word in can.models))  # read as it is written

    def open_line(self, row: Row) -> CommandLine:
        """`claude attach <id>` in the session's folder."""
        return self._cli.attach_argv(row.id, row.cwd)                        # a row with no id is refused there

    def start_line(self, start: Start) -> CommandLine:
        """`claude --bg …` in the folder, with the palette's inline settings."""
        settings = launch_settings(start.palette, start.worktree)            # the widget's colours; where it edits
        return self._cli.launch_argv(start.folder, settings, start.model, start.effort, start.prompt)  # checked there

    def resume_line(self, resume: Resume) -> CommandLine:
        """`claude --resume <id> --bg …` in the folder, with the palette's inline settings."""
        settings = launch_settings(resume.palette, resume.worktree)          # as its start's: Claude Code makes no
                                                                             # second worktree inside one (2.1.355)
        return self._cli.resume_argv(resume.conversation, resume.folder, settings, resume.label)  # checked there

    async def carries(self, row: Row) -> str | None:
        """The session's transcript, wherever its folder put it; None before the first prompt."""
        return None if row.session_id is None else await self.conversations.file_of(row.session_id)

    async def carry_line(self, resume: Resume, file: str) -> CommandLine:
        """Of a session that an earlier build moved as a copy (`same` moves one now): `claude --bg --resume <file>
        --fork-session …` in the folder, with the palette's inline settings, and with the
        permission mode and the effort that the conversation stands in: a copy would begin in this account's own."""
        settings = launch_settings(resume.palette, resume.worktree)          # as its start's
        stands = await self.conversations.stands(file)                       # as its last lines say
        return self._cli.carry_argv(file, resume.folder, settings, resume.label, *stands)  # checked there

    def typed(self, row: Row) -> str | None:
        """`claude attach <id>` while its process runs in the background, else `claude --resume <its conversation>`, in
        its folder, with an added account's own folder named."""
        live = row.kind == "background" and row.pid is not None and row.id   # a resume would start a copy beside it
        if not live and not row.session_id:                                  # keyed by its pid: nothing names it
            return None
        line = f"claude attach {row.id}" if live else f"claude --resume {row.session_id}"  # each a plain word
        home = self.source.home                                              # None: the account of the person's shell
        return in_folder(row.cwd, line if home is None else with_folder(FOLDER, home, line, self._host), self._host)

    async def run(self, line: CommandLine) -> CliResult:
        """A resume's line, or a start's; `ClaudeCli` refuses any other."""
        run = self._cli.run_resume if line.argv[1:2] == ("--resume",) else self._cli.run_launch  # by its first flag
        return await run(line)                                               # the line exactly as built

    async def act(self, verb: str, row: Row) -> CliResult:
        """`claude stop`, `respawn`, `rm` or `logs` on the session, in its folder; `rm`, which takes its worktree away,
        in the repository above it: Windows removes no folder that a program stands in."""
        if verb not in ACTS:                                                 # not declared
            raise NotOffered(f"{LABEL} offers no {verb!r} from here")        # named; nothing ran
        folder = row.cwd.partition(TREES)[0] if verb == DELETE else row.cwd  # the same where it has none
        return await getattr(self._cli, ACTS[verb])(row.id, folder)          # its words as written

    def untrusted(self, result: CliResult) -> bool:
        """«Workspace not trusted», with exit code 1."""
        return untrusted(result.code, result.stderr + result.stdout)         # told in `model/claude/trust`

    async def account(self) -> AccountView:
        """`claude auth status` in the home, reduced to the menu's facts."""
        return account_view(await self._cli.auth_status(self._home()))       # nothing else of it is kept

    def login_line(self) -> CommandLine:
        """`claude auth login` in the home."""
        return self._cli.login_argv(self._home())                            # a person answers it in the pane

    def choose_line(self) -> CommandLine:
        """None: an account of Claude Code has one sign-in."""
        raise NotOffered(f"{LABEL} has no choice among sign-ins")            # each in a folder of its own

    def signs_changed(self) -> None:
        """Nothing kept here hangs on who is signed in."""

    def logout_line(self) -> CommandLine:
        """`claude auth logout` in the home."""
        return self._cli.logout_argv(self._home())                           # it asks nothing

    async def logout(self) -> CliResult:
        """That line, run here."""
        return await self._cli.logout(self._home())                          # with this account's folder

    def agent_view_line(self, start: Start) -> CommandLine:
        """`claude agents …` in the folder: Claude Code's own view of its sessions."""
        return self._cli.agents_argv(start.folder, LAUNCH_SETTINGS[start.palette], start.model, start.effort)

    def _usable(self) -> None:
        """The person's own account is always its own: nothing to refuse (`AddedAccount` asks first)."""

    def _home(self) -> str:
        """The person's home, where the list and the checks run."""
        return str(self._env.app_dirs().home)                                # read at each call
