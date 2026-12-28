# Architecture

The app is a small Python backend and a page. The backend lists Claude Code's sessions, holds the selected one in a
terminal, reads what it changed and pushes one state to every open page; the page draws that state and sends back
what the person did. The backend listens on the loopback address only. The page runs in a browser window, or in the
app's own desktop window (`shell/`), which starts the backend as its child.

This document says how the code is put together: the layers and the way they depend, the adapters, the pushed state,
the command table, the page's modules, the desktop window, the seam of an optional layer, and the checks that hold the
structure in place. What the app does to sessions is in `docs/sessions.md`; how to run, check and build it is in
`docs/development.md`.

## The layers

The Python package `ade/` is split into layers. Imports point one way, from right to left:

    model  ←  adapters  ←  usecases  ←  api, cli

| layer | folder | what it holds |
|---|---|---|
| model | `ade/model/` | the rules and the data shapes: pure functions and frozen dataclasses. No I/O and no clock: every instant is an argument. What only Claude Code writes (its list's entries, its transcripts' lines, its trust refusal, its versions) is read in `ade/model/claude/`. |
| adapters | `ade/adapters/` | the only code that touches the outside world: `claude`, git, a pty, files, the clock, the environment, the browser, other processes. |
| usecases | `ade/usecases/` | what the app does, over the adapters: the poll of the list, the attach, the Diff tab, the tree, the settings, the record of its own sessions. `ade/usecases/commands/` is the command table. |
| api | `ade/api/` | the backend's HTTP and WebSocket endpoints (aiohttp): who may ask, the page's routes and sockets, the control route for other programs. |
| cli | `ade/cli/` | the client, `haides <command>`: it finds the running backend and sends it one command. Beside it the check of a coding CLI, which needs no backend. |

`api` and `cli` share the same rank and do not import each other. The page, `ade/web/`, is not a Python layer: it
reaches the backend only through HTTP and its sockets.

Four modules stand above the layers. Nothing inside a layer imports them:

- `ade/launcher.py` is the composition root, the one place that builds every object. Its `Adapters` holds every
  outside-world object, real or fake; `build` wires the use cases, the command table, the access state and the
  application over them.
- `ade/serving.py` is the life of what the launcher built: `serve` claims the runtime folder (one backend per person),
  binds 127.0.0.1, writes the control file, opens the window on a one-time code and serves until Ctrl+C, SIGTERM or a
  hang-up. When the backend ends it closes its ptys and removes its control file; it stops no session. The entry points
  ask it through the launcher (`run`, `serve`, `start`, `stop`).
- `ade/__main__.py` is the `haides` command (and `python -m ade`). With a command it runs the client; alone it starts
  the backend with its window, or asks a backend already running for a window. Its flags, read only as the first
  argument: `--no-window`, `--stop`, `--autostart on|off|status`, `--shell`, `--helper <name>`, which runs one of the
  app's helper processes, and `--check-cli <cli>`, which says what the app can do with a coding CLI (below).
- `ade/shell_mode.py` is `haides --shell`: the backend as the child of the desktop window. It reads the person's login
  shell once (so that `claude` is found as in a terminal), puts a window that goes through the parent in place of the
  browser, writes `ADDRESS <url>` lines on standard output and reads the parent's lines on standard input. The end of
  standard input ends it. A line `LOSING <n>` says how many sessions would lose something by its end, at each change of
  that number (`ade/usecases/closing.py`): the window asks before it closes while it is not 0. A line `APART <list>`
  says, whole and at each change, which sessions have a window of their own (an id, a title, perhaps a size), and
  `RAISE <id>` which of these comes to the front (an empty id: the main window); the parent answers `closed <id>` when
  one is gone.
  A line `NEED_YOU <n>` says how many sessions wait for the person, the number of the window's title, at each change and
  0 at the end (`ade/usecases/called.py`): the window's process puts it on the app's icon (`shell/badge.js`).

**A path has one form inside the app**, whatever form the system writes it in. `ade/model/path_form.py` holds the
written forms the rules know. `inner` turns a written path into the one form, names parted by `/`, once, where a
program, a transcript or a person gives it; `native` writes it back for what leaves the app. Every other rule takes a
path in the one form, with the system as its last argument, `host`; a text that names no one place (or missed its turn)
is not absolute there, so nothing is opened. Where merely looking a path up is an act (it may reach another machine, or
a device), `ade/model/hostile_path.py` refuses such a text before the disk is asked, and names the files that would run
if they were opened. The use cases ask `ViewHub.host`, which `ViewHub.use_host` names once, before anything is read;
left alone it is Linux, where a path's one form is the path as written and none is refused as text.

## The adapters: the seam to the outside world

`ade/adapters/` holds one module per outside thing. The launcher builds the ones the use cases need over the
process's environment (`launcher.adapters_over`), and a use case only ever receives them, which is what lets a test
give it fakes instead. Some of them:

| module | what it touches |
|---|---|
| `ade/adapters/claude/cli.py` | the `claude` executable: the list, a start, a resume, an attach line, stop, restart, delete, recent output, two checks of the installation |
| `ade/adapters/pty_bridge.py` | a pty running a command line: read, write, resize, close; the one module that writes to a pty |
| `ade/adapters/git_reader.py` | `git`, with a fixed list of read-only subcommands; no hook, nothing fetched, and no other repository than the folder's own; in a folder that is not the session's, none of the person's settings but those that say which files count as changed |
| `ade/adapters/git_place.py` | the disk, through the reader below: which repository a folder belongs to, and what of it is not known to be harmless; no git is run for it |
| `ade/adapters/fs_reader.py`, `ade/adapters/fs_watch.py` | listing and reading a checkout; its changes, as debounced events |
| `ade/adapters/claude/transcript_reader.py` | a session's transcript and its subagents' files, under Claude Code's config folder, read only; the newest transcripts, listed |
| `ade/adapters/claude/fork_source.py` | a fork's job file under Claude Code's config folder (`jobs/<short id>/state.json`), read only: the conversation it was copied from |
| `ade/adapters/source_port.py`, `ade/adapters/claude/source.py`, `ade/adapters/claude/conversations.py`, `ade/adapters/sources.py` | nothing by themselves: the port of a coding CLI (below), Claude Code behind it over its three modules above, and the one place the sources are built |
| `ade/adapters/descriptions.py`, `ade/adapters/cli_lines.py`, `ade/adapters/outlive.py` | the coding CLIs that a file describes (below): their files; where a program of theirs is, and its short lines, both in the host's own way; the start of a server that outlives the app |
| `ade/adapters/env.py` | the process environment: Claude Code's config folder, the app's own folders, the environment a pty is given |
| `ade/adapters/clock.py` | the instant and the timers |
| `ade/adapters/settings_store.py`, `ade/adapters/seen_store.py`, `ade/adapters/record_store.py`, `ade/adapters/diff_seen_store.py`, `ade/adapters/ready_store.py`, `ade/adapters/sources_store.py`, `ade/adapters/starts_store.py`, `ade/adapters/held_store.py` | the app's own files: settings, key map, layout, palettes; what the person has seen; the record of its own sessions, one file for each source; the Diff sums last seen; the «ready» marks kept across a start; the sources a person added; what the next start begins with; the sessions of a described CLI, one file for each source |
| `ade/adapters/lead_file.py`, `ade/adapters/own_command.py`, `ade/adapters/record_file.py`, `ade/adapters/callers.py`, `ade/adapters/boxed.py` | that a session led the others when the app ended; where `haides` is, and whether its name reaches it; a CLI's record of a session, read from where the last read ended; which CLI's session a call comes from; whether a command runs in a sandbox, out of which HAIDES is not reached |
| `ade/adapters/control_file.py`, `ade/adapters/log.py` | the control file outside callers read; the app's log |
| `ade/adapters/browser.py`, `ade/adapters/shell_window.py` | where a window is opened: a browser, or the desktop window through its parent |
| `ade/adapters/file_manager.py`, `ade/adapters/default_app.py` | the desktop's file manager (an item shown in its folder); the desktop's default program for a file (a folder, a special file, a program that is not text or a `.desktop` file is refused; the opener's answer is read within 2 s) |

Every adapter the launcher's `Adapters` holds has a fake in `tests/fakes/`: a class with the same public names and
signatures, and an `ADAPTER` attribute naming the class it stands for. `tests/test_contracts.py` checks each fake
against its adapter (a coroutine stays a coroutine), so a use case cannot tell the two apart. The fake app,
`tests/fakes/app.py`, runs the real backend and the real page over these fakes; it starts no session and runs no
`claude` (`docs/development.md` says how to run it).

**The halves of a host.** What a part of the app asks of the system it runs on (the start of another program, a
terminal, a signal, the owner of a connection, the app's folders, the desktop) is chosen in one place,
`ade/adapters/hosted.py`: one table, a row per part and a cell per host. The first host is the system the app is made
for; the table keeps a column for a second and a third. A cell says one of three things: the first host's half serves
there too; a half of that host's own, a module in a folder of its own under `ade/adapters/`, imported on that host
alone; or no half yet, and the part is refused by name («not available on this system: a terminal») with the error its
callers already say in words. The launcher, the client and the entry points take each part from this module, with the
first host's class as its contract, and never ask which host it is. A half is added by its module and its cell, and by
nothing else.

The parts for which the second host has a half of its own (`ade/adapters/macos/`), and what each half asks of its
system:

| The part | On the first host | On the second host |
|---|---|---|
| `env` | the XDG folders | one folder of the app's in the person's application support; a session's `PATH` ends with the two folders where Claude Code is installed there |
| `fs` | the disk | the same, and the disk's own spelling of a folder that was told in another case or with an accent written another way (`F_GETPATH`) |
| `git_program` | the `git` of the `PATH` | the same, but never the system's stand-in `/usr/bin/git`, which opens a window where Apple's developer tools are not installed: the tools' own git, where `xcode-select -p` says that they are |
| `peer` | the kernel's tables of connections, under `/proc` | the kernel's own list of connections; `lsof`, about that one connection, only when the list cannot be read |
| `backend_end` | a pidfd, and the process's line under `/proc` | a watch on the process's exit (a kqueue) that is there before the proofs, and the kernel's copy of its arguments |
| `autostart` | an entry in the desktop's autostart folder | a launch agent of the person's, read by the system at the next login; `launchctl` says whether the person switched it off |
| `browser`, `address_opener` | a window of its own of Google Chrome, else the person's browser (`xdg-open`) | the same by the system's `open`: Google Chrome, else Chromium, else the person's browser |
| `file_manager` | the file manager, over D-Bus | `open -R`, which shows an item in its folder and never opens it |
| `default_app` | `xdg-open`, after a look at what the file is | `open` for documents and media, `open -t` for any other text; a program, an alias, a file that leads to another place and every other kind are refused |
| `dialog` | a helper over GTK 4 | a helper whose script has `osascript` open the system's own panel; the folder is the script's argument, never a part of its text |
| `fonts` | `fc-list`, `fc-match` | the system's own library of text, asked in the app's process |

Every module of the app imports on every host: a call that only some systems' Python has (`fcntl`, `pwd`, `termios`)
stands in `ade/adapters/posix/`, imported inside the function that needs it.

### The port of a coding CLI

`ade/adapters/source_port.py` says what the app may ask of a coding CLI, whichever it is. A **source** is one CLI on
one account (`ade/model/source.py`): its id, its names, which are free text, and what it can do (`Capabilities`). What a
source does not declare is not offered: asking for it raises `NotOffered`, and the control that needs it is not drawn.
Every source says how the pane shows a session, in one of two words: `line`, a command that starts when the pane opens
and ends when it closes, or `held`, a terminal the source keeps open itself, which the pane connects to and leaves
running. A CLI that a file describes is `held`, or `line` when it lists its sessions itself (below).

- `SessionSource`: the sessions, the check of the installation, the lines that open, start and resume a session, the
  acts on one, the account. Its lines run with its own variables (`environment`): two accounts of one CLI may differ by
  the folder a variable names. The line that opens a session may have more, by whether that session runs
  (`open_environment`). A source may tell that its sessions changed (`on_change`); one that never does is read at
  each poll.
- `ConversationSource`: what a CLI's history says, where it can be read: whether a person wrote, how far it went, the
  paths touched, the pages published, the subagents, the past conversations, a fork's parent, and the folder all of it
  is kept in. A CLI without one says nothing of these: «not known», which is never read as «none».
- `AgentViewSource`: the line of a view the CLI draws itself.
- `AccountMaker`: how an account of one CLI becomes a source: one more in a folder of its own, for a CLI that keeps each
  account in one, or the CLI's usual account, for a CLI the app does not run on already.

A path in an answer (a row's folder, a file touched, a folder a conversation ran in) is in the one form a path has
inside the app (above), whichever way the CLI wrote it. The source turns it, told the system by what builds it
(`ade/adapters/sources.py`), so no use case reads a CLI's own spelling; `tests/contract/test_source_paths.py` holds
Claude Code's source to that.

`Sources` (`ade/usecases/sources.py`) holds the sources by id. A row's key names its source, so whatever is done to a
session goes to the CLI and the account it runs on: a start, a resume, a stop, a restart, a delete, the recent output,
the line the pane opens and the variables it runs with. A command asks what the source offers first
(`Capabilities.offers`), and one it does not offer is refused in words, with the CLI's name, before anything is asked of
the CLI (`Sources.offering`). The words that name a CLI (a card of the pane, the older program a session runs, a refused
name) take the name from its source. What a session said is read from its own source's history
(`ade/usecases/transcripts.py`): an answer is given back with the next question, so that only what was added since is
read. No use case knows a CLI but by this port, and a test holds it so. Claude Code in its current folder is the default
source, under the id `""`, and the only one until a person adds an account (below). Its check, its account and its login
speak in its own words (`ade/usecases/readiness.py`, `ade/usecases/account.py`), and a start offers its models and
efforts. A source may join and leave while the app runs (`Sources.add`, `Sources.remove`); a key of one that left names
nobody, and whatever is asked with it is refused in words (`SourceGone`).

Each source is read on its own (`ade/usecases/source_poll.py`): one lock, one series on the clock, one bound for a read
that is not answered (`READ_WITHIN_S`). `Sessions` puts the last result of each together (`ade/model/merge.py`) at every
publish and waits for none, so a CLI that is slow or broken costs its own rows and nothing of another's; the bar says
one problem, Claude Code's before any other's, and names any other source. A row that no read lists is gone only when
its own source was read whole: the waits, the questions seen, the «ready» marks, the Diff sums, the notifications and
the shells all ask that of the row's key (`model.source.stays`). Two accounts may hold one conversation, as when a
person copied a config folder: where conversations of several sources stand together each is named with its source's id
(`model.source.conversation_of`), and a pin, a shell or a bring of one never reaches the other.

Each source has a record of its own (`ade/usecases/record.py`) in a file of its own (`model.source.file_of`):
`record.json` for the default source, as every version wrote it, and `record-<source id>.json` for any other. A file that
cannot be read costs its own source alone, and a build that knows one source reads its own and never looks at the others.
Inside a record the row keys are the source's own; the app's are put on and taken off at its border, and nowhere else.
The places a person gave its rows by hand (`ade/model/order.py`) are kept the same way, in `order.json` and
`order-<source id>.json`: numbers of one scale, from which `Sessions` puts one list together. So are the sessions that
were started to have a Git worktree of their own (`ade/model/own_tree.py`), and those that were begun outside HAIDES
(`ade/model/begun.py`: their shell may not find the name `haides`), which `record.json` could not hold: a public
build of 0.1 sets a record with a key it does not know aside, whole.
Only that source's history can say that a conversation is gone, and a source that lists nothing from outside the app
(`Capabilities.elsewhere` not declared) lists only own sessions, whatever its record holds. The history is one
(`ade/usecases/history.py`): the hidden entries of every record, each under its conversation's name across the sources,
which says where a restore, a forget, a resume or a trust goes. At a first start the sessions outside, of every source,
are offered once and made own together (`ade/usecases/first_offer.py`); whether that offer stands is `first_offer.json`,
read before anything else is written in the data folder. The sources a person added are kept in `sources.json`
(`ade/adapters/sources_store.py`), a name and a folder each.

**One more account of Claude Code** is one more source (`ade/adapters/claude/added_account.py`), over a folder of its
own: every program it runs has `CLAUDE_CONFIG_DIR` set to that folder, and is given nothing of the environment that
says who is signed in or which service is asked: keys, tokens, profiles, providers, addresses (`Env.for_account`). The
first account's environment is the one the app was started with, unchanged. Before its first list the account asks
Claude Code which folder it reads (`claude auth status`); if that is not the account's own, both are said and nothing
of the account is used: no list, no act, no login (`ade/adapters/claude/account_folder.py`). The version is asked once
for all of them (`ade/adapters/claude/program.py`), and a Claude Code that is absent or too old is said once, by the
first account's check. `ClaudeAccounts` (`ade/adapters/sources.py`) is where such a source is built.

`Accounts` (`ade/usecases/accounts.py`) keeps their list. At the start each account in `sources.json` joins before any
record or list is read; one this start cannot use (no file describes its CLI any more, or its folder is the very one
the app runs on now) stays in the file and is said by `accounts`. `account-add` takes a name and a folder, and for
another CLI its name as well (below); what each may be, and the id its sessions are kept under, is
`ade/model/accounts.py`. The folder is made when it is not there, the file is written, and only then is anything run
for the account. `account-forget` writes the file, lets go of the selection and of the pane when they are the
account's, and takes the source away: its rows leave at once, and a read of it still under way publishes nothing.
`account-rename` writes the new name, and the id and the folder stay: the name is in the source's label alone.
`account-logout` runs the line that the source gives for it (`SessionSource.logout`, or `logout_line` in the pane
where the CLI asks something) and then asks the CLI who is signed in; nobody else may ask for either (`Kind.PERSON`).
Of a forgotten account its record and the marks of its rows stay on disk, under the id that the same folder gets back
when it is added again by the same name. Each added account is checked as the first one is (`Readiness`), and what is
wrong with it stands in the bar in the place of its list's own problem. `start`, `resumable`, `account` and
`account-login` take the account as `source`, a name or an id that `Sources.named` turns into the key of a source;
left out, it is the default account for a start, where the person chose one (`account-default`), else the first.

**The models of an account** are what `models` answers (`ade/usecases/model_lists.py`): for each the word that `start`
takes, the name a person reads and its own efforts, in the CLI's own order. Claude Code's are a closed list; another CLI
is asked for its own in the background, and the answer says that it still is: nobody waits. An account that cannot be
used now, as one nobody is signed in to, offers none and says why in the bar's words. Every answer bears a number. When
it would be another one by now, the account's entry of `sources` in the pushed tree has the next number, so that a page
asks again then and never by the clock. A start judges the words by the same list: Claude Code's in the command table's
own words, those of another CLI by what it has listed; before it has listed any, the CLI judges them itself.

**What New session begins with** in a folder is what `start-choice` answers (`ade/usecases/last_starts.py`): the
account, whether the person is to say it first, and the model and the effort. Before all else it is the default account,
where the person chose one; else the one of the person's last start in that repository; in one never used it is the one
of their last start anywhere, and they are to say it when a CLI has two accounts or when the list shows another one
alone (`ade/model/start_source.py`). Asked with no folder, as New session asks before one is chosen, it answers about
the likely account, and nobody is to say anything yet: the folder may have one of its own. Asked with an account
(`source`), it answers about that one and nobody is to say anything. One folder stands for a repository, with its
worktrees and every folder below (`ade/adapters/git_place.py`): it is looked for on the disk when somebody asks, with no
`git` run and never by the clock; one that is closed to git counts as none, and its folders are plain ones. The model
and the effort are those of the last start on that account, held against what it offers now: one that it offers no more
is `auto`, and the answer says which it was. All of it is kept in `starts.json` (`ade/adapters/starts_store.py`) once a
start of the person's has worked, never for a caller's; the first account's model and effort stay in the settings. With
one account nothing of this is read or written. The answer also says whether the folder is in a repository that has
files.

**A session in a worktree of its own** is asked for with its start (`Start.worktree`) and once more with each resume, for
it may not have edited yet: the wish goes by the conversation, and by the row until there is one. The CLI makes the
worktree. One that makes it at the first edit and lists the session there needs nothing else (Claude Code, by its own
setting for sessions in the background). One that makes it before its first word tells nobody where: `OwnTrees`
(`ade/usecases/own_tree.py`) reads git's list before and after such a start, one start at a time, and the one worktree
that is new is the session's; with none or with two the session keeps the folder it was started in, and the log says so.

**A session goes on with another account** by `Carrying` (`ade/usecases/carry.py`), one move at a time, for a source
that can (`Capabilities.carry`). Where the conversation stands and which line goes on with it are the source's own
(`SessionSource.carries`, `carry_line`): Claude Code's in its code, a described CLI's in the table `[carry]` of its file
(`ade/model/cli_carry.py`). The journal, `carry.json` (`ade/adapters/carry_file.py`), is written before the first step
and read before the first list is drawn. While a move lasts `Moves` (`ade/usecases/moves.py`), one for each record,
stamps the row that leaves (`Row.moving`), which refuses every act, and hides the one that comes; both change in one
step with nothing awaited, so that no list ever has two rows of the conversation or none. The one that comes is known by
the id its CLI printed, else by the name it was started with. No pane attaches a session that moves: each asks the move
itself (`Terminal.use_moving`), never the row in hand. One in a window of its own comes back first, and what goes on
stands in such a window again; the person's shells follow the row (`Shells.follow`, `TabShells.follow`). A failure at
any step goes through `TakingBack` (`ade/usecases/carry_back.py`), which also finishes the move of a last run; the parts
both use are `ade/usecases/carry_steps.py`. A conversation is alive once: the stop is asked for whatever the list says
and seen in two reads, and where nobody knows whether the line began a session the first one sleeps and the other is
looked for (`Kept.late`). `tests/usecases/test_carry_any_moment.py` ends the app at every moment of a move. A session
with no prompt since it came has an `Entry.origin`, and whatever would open it asks `Carrying.renews` first. What
another session still needs is not deleted: `ade/usecases/removal.py`. Where the conversation runs after a move is
looked at after every read (`ade/usecases/carry_follow.py`): the row follows it, but never to a text that lacks a line
the row has shown. Words typed and not sent are asked about first (`ade/usecases/unsent.py`). A line beside the session
that nobody has seen yet outlives the app in `lines.json` (`ade/usecases/kept_lines.py`, `ade/adapters/lines_file.py`).

`tests/contract/test_source_port.py` holds the port's lines to the frozen ones,
`tests/contract/test_claude_conversations.py` its history to what the use cases read, and
`tests/usecases/test_record_frozen.py` the default source's record to the bytes it had before there could be another.
`tests/fakes/source.py` is a source with no CLI behind it.

### A coding CLI that a file describes

A CLI that keeps its sessions in a server of its own and says its state in its terminal needs no code here: a file
says how it is started, asked and brought back. The app ships some (`ade/clis/`), a person adds others in `clis/` of
the config folder, and `ade/adapters/descriptions.py` reads both. `ade/model/cli_description.py` says what a file
holds: lists of arguments, never a shell's text, and a file that is wrong is refused by the name of the wrong key. No
code asks which CLI it has before it.

`HeldSource` (`ade/usecases/held_source.py`) is such a CLI on one account, as a source; the account's variables, its
program and its short lines are `ade/usecases/held_account.py`, its sign-in and sign-out
`ade/usecases/held_sign_ins.py`. The program is looked up on the PATH, and a short line started, as the host does
either (`ade/adapters/cli_lines.py`); a link found there is run as it is, for a version manager's program knows by the
name it is called with what to run. What it does with a session:

- **It opens it in a terminal the backend keeps** (`ade/usecases/held_view.py`), whether a page shows it or not:
  always read, its questions answered there and nowhere else, its state taken from what it says
  (`ade/model/terminal/`). A rest that comes after work is told once it has stood for half a second, and a sign-in once
  it has stood for three (`ade/model/held/stands.py`): some say «at rest» for an instant between two steps, or «sign in»
  while they do so by themselves as they start. What it says of how the session comes back counts from the program
  itself alone, for a command it runs has the terminal's token too. It is ended as a closed window ends one, by a
  hang-up and never by a signal.
- **The pane shows that terminal and lets go of it** (`ade/usecases/pane_held.py`). A terminal that is not open yet is
  opened before the pane takes its lock, since a server may take minutes to start. The page's `reset` says that the
  program is answered here (`held`): the widget's own answers are then silenced (`ade/web/js/terminal_replies.js`), or
  the program would read them as typed keys. It is sent the modes the program is in, and the program is made to draw. A
  program is told a size it may still have only once it has drawn a whole screen at another one, after two seconds at
  the latest; one that has not begun to draw since its start is told the page's size and no other, for a cleared page
  lacks nothing of it (`ade/usecases/redraw.py`, `ade/model/terminal/whole_screen.py`).
- **It sees to the CLI's server first** (`ade/usecases/held_server.py`): asked by the file's check line, and started
  where it does not run, in a unit of its own, so that it outlives the app (`ade/adapters/outlive.py`), with the
  person's own variables alone (`ade/model/clean_environment.py`). On Windows it is started only for a CLI that opens
  no session without it (`needed`). Where none runs the row says «ends with the window».
- **It learns what the CLI calls the session** in the one way the file names (`ade/usecases/held_ids.py`,
  `ade/model/held/ids.py`): an id of ours in the start line, a line the program signs in its terminal, or its own list,
  looked at until it agrees with the terminal (`ade/usecases/held_finder.py`). Codex does not always sign that line: not
  on Windows, not for an account in another folder, not with full access. Its file therefore names a file that Codex
  keeps of its sessions, below the account's folder, and a session is looked up there in the same way, by the name in
  its window's title. Only the end of it is read, 256 KiB at most (`ade/adapters/last_lines.py`), only while an id is
  wanted, and nothing is ever written there; what the program tells always wins. Codex writes a session down there
  once a model has found a name for it (0.179.0: about two seconds after the first words, later with a slow model): a
  title that is not there is looked for again with each word of the program, and while two terminals with the same title
  are both unknown, neither is given a session of that title, nor is the one that stays when the other closes. An id is
  never guessed: without one a person finds the session in the CLI's own view. The session picked there gets a row once
  its id is known, for it may be in the list already. One at work may tell it at the end of its turn only: until then
  there is no second row, and its terminal stays open. One that waits for the person has a row at once, and the two
  become one when the id is told.
- **It follows a person to another session in the same terminal**: a new one, an older one, a copy. Whatever it is
  called, the name of the one before goes first, if only for an instant (`ade/usecases/held_view.py`; Codex 0.179.0 in
  its window's title, `agy` 1.6.2 in its reports). From then on the row's id is no sign of what is shown. Once the
  program works there without a name a new one has begun, and the row has no id until that one is known: it must not
  open the conversation that its person has left.
- **It ends the work before it closes the terminal** (`ade/usecases/held_stop.py`), for a person who stops, hides or
  deletes a session: the CLI's server would go on with the turn. The keys the file names are pressed as a person presses
  them, and the turn is over once the program says so. Some leave the commands of such a turn running; the CLI's own
  command that ends them is then typed in a new terminal of the session. A session whose terminal is closed is opened
  first when its last word was that it worked or waited. What does not end within five seconds is told in words, its
  terminal stays open, a hide is taken back and a delete forgets nothing. Where no terminal can be opened on it, its
  folder or its program gone, a stop and a delete say so, and a hide takes the row out of the list all the same. A
  session at rest, or one that waits for a sign-in, is closed at once, with nothing typed.
- **It knows the models of its account** (`ade/usecases/held_models.py`): asked of the CLI by the file's line, the
  first time somebody wants to know them (`models`, above), and kept in memory. The answer is read as the file says
  (`ade/model/cli_models.py`), and a start that is given one of them never waits for it. The lines that only ask run one
  at a time, for a CLI may start a server of its own for each. One that has to be ended, after 20 seconds or because the
  app closes, takes along what it had started (`whole`, `ade/adapters/_process.py`): the one place where HAIDES ends a
  program that another one started. A line that acts, and every line of Claude Code, leaves alone what it started.
- **It knows what its end would cost** (`ade/model/held/closing.py`): of the sessions that nothing else keeps, those
  that work, wait for the person or hold words not sent, and those of which nobody can know. One that has not begun is
  not among them, for it is started anew; a start of Claude Code's that still runs in the pane is. They stand in the
  state's `closing`, absent while there are none, and the page's box names them.
- **It keeps what brings a session back** (`ade/model/held/entry.py`, `ade/usecases/held_kept.py`,
  `ade/adapters/held_store.py`): its folder, its id, the name from the person's first prompt, its last state and when;
  and, until it has begun or its CLI has told its id, what it was started with (`ade/model/held/first.py`,
  `ade/usecases/held_first.py`): prompt, model, effort, worktree. The file has them under `first`, beside `sessions`, so
  that an older build reads it as before.
  The row goes by an id of the app's own, the same across a restart. Nothing a CLI said in words is written, here or in
  the app's record: what it calls a session is known as long as the app runs. A session is in the list once its program
  has shown that it runs, and it stays there until a person takes it out; none is ever drawn asleep.

**A CLI that lists its sessions itself needs none of that.** When its file has the table `[sessions]`
(`ade/model/cli_sessions.py`), it is a source of another kind, `ListedSource` (`ade/usecases/listed_source.py`), which
does what the default source does: `line` and `listed`, with the sessions that were started elsewhere. One line prints
every session as JSON and is run at each read; the file says under which key each thing stands and what the CLI's words
for a state mean in ours. An entry that cannot be read is told beside the others, and an answer that holds no list is a
list that failed, never an empty one. The pane runs the line that shows a session, and what a program says in its
terminal is not read. What there is a line for is offered: a start, a stop, a delete, the last output, the CLI's own
view of all. The first prompt of a start is kept out of the log wherever the file's line has it (`CommandLine.prompts`).
The account's variables, its sign-in and its models are asked as for the other kind.

**It is in the app only once a person has added an account of it**, never because it is on the computer. `Held`
(`ade/usecases/held.py`) reads the files when somebody asks what can be added (`accounts`), when an account is added,
and at a start only when `sources.json` holds an account of such a CLI. With none there, no file is read, no program
looked for and nothing run. `HeldAccounts` (`ade/usecases/held_accounts.py`) makes the source, of the kind its file
asks for: for the CLI's usual account, or for one in a folder of its own where the file names the variable for it. The
launcher gives `Held` what it needs of the system (`ade/usecases/held_build.py`), has it open again, at the start, the
terminals that a person needs at once, and ends them all with the app. A start goes to `ade/usecases/start_held.py`
when its source is `held`: it takes no pane, and a caller's is counted under the one cap. Forgetting the account hangs
its terminals up and leaves alone what the CLI's server runs; where only a terminal keeps a session, it is refused
while that session is at work.

The terminals of all of them are one set (`ade/usecases/held_views.py`). `ade/model/held/rule.py` says which are
closed by the app: more than eight, at rest for half an hour, and only where nothing is lost: never one that works,
waits, is shown, holds words not sent, or could not be opened again. At a start the one shown last and those that
worked or waited are opened again, two at a time. Two views of one CLI in one folder never start at the same moment,
since some open one file for all their windows there: the next waits for the first word of the one before it, a second
at most. A session is opened again once the program in its last terminal has ended, however long after the window that
is; after ten seconds the pane says so in words. `tests/programs/made_up_cli.py` is a CLI of this kind for the tests, a
program that runs.

**Whoever makes a CLI can try it without us.** `docs/your-cli.md` is for them: what a CLI does, what a person gets for
it, and each key of the file. `haides --check-cli <cli>` (`ade/cli/check_cli.py`) then runs it as the app does and says
line by line what works, what was seen, and what would change a «no». It needs no running app and keeps nothing: the
check is a source of its own over the real terminal, with a log and a store that write nothing
(`ade/usecases/check_bench.py`), and each terminal is listened to on its way (`ade/usecases/overheard.py`). For most it
is a `HeldSource` (`ade/usecases/check_cli.py`). For a CLI that lists its sessions it is a `ListedSource`
(`ade/usecases/check_listed.py`): one session is started by the CLI's line, followed in the list alone and deleted, and
no other is touched. The rules are pure, in `ade/model/cli_check/`: what was heard (`heard.py`), when there is no more
to wait for (`rest.py`), what is then said (`findings.py`, `listed.py`), and a right example of every key, for a file
that is refused (`examples.py`). A model is asked nothing unless a prompt is given, and the CLI's server is started
where none runs, and never stopped. It is served from source and by the packaged backend, whose shells have `haides` on
their PATH.

## The pushed state

The page draws; the backend decides. Everything the page draws comes from one typed tree, `State` in
`ade/model/state.py`: the rows of the list and the problem of a list that could not be read, the view (what is
selected, which tab, the open file, the regions shown, their widths), the pane's terminal, who is driving, the
settings and the key map, the panels' contents (the Diff tab, the Files tree, the artifacts, the subagent strip), the
filter's results and the shell's drawer. Every word, mark and colour choice is already made in it; the few choices
the page makes itself, such as what a narrow window leaves out, are said in the module that makes them. The shapes of
the panels, and of what the read commands answer, are in `ade/model/panels_state.py`. The empty tree is
`tests/fixtures/state-empty.json`.

What a CLI does not offer is not drawn, and most of it shows by itself: a row's `actions` hold the acts its source
offers (`with_source`), a card has a control only where it can work, a start's list of models or efforts may be empty.
For what the page draws by an ability alone (the account, the agent view, the pages of a session, what a forget says)
the tree says what each source offers, `sources` (`ade/model/source_state.py`), which `ade/web/js/sources.js` reads; the
rows and the history's entries of another source than the default one say whose they are. One source alone is there as
well as several. Each says its CLI's command and the account's name, and the first of each CLI says that CLI's name and
its sign for all of them. An account that nobody is signed in to, or whose program is not found, says so in one word
(`lacks`), for as long as the verdict of its check stands, unless its person uses it with nobody signed in
(`AddedSource.unsigned`); a session of it that stopped and says no more than that is told
to need a sign-in.

One `ViewHub` (`ade/usecases/view.py`) holds the tree for the backend's life. It owns the view and who is driving
itself; every other part is put by the use case that owns it, with `hub.put(part, value)`, `part` one of
`usecases.view.PARTS` (the rows by `Sessions`, the pane by `Terminal`, the settings and keys by `SettingsService`, the
Diff tab by `Changes`, the Files tree by `Tree`, and so on). The tree is never changed in place: a change builds a new
one and pushes it whole to every open page; a change that draws nothing new pushes nothing.

`Sessions` follows a selection in two groups side by side, each under its own lock: worktrees then the Files tree, and
transcripts then changes. `usecases.pending.Pending` puts `panels.pending`, the names of the panels still being read
for the selected row (`model.pending.NAMES`); a name leaves when its follower returns or raises, and a counter moved
by each new pick and each let-go keeps an older follow from ending a newer pick's names. The page's
`ade/web/js/loading.js` draws the one sign, painted 300 ms after it enters by a CSS delay (`ade/web/loading.css`),
never a timer. The rows' first counts run starts once at the end of `Sessions.start()`, in a task of its own; the
ticker follows ten seconds later.

The page's endpoints all sit under a secret path, `/<secret>/` (`ade/api/server.py`):

- the page itself, its style sheets, its modules and the terminal widget;
- `POST command` with `{name, args}`, answered by the command table; the answer's header `X-Answered-At` is the number of
  the state it was given at;
- the `state` socket: the backend sends `{type: "state", state, n}` at once and at every change, `n` the state's number;
  the page sends nothing. An answer and the state that shows what the command did come by these two ways, either of them
  first: the number tells the page when it has drawn it, and until then its keys act on nothing that is still there from
  before (`js/api.isDrawn`, `js/pane_keys.awaits`, `js/panels.chosen`);
- the `term` socket (`ade/api/term_socket.py`): the pane's pty bytes, both ways, in binary frames; the page's text
  frames carry its size, three reports (a key or a button pressed, whether a window is visible, whether the terminal
  is on screen) and acknowledgements; the backend's carry the owner, the size and a numbered `reset` at every new or
  closed pty. A page's bytes are dropped until it has acknowledged the pty's number, and that `reset` and the state
  come by two ways, either of them first: so the state shows a session's terminal, its loader gone, only once the page
  that types has acknowledged it (`usecases/pane_pty`);
- the `shell` socket (`ade/api/shell_socket.py`): the same for the shell's drawer, one socket per place of the drawer
  (a session runs at most two shells side by side); `?slot=1` in its address names the second place, any other value
  is refused before the handshake;
- the `shell-tab` socket (the same module): the same frames for the Shell tab's one widget, whose shell is the tab's
  own (one a session); any `slot=` in its address is refused before the handshake.

The browser is opened on a one-time code that works once, within 10 s, and redirects to the secret path; the secret
is never on a command line. `POST /control` (`ade/api/control.py`) is the one route outside the secret path: other
programs reach it with the token of the control file.
Another account's connection is refused before any of this: `docs/security.md` says what is guarded, and what not.

**A session in a window of its own.** A session is shown in one place at a time: the main window's pane, or a window
that shows it alone. `ade/usecases/apart.py` moves it, under one lock: it lets go of the session where it was, waits
for that close, and only then attaches it in the other place; the main pane asks it before it attaches anything. Each
such session has a `Terminal` of its own over a view of its own (`ade/usecases/apart_hub.py`), so the main window's
selection is never moved. Every window is pushed the same tree; `apart` lists the sessions that are out, each with its
pane and whether its window has the keyboard. The main pane then has a card of kind `apart`. The own window's page is
the same page at the address with `?apart=<id>`, and says so with `?of=<id>` on the command route and on the `term`
socket: the backend refuses it any session but its own, and any command but the few of `ade/model/apart.py`, so
nothing typed, dropped or pasted there reaches another session. What is on the screen of any window counts as read.
The session comes back when it is asked for, 10 s after its page's last socket went, at once when its window is gone
without a person's word (its page could not be shown), and when it stops, is hidden or is forgotten. A person who
closes the window hides the session: the shell says `hide` and its id on the link, and `Apart.put_away` takes it out
of the list as the command `hide` does, with no attach of the main pane in between.

**One session leads the others.** `ade/usecases/lead.py` holds which one, since when, and the id that ties the
session's own calls to it; who has the control, and what refuses and ends it, is `ade/model/control.py`;
`ade/usecases/lead_takes.py` when a session takes it by itself, `ade/usecases/lead_over.py` what the one before reads
and what goes on without it, in the words of `ade/model/lead_end.py`; `ade/usecases/order_desk.py` its orders, one desk
for each leading; `ade/usecases/lead_asks.py` what the person is asked, `ade/usecases/lead_waits.py` the page's word for
each reason why an order waits, `ade/usecases/lead_line.py` whether the lead has heard a line;
`ade/usecases/wanted_start.py` stops a start on its way once the leading is over; `ade/usecases/broken_turns.py` knows
the turns that a stop or a move broke off; `ade/usecases/lead_gate.py` what stands between the lead's commands and their
handlers; `ade/usecases/stopped.py` whom the person stopped, so that none is woken without asking them; the rules are
pure, in `ade/model/orders.py`. An order is typed by `ade/usecases/typing_rule.py`, the one place that types a line of
the app's, into the terminal the app keeps, or, for Claude Code, into an attach that nobody sees
(`ade/usecases/unseen.py`). That a turn is over, and its last words, come from the CLI's own record, behind `turns` of
the source's port (`ade/adapters/claude/turns.py`, `ade/adapters/held_turns.py`), read from where the last look ended
(`ade/adapters/record_file.py`). The desk looks after a read of the rows, in a task of its own, and only while an order
is out or a line is owed; an answered session is looked at when its row changes, or every 30 seconds, because its answer
may go on. With no lead nothing of it runs. `lead` in the pushed tree is None, or who leads, how many orders it gave,
the last order of each session and its state, and what the person is asked; `can` of each source says whether its CLI
can lead (`leads`) and be given work (`told`). `lead.json` remembers that a leading was on, for one line at the next
start, `lead-any.json` that «any, one at a time» was pressed in Settings, and `stopped.json` which sessions a person
stopped (`ade/adapters/lead_file.py`). In the page `js/lead.js` is the sign and its menu, `js/lead_first.js` what that
menu says while nobody may lead, `js/lead_words.js` every word about it, `js/lead_sign.js` its drawing,
`js/settings_control.js` the setting's group; who has an order out is `ade/model/led.py`, for the filter.

## The command table

Every action that changes the shared view, a setting, a file of the app or a session is a named command of one table,
`Table` in `ade/usecases/commands/table.py`. The page sends `{name, args}` through `js/api.sendCommand`; another
program runs `haides <command> [arguments]`, which posts it to `/control`. Both end in `Table.call(name, args,
caller)` and get `{ok, result}` or `{ok: false, error}`, so the two ways in cannot drift apart.

The commands are entered by eight families, one module each under `ade/usecases/commands/`: `see` (reads: the state,
the table, a diff, a file, the artifacts, the history), `arrange` (the view, the settings, `pin`: a session kept at
the top of the list, and `move`: a session put elsewhere in it by hand; that one stands in `arrange_move`, entered by
`arrange`, and so are `group`, `ungroup`, `group-set` and `group-move`, sessions put together in the list, from
`arrange_groups`), `run` (start, stop, restart, delete, hide, `hide-all`, restore, adopt, forget, `forget-all`, a
folder's past conversations: `resumable`, `resume`, and Claude Code's agent view in the pane: `agent-view`, and its
row's removal: `agent-view-close`), `new_session` (what a session can start with: `models`, and what it begins with in
a folder: `start-choice`), `lead` (which session leads the others: `lead-on`, `lead-off`, `lead-yes`, `lead-no`, `lead-words`; what that one
runs: `lead`, `tell`, `read`), `person` (what only the person in the window may do), `account` (how Claude Code is
signed in; the accounts a person adds beside that one) and `filepane` (what the file pane adds to `open-file` and
`file`: a line's reference for the session's input, a file with two views as the pieces the pane draws, which of the
two each kind is shown in, and a picture). Two of `person`, `out` and `back`, show a session in a window of its own
and in the main one again; what they and a click in such a window do stands in `windows`. `haides commands` prints the
whole table.

A command is a `Spec` (`ade/model/command.py`): its name, its kind, its arguments with their types, one line of help,
and whether it changes the shared view. The kind decides who may call it:

- `open`: any caller;
- `lead`: only the session that leads the others, or takes that with the command where any may;
- `person`: refused at the control route.

`ade/model/may.py` holds the rule by who calls: the window, a terminal of the person's own, the lead, any other
session. A caller is a session as soon as the variable of any CLI's id is in its call (`ade/adapters/callers.py`); and
so is one that a session started (`ade/usecases/who_calls.py`). Such a one looks and shows, and the lead does what a
person does and can undo (`LISTS`, `TOUCHES`).

Before the handler runs, `Table.call` checks the arguments, refuses what this caller may not call, and refuses to an
outside caller a command that changes the view during the quiet period after the person's last key. Every outside
command is logged with its caller, kind and outcome (never its arguments); one that ran is named in the window until
the person's next key. A handler's exception becomes `{ok: false, error}` with its own text.

To add a command:

1. Write its `Spec` in the `SPECS` of the family it belongs to, its handler in that family's `register(table,
   deps)`, and its name in the family's `STAGE` mapping, which names an entry for every command. The handler works
   with what `Deps` gives it (the use cases, built once by the launcher). A name, once entered, is never changed.
2. Add the name to `tests/usecases/test_command_names.py`, which lists every command by family and kind and checks
   each entry's form.
3. A page module that sends it passes the name as a string literal: the guard refuses any other name (the key map's
   module, `js/keys`, is the one exception, since its names come from a key map the backend has checked).
4. Run `tools/freeze_contracts.py`: the contracts lock, `tests/contracts.lock`, holds every command with its kind and
   arguments (see «Where the structure is enforced»).

## The page

The page is plain ES modules in `ade/web/js/`, served by the backend: no framework, no bundler, no build step. The
terminal widget (xterm.js and two of its addons) is vendored in `ade/web/vendor/`, with its record of provenance and
checksums.

- `ade/web/index.html` holds the regions and nothing in them; each region is filled by one module.
- `js/main` mounts every module in its region, opens the state socket and hands each pushed state to every module's
  `render`. It also holds the page's one dynamic import, for an optional layer's modules.
- `js/store` keeps the last pushed state as it arrived; modules read it and subscribe to it.
- `js/sources` says what the coding CLI behind a row, or behind a start, offers and what it is called: a module that
  draws something only one kind of CLI has asks it first, and draws nothing where the answer is no. An account has one
  name everywhere (`whose`), and a session carries the sign of its CLI (`signed`) or its number (`marked`), as the
  setting `sessions` says. `js/row_marks` puts it on the row, at the left of its two lines; the row's pin stands
  before the dot. `js/whose` writes the name once more for the session in front, in the line over it, in the room the
  tabs leave; `js/name_above` has the name of a session alone, and the double press that renames it there or on that
  line; `js/change_account` makes that name a control where another account can go on with the session, and draws the
  menu of accounts under it.
- `js/api` is the one module that talks to the backend: `fetch` and `WebSocket` appear there and nowhere else.
- `js/own_window` says whose page this is, by the address: the main window's, or that of one session in a window of
  its own; there it names that session in every command. `js/apart` is that page: the session's line, the way back,
  the terminal, nothing else, over the pushed state made its own at the one place where it enters the store, with no
  event, since notices, sounds and the count come from the main window's page alone. `js/apart_out` is the main
  window's half: the card of a session that is out, and the two commands. `js/row_apart` is its row: the sign in the
  dot's place (`js/row_marks` has those marks in one order), the press with Ctrl or Cmd, the menu's entry.
  `js/row_drag_out` has a row once the pointer has carried it out of the bar: the small window under it and the
  release, which on X11, over another window of the app, is told by the end of the pointer's capture alone.
  `js/apart_name` has the way back by the name, a native drag from one window onto the other, in a kind of the app's
  own.
- `js/keys` maps a chord of the pushed key map to a command, or to an action of the page. The main key and the chords a
  system keeps for itself are data beside the map (`ade/model/keymap_hosts.py`); nothing acts on a key's release alone.
- `js/host` reads the system the state names (`host`, absent on Linux) and writes a path as its programs do, for what
  leaves the page: the clipboard and the desktop's folder dialog.
- `js/terminal`, `js/shell` and `js/shell_tab` hold the terminal widgets: the pane's, one for each shell of the drawer
  (two at most, side by side), and the Shell tab's; `js/shell_widget` makes a shell's widget, its socket, its tail and
  its paste for both; `js/shell_pair` draws the drawer's head, its «+» and each shell's «✕». `js/gpu` gives every
  widget its renderer (the GPU's when the browser gives WebGL2, else xterm's own), counts its columns again on a screen
  of another scale, where a cell has another size, and draws a new grid in the task that made it, so that no frame shows
  the terminal empty. `js/term_console` tells it to follow a new grid as the console does that stands between the
  program and the page on Windows: the cursor's line wrapped again, blank rows below. On the other two the widget stays
  as xterm makes it: their shells draw their prompt again by themselves. A shell shown again is written from its tail,
  each part on the grid it was drawn on (`js/term_replay`; the backend keeps the parts, `usecases/shell_tail`), since a
  program names places by the grid it has.
- `js/clipboard` gives every widget copy on select and paste on a right press: a selection the pointer made is written
  to the clipboard when the button is released, and a right press pastes the clipboard through the widget's own
  Ctrl+V path (the shell's cleaning included). Where the program asked for mouse reports (vim, htop, tmux), a plain
  press or drag is the program's: a selection is then made with Shift held, and Shift with a right press pastes. A
  refused clipboard is said on the message line. Run from source in Chrome, the browser asks for its permission at
  the first paste.
- `js/context_menu` keeps the browser's own menu from the page, but over an editable field; in a browser this also
  takes «copy» from the diff and the file pane, where a selection is copied with Ctrl+C. The desktop window builds no
  menu.
- One module per region or panel: the session list (`js/sessions`, its head in `js/sessions_head`, its problem in
  `js/problem_line`, its rows' menu in `js/sessions_menu`, drawn by `js/popup_menu` as the Files rows' is; a session's
  facts at a rest of the pointer, there and in the switcher, are said by `js/row_facts`, a pure function, and drawn by
  `js/row_box`), the line over the pane (`js/topline`; at its right end the help control, `js/help_control`, and the
  fold), the window's top bar (`js/topbar`: the HAIDES mark, `js/mark`, and the name; in the session alone its marks,
  help and the way back; the person's icon, `js/account_menu`, last, and the box under it, `js/account_box`: every
  account of every CLI in `js/accounts_list`, one account's own view in `js/accounts_menu`, what can be done about it in
  `js/account_acts`, which Settings shows too: the one place for the CLIs and their accounts, while one account's
  sessions are left out of the list by the row of signs, `js/cli_row`, drawn by `js/cli_signs`, which the history has
  too, one sign for each CLI and one for all those that nobody drew a sign for, `js/cli_units`, those not in the app
  faint, `js/cli_away`; the same signs head the list when it stands by CLI, as groups the backend makes,
  `ade/model/by_cli.py` and `ade/usecases/by_cli.py`, with what is their own in `js/heading`; the frame's state,
  `js/window_frame`; the room the notice keeps; in the app's own frame the bar moves the window; the window's title,
  `js/title`, counts who needs you; `js/window_look` tells the shell the colours, the bar's height and where the empty
  pane's mark is), the quick commands (`js/keymenu`, their entries `js/menu_entries`; opened and closed by
  `js/quick_bar`; the arrow in the window's corner that does so for the pointer is `js/quick_arrow`), the line after a
  hide (`js/hidden_said`), the notice at the top of the window while it is in front (`js/notice`, handed its events by
  `js/notify`; its soft tap is built live by `js/notice_sound` from the numbers in `js/pop_recipe`), the one movement by
  which whatever is said comes and goes (`js/message_moves`: in from the window's edge it stands at and back, as the
  quick commands; what stands at no edge fades; gone for the page at once, a picture of it moves), the Diff tab
  (`js/diff`), the Shell tab (`js/shell_tab`, its widget `js/shell_widget`'s), the thin thumbs over every region that
  scrolls but the left bar's two lists (`js/scroll_bars`, one layer under `body`), the Files tree (`js/files`; its rows'
  menu is `js/files_menu`, drawn by the menu at a point, `js/popup_menu`), the pages a session published
  (`js/artifacts`: a word on the line over it, drawn while its source offers `pages` and there is one, and the same
  menu), the subagent strip, the file pane (its lines' numbers, pressed, are `js/line_ref`; a file dropped on the
  terminal is `js/drop_file`, and both put their text in the session's input through `js/input_text`; which kinds of
  file have two views, and which comes first, is one table, `ade/model/file_views.py`, each kind with a setting of its
  own; `js/file_views` is the one act that goes from one view to the other, by the head's icon, a right press or the
  key; a Markdown file formatted is `js/markdown`, and `js/file_place` keeps the place; a picture is `js/picture`), the
  history, settings, help and About panels (`js/panel_about`); New session (below); the start card (`js/card_empty`, in the card of
  nothing selected), under whose picture the pointer and the presses are `js/start_hands`'s, and whose mark turns into
  the hound and back on a canvas over it (`js/start_mark`; what is drawn, `js/pixel_art` and `js/start_dog`, and how it
  moves, `js/pixel_play`, are pure; at rest one timer waits and no frame is asked for); the box to choose a session
  while the list is not shown (`js/switcher`, its entries in the list's words from `js/row_words`, the ground of the
  marked one from `js/switch_look`; `js/layout`'s `listShown` says when; in the window's middle, or in the door of the
  start picture's gate, which `start_scene.js` tells as `--door`; the pane's card is hidden, in its place, while the box
  is open); the same box asks before a closing window ends work (`js/closing`); the agent view's row, first in the list
  (`js/view_row`).
- Every sign of the page is of one family, drawn in one of two styles (the setting `style`, on the page `data-style` of
  the root) and asked for at three doors: `js/look` (`icon` by its name, `kindIcon` for a file's kind), `js/cli_sign`
  for a coding CLI's, `js/lead_sign` for Cerberus, the sign of the session that leads the others. All of them go
  through `js/cells`, which draws every sign anew when the style changes, in the box it had. `retro` is tables of
  cells: `js/signs_list`, `js/signs_window` and `js/signs_files`, gathered by `js/signs`, and `js/cerberus_cells`; one
  drawing for each size the look has, so that a cell is always whole pixels of the screen, and under the pointer the
  next larger drawing, never a stretched one. `minimal` is thin lines: `js/line_signs` (most of them Lucide's, whose
  licence stands whole at the top of that module, the others the app's own) and `js/cerberus_lines`, laid on whole
  pixels by `js/lines`, one weight for the whole window. A coding CLI's sign is data, a path in its description, pushed
  as that line and as the cells counted from it (`model/cli_cells`), and never a maker's logo. The HAIDES mark
  (`js/mark`) and the dots of state are the same in both.
  `tests/e2e/test_every_sign.py` opens every place of the window and names a sign that comes from anywhere else, or
  that does not change with the style.
- An icon beside words stands on the middle of their capitals in any font, by `js/head_caps`: a figure measured on
  each of the lines that stand still (the bar's heads, the line over the session, the quick commands), and one on the
  root, from the font alone, for the panels, the menus and the lens (`style.css`). The sheets use it as a place in the
  layout (`top`), never as a `translate`: the browser then stands a sign on whole pixels of the screen, and its edges
  are sharp in every system.
- `js/line_stop` has where ↑ and ↓ stop in the list, and `js/settings_picture` the small picture of the list in Settings.
- New session is one box: `js/panel_new` opens and closes it and starts, `js/new_box` has its elements and the room an
  open list may take, `js/new_values` draws the values and holds the keys on them and in their lists, `js/new_keys` goes
  from one stop to the next, `js/new_said` is the one line under the box. Each value is given by its owner: the folder by
  `js/new_folder` (its field, `js/folder_complete`, its rows, `js/folder_list`, Tab's walk, `js/folder_walk`), the
  account and where it edits by `js/panel_with`, the model and the effort by `js/panel_choice`. The known folders come
  from the backend, ordered by their latest start (`model.session.known_folders`). `js/panel_tail` is the line «or
  resume one» and what it opens: the past conversations (`js/panel_resume`), whose rows are the history's
  (`js/history_row`), the sessions elsewhere (`js/panel_elsewhere`), the agent view (`js/panel_agents`). A prompt typed
  and not sent is kept by `js/prompt_kept`; one more account is asked for by `js/new_added`.
- `js/keys_here` says where the keys go (the terminal, the drawer's shell, a panel, the list) from the page's own
  focus: the quick commands' menus follow it, and the quiet look lights one line in the accent where the keys are
  (`accent.css`). It also gives them back: a panel closed by its own Esc or button returns them to where they were as
  it opened.
- `js/key_lands` hears every key first and holds four rules: a ↵ or a space acts where it went down and nowhere else,
  though the focus moved meanwhile; a key that is held down is one press, but where it types and for what the key map
  moves or zooms by it; what is typed on when its field went away by itself goes nowhere until the hands rest; and a key
  of a letter that is still being composed reaches no module of the page.
- `js/press_beside` holds one more for the mouse: a press that means nothing takes the keys from nobody. On the margin
  round a terminal's text it is a press on that terminal, and on the frame of New session's prompt one on the prompt.
  Anywhere else the place itself says it, by its pointer and by what can be selected, carried or focused there: a part
  of the window made later needs no word in a list.
- `js/pane_keys` keeps the pane's keys while a loader («Attaching…», «Waking it…», «Bringing it here…») stands over the
  terminal, and the terminal has them once the loader goes, for the session the person opened or started and for the one
  that had them when its own loader came; a press, a key or a panel meanwhile ends that. Any other card, and another
  session's loader, gives them to the list.
- `js/type_ahead` is the field that has the keys meanwhile, in the pane's card, seen only once something stands in it.
  What is typed there, and between the press on a row and the answer, goes into the session's input in the same turn as
  its terminal gets the keys (`js/terminal`'s `typeAhead`), before any later key and as characters, not as a paste. ↵ is
  never kept, and the message line says so. Where the words could answer a question nobody has read, they are dropped
  whole, with what the hands still type, and that is said: a row in orange, one that has never had a turn or for which
  its CLI's own list of sessions would open (`unbegun`, `model/session.typed_blind`), a pane that is no session's. The
  loader over a session whose terminal the backend keeps open stays until its program's first screen stands
  (`usecases/first_screen`): there is something to read on three rows of it, or on fewer and no other row has come for
  two seconds; fifteen seconds from the program's start at the most. What reaches a program among the answers to its
  first questions, over a first picture that is still empty, or beside a row of tabs with no input below it yet, it
  throws away. A program that has run for longer than that has its input: its first text is enough.
- A key is drawn as the person's system draws it, by `js/chord_shown`: in words with a plus between, or in the second
  host's signs and in the order of its menus. Which keys there are is the key map's alone (`ade/model/keymap.py`, with
  what differs between the hosts in `ade/model/keymap_hosts.py`).
- What a screen reader is given (a role, a name, a state, a place in a list) is written by the module that draws the
  part, through `js/aria` alone: each value only when it changed, since a push draws everything again and a name written
  again is read again. The focus stays on the element that holds the keys, which names the entry they are on
  (`aria-activedescendant`). What is said of a session is one rule, `js/row_said` (its name, its state, its account when
  there are several, its folder), for the list, the switcher, the filter and the history; `js/aloud` makes a drawn sign
  into words (`4m`, `+12,-3`); `js/sessions_said` is the session list's own: a list of choices, and a grid while its
  rows hold controls.
- What a screen reader is told with no key moved is one line of the page, `#told`, written by `js/told` alone: one
  message at a time, the drawn words made to be heard. The module where a thing happens tells it (a row's new place, the
  notice of another session, the message line, a press that waits for its second, what a panel answers);
  `js/told_pushes` tells what a push changes by itself (how many sessions the filter shows, a read that ended, what
  became of the pane, a list that could not be read). What a key press shows anyway is not told.
- `js/bar_split` shares the left bar's height between its two sections, by what each one's content needs, and draws
  the divider that moves room between them: the page's own layout, like a scroll, with no command and nothing
  kept beyond the page's life.
- `js/shell_bridge` is the one module that knows a host window may be there: in the desktop window it reaches the
  bridge (below); in a browser it answers that there is none.
- `js/reveal` is the one way to the file manager, for the Files rows, the terminal's text and a file's links: the
  backend's command, and where the backend answers with the path the window that shows it (below).

### To add a view of a file

One row of `ade/model/file_views.py` names a view: its kind, the names that take it, its first view, who makes its pieces,
who draws them. Nothing else in the app does. A made-up one, whole, each line with the file it goes into (an import with
the others, the row as the table's last, any other line at the end):

```
ade/model/views/loud.py    from ade.model.views.shape import Made, Source
ade/model/views/loud.py    def make(source: Source) -> Made:
ade/model/views/loud.py        return Made(data={"words": source.text.upper()})
ade/model/file_views.py    from ade.model.views import loud
ade/model/file_views.py        "log": TwoViews(_ends("log"), TEXT, loud.make, "loud"),
ade/web/js/view_loud.js    export function draw(el, answer) {
ade/web/js/view_loud.js      el.append(answer.result.data.words);
ade/web/js/view_loud.js    }
ade/web/js/drawers.js      import * as loud from "./view_loud.js";
ade/web/js/drawers.js      DRAWERS.loud = loud;
```

A maker is given the file's text and its path (`model/views/shape.py`) and answers plain values, or why it cannot. A
drawer is given those values, the palette as the sheets' variables, and what `js/drawers.js` says of the pane. Neither
sees the sessions, the settings, the disk or the network; nothing of a file is ever put in the page as HTML, and what must
be drawn as HTML stands in a frame with an empty `sandbox` whose policy loads nothing (`js/view_webpage.js`). The switch,
the key, the menus, the setting and the kept place come with the row.

Style sheets sit directly in `ade/web/`: `style.css` holds the variables and the shared classes, then one sheet per
region. `accent.css`, linked last, holds every rule that paints the accent; `js/breath` keeps every working mark's
breath in one phase. Colours are variables: `style.css` gives each a first value, and `js/theme` sets them from
the pushed settings, where the backend has computed the palette.

What takes a press answers the pointer: a word alone on the ground in `--touch`, which is
`--accent-word` (`model/palette`: the accent where it reads as a word, else the least step toward the
text that does); an icon in the accent; a panel's or the Diff's line on the
raised ground (`accent.css`, `panel.css`). `tests/unit/test_sheets_hover.py` refuses a rule that gives a hand and none
for the pointer, and `tests/e2e/test_words_hover.py` puts the pointer on everything the page shows.

The row under the pointer in the left bar's two lists stands on a band in `--row-hover`, the accent mixed into the
ground at 8%, set on `#bar` in `accent.css`. The row paints its own ground and a spread of the same tone cut to its
height (`clip-path`), which the bar ends at its edges; in a peek the lists' scrollers reach the peek's edges, their
content where it was (`peek.css`). No script and no added element. The Sessions head builds two arrows, the chevron
that hides the bar and the arrow that keeps a peeked list, and the sheets draw one at a time (`bar.css`, `peek.css`);
both send the `wing` command.

## The desktop window

`shell/` is the app's own window: an Electron program in CommonJS, with `electron-updater` its one runtime
dependency (`shell/package.json`). It starts the backend, shows the page, and gives the page a bridge to the
desktop: Electron's folder dialog, the update of the app and the window's own frame.

- `shell/main.js` is the window's life, in order: the app's folders; Electron's own folders put under the app's data
  folder; the single-instance lock (a second launch focuses the first window); then the one window at once, on its
  launch page (`shell/launch.js`: the kept ground, the mark with the name under it, always in the window's middle, and
  the start's picture round them, until the page is there), and the backend, whose first address the same window then
  loads. Closing the window ends the backend, then the app; on the second host both stay, as an application's do there,
  and a click in the Dock makes the window again on a fresh address. The window is made with the look its launch page
  was drawn from as one argument (`--ade-kept=`), which the preload exposes as `adeHost.kept`; the page has four
  classic scripts: `start_mist.js` (the veils), `start_gate.js` (the gate, measured from the card's lines),
  `start_scene.js` (when each is drawn, how fast the gate builds itself, and the giving way), then `first_paint.js`.
  `shell/launch.js` puts the first three whole into the launch page as one script, allowed by its sha256 in that page's
  policy (none of it for the style «minimal»), and the moment the picture began (`kept.scene.began`) goes from the
  shell to the page, so the page goes on with the same picture. `ade/web/js/first_paint.js` draws the page's first
  paint (`#launch`, `ade/web/launch.css`; only with the shell), gone by CSS at the first state or with the link's line,
  and `ade/web/js/launch_layer.js` starts the start card's lit square at the launch mark's opacity, then lets it go to
  lit in 240 ms (nothing under reduced motion).
- `shell/backend.js` starts the backend as its child: packaged, the frozen backend with `--shell`; from source, the
  command given in the environment variable `ADE_SHELL_BACKEND` (with none, nothing is started). The packaged one stands
  in the app's own data folder, never in the folder the window was started from: a system that looks for programs in the
  current folder first finds none of a stranger's there. It reads the child's `ADDRESS` lines: the first decides the
  page's origin. Ending the backend closes its standard input, then signals it.
- `shell/window.js` makes the main window, and those of single sessions, and watches each one's page; `shell/guard.js`
  says what the page may do: nothing but the backend's origin navigates it, another `http` or `https` address goes to
  the desktop's browser, any other scheme is refused, only the notifications and the clipboard's read and sanitized
  write are granted (to the page's origin alone), and the page runs with context isolation, the sandbox and no Node
  integration.
- `shell/apart.js` makes the windows of single sessions, by the backend's word alone and never a page's: the same guard,
  sandbox, preload and frame as the main window, the same page at the address with `?apart=<id>`, the session's name as
  the title, at least 480 × 320, placed by the system and not kept over a start. A person's close is put to its page
  first (`shell/closing.js`, one question for each window; `js/apart_close` answers): a session at work wants a second
  one, and the backend is told to hide the session, where a window that goes by itself is told as closed. A page there that three loads in a row
  could not show gives its session back and ends nothing. They close with the main window, once its question is
  answered; on the second host too, where the app stays.
- `shell/frame.js` is the window's frame, one value: `own` (no title bar of the desktop's; the desktop's controls
  drawn over the page's top bar, in the kept colours and height; on the second host its own three buttons, at the left,
  in its own colours, centred in that height) or `system` (the desktop's frame: the environment variable
  `ADE_SHELL_FRAME`, a headless run). The page leaves them their place, by the size the window's overlay tells it, and
  never draws a control of the window beside them. `shell/fullscreen.js` takes F11 for the window, but on the second
  host, whose menu holds the full screen and its key.
- `shell/menu.js` is the application's menu: none, so that every key reaches the page and the terminal in it; on the
  second host the one an application must have there. Its entries are Electron's own roles (without Edit's the main key
  with C, V, X and A does nothing in any field) and three of the app's: «Settings…» with the main key and the comma,
  «New Session…» with the main key and N, and Help. Each of the three brings the window in front and tells its page one
  word, by the bridge's `onMenu`; `js/app_menu` runs what the page's own key runs, unless that panel is open already or
  the window's question stands. A closed window is made again, and nothing else is done.
- `shell/badge.js` puts how many sessions wait for the person on the app's icon: the number itself on the first two hosts
  (`app.setBadgeCount`), on the third a small sign over the taskbar's button, drawn by `shell/badge_sign.js`. A system that
  has no place for it shows nothing, and nothing is said.
- `shell/closing.js` holds back a close that would end somebody's work, and has the page ask first: the window's own
  close, or «Quit» on the second host, where closing the window ends nothing (with no window open one is made again to
  ask in). With nothing to lose nobody is asked and nothing waits. A page that has not shown the question in a second, a
  page, window or backend that goes, and a second press half a second after the box is there all close. A signal, a
  logout or a shutdown is never asked about.
- `shell/window_state.js` keeps the window as it was left in one file of the shell's own folder (`window.json`: a
  size, maximised, fullscreen, three colours, the bar's height, the mark's rectangle and the page's inner size it
  was measured in; nothing of the person's);
  `shell/window_keep.js` says what each event of the window keeps of it and limits the writes.
- `shell/message.js` shows one plain sentence of `shell/words.js` in a small window of its own, when something stops
  the app.
- `shell/sandbox.js` reads whether the process was started with Chromium's sandbox switched off; the app then refuses
  to start and says so.
- `shell/covered.js` tells Chromium, on the third host alone and before Electron is ready, not to follow which windows
  stand behind others: it draws no page in one that it takes for covered, and a first window once stayed empty there.

**The bridge.** `shell/preload.js` runs in the page's sandbox before the page and exposes one object, `adeHost`, with
one value, `kept` (the look the launch page was drawn from, frozen; absent when the window was given none), and
twelve calls: `chooseFolder(start)`, Electron's folder dialog; `checkForUpdates(onEvent)` and `installUpdate()`;
`windowState()`, `toggleFullscreen()`, `look(values)` and `onWindow(callback)`, the window's own (its frame, its
fullscreen, the colours and the bar's height the page shows); the page no longer calls `toggleFullscreen()`
(fullscreen is F11, the window's own key); `onClosing(callback)` and `closing(word)`, the window's question before it
closes and the page's answer (`shown`, then `go` or `stay`); `onMenu(callback)`, the application's own menu on the
second host; `filePath(file)`, where a file dropped on the page lies, answered in the preload itself; and
`showItem(place)`, a file shown in its folder on Windows, where only the program in front may bring the file manager
forward: the backend chooses and checks the path and answers with it (`usecases/links.show_in_folder`), and the window's
process has it shown. The main-process halves are `shell/folder.js`,
`shell/update_bridge.js`, `shell/window_bridge.js` and `shell/show_item.js`; each answers only a sender of the page's
origin.
`shell/updates.js` is the one module that names the updater and makes the app's one request to the outside,
only when the page asks and only where the build wrote an update feed; a normal build writes none and the answer is
`off`. An AppImage is replaced in place by `shell/replace.js`; every other package (a system's own, and those of the
second and the third host) is never installed by the app: its release page is opened instead. The check's answer says so
beforehand (`page: true`), and the page's one control then reads «download» in place of «install».

**A lost page.** The window counts its page lost when the main load fails, when a navigation answers with a status
that is not 2xx (a one-time code used twice answers 404), when the renderer goes away, or when one of the page's
scripts or style sheets fails to load. It then writes the line `address` to the backend's standard input; the backend
answers with a fresh `ADDRESS` line, which the window loads. Each question waits 5 s for its answer. After three tries
with no good load, the window goes, the message says why, and the app ends with a non-zero code. A good load (a
2xx page that finished loading) starts the count again.

The shell's checks are Node's own runner, under `shell/test/` (`docs/development.md`).

## The seam of an optional layer

The app can take an optional layer: a separate Python package installed beside it, which adds facts of its own to
each row and draws them. The core names no layer. `ade/usecases/layer_seam.py` is the one seam: at start the launcher
gives it the package's name (`LAYER_PACKAGE` in `ade/launcher.py`, the one line under `ade/` that names it), and the
seam imports it, if it is there, and calls its `install(backend)`.

- No such package: no layer, no failure. Its `install` returns None: the layer stays off.
- Otherwise it returns one object with `state(session_id, cwd)`, whose answer for each row (a mapping of JSON values)
  is passed to the page as given, under the row's `layer`; and with page files of its own, served under `layer/`, and
  the modules the page should load. The page imports a module only in the one form `../layer/<file>.js`, which both
  the seam and `js/main` test.
- Anything raised by the import or by `install` leaves the app whole, without a layer.

One log line, `start.layer`, says at each start which of these happened. A made-up layer for the tests lives in
`tests/fakes/layer_madeup/`; the seam's checks are in `tests/layer/`.

## Where the structure is enforced

The guard is a test: `tests/test_guard.py` runs every rule on the real tree, and fails with the list of violations.
Each rule is proved to fire on made-up files in `tests/guard/test_matchers.py` (the shell's in
`tests/unit/test_shell_guard_rules.py`); an exception needs an entry with its reason in `tests/guard/exceptions.py`.

- **Sizes** (`tests/guard/rules_py.py`, `tests/guard/rules_page.py`, `tests/guard/rules_shell.py`): at most 500 lines
  a module and 50 a function, comments included, in Python (`ade/` and the tests' support code), in the page's
  modules and in the shell's.
- **Layers** (`rules_py.layers`): imports point one way, and a model imports no module of the outside world and
  calls no `open`, `print` or `input`.
- **One home for each outside call** (`tests/guard/rules_py.py`, `tests/guard/rules_outside.py`): processes start
  only under `ade/adapters/`; the environment is read only in `ade/adapters/env.py`, the clock only in
  `ade/adapters/clock.py`; files are written only by the stores, the log, the control file, the autostart entry and
  the client's launcher; `claude`, `git`, `fc-list`, `fc-match` and `dconf` are named only by the adapter that runs each; git runs
  read-only subcommands only; only the pty's module writes to a pty, the calls that type into a pty stand at fixed
  call sites; the keys that end a turn come from `ade/usecases/held_stop.py` alone, and an order or a line for the
  session that leads from `ade/usecases/typing_rule.py` alone; aiohttp, watchfiles and
  Pygments are imported only where they belong, and no other network module is.
- **Where git is run** (`tests/guard/rules_git.py`): only `ade/usecases/_asked.py` has git run, in a session's own
  folder, and in another one after a look at it; a caller that would have it run in any other way is refused
  (`docs/security.md` says why).
- **The host** (`rules_outside.host_names`, `rules_shell.shell_host`): `ade/adapters/host.py` and `shell/host.js` alone
  ask which system the app runs on, and only `ade/adapters/hosted.py` imports the first.
- **Claude Code behind its port** (`tests/guard/rules_claude.py`): the names of its fields and the suffix of its
  transcripts stand in `ade/model/claude/` and `ade/adapters/claude/`, and no model, use case, endpoint or client
  imports either: only the launcher and an adapter that looks for its program name the second. A test that would start
  a session finds programs that fail in the place of every coding CLI (`tests/conftest.py`).
- **The page**: `fetch` and `WebSocket` only in `js/api`; every command name a literal of the table; imports are
  sibling modules or the vendored widget; the radius only through its variable.
- **The shell**: only `shell/backend.js` starts a process (the rule also allows a `cli.js`, which the tree does not
  hold); no module names the network, and only `shell/updates.js` names the updater; only `shell/product.js` reads
  `product.json`; the sandbox is never switched off; CommonJS only.
- **The optional layer**: no module imports it, and its name stands on one line of the launcher.
- **The system is said** (`tests/unit/test_host_passed.py`): every call of a rule that depends on the system gives it
  its `host`; the places that do not are listed there, each with its reason.
- **No skipped test**: no `skip` or `xfail` in the Python tests, no `skip`, `todo` or `only` in the shell's.

**The contracts lock.** `tests/contracts.lock` holds every public name of `ade/` with its signature, every export of
the page's modules and every command of the table. `tests/test_contracts.py` fails when a name of the lock is removed
or changed, and lists added ones without failing. `tools/freeze_contracts.py` writes the lock again;
`tools/freeze_contracts.py --check` prints the differences and writes nothing.
