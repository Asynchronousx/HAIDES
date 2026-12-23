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
| model | `ade/model/` | the rules and the data shapes: pure functions and frozen dataclasses. No I/O and no clock: every instant is an argument. |
| adapters | `ade/adapters/` | the only code that touches the outside world: `claude`, git, a pty, files, the clock, the environment, the browser, other processes. |
| usecases | `ade/usecases/` | what the app does, over the adapters: the poll of the list, the attach, the Diff tab, the tree, the settings, the record of its own sessions. `ade/usecases/commands/` is the command table. |
| api | `ade/api/` | the backend's HTTP and WebSocket endpoints (aiohttp): who may ask, the page's routes and sockets, the control route for other programs. |
| cli | `ade/cli/` | the client, `haides <command>`: it finds the running backend and sends it one command. |

`api` and `cli` share the same rank and do not import each other. The page, `ade/web/`, is not a Python layer: it
reaches the backend only through HTTP and its sockets.

Three modules stand above the layers. Nothing inside a layer imports them:

- `ade/launcher.py` is the composition root, the one place that builds every object. Its `Adapters` holds every
  outside-world object, real or fake; `build` wires the use cases, the command table, the access state and the
  application over them; `serve` claims the runtime folder (one backend per person), binds 127.0.0.1, writes the
  control file, opens the window on a one-time code and serves until Ctrl+C, SIGTERM or a hang-up. When the backend
  ends it closes its ptys and removes its control file; it stops no session.
- `ade/__main__.py` is the `haides` command (and `python -m ade`). With a command it runs the client; alone it starts
  the backend with its window, or asks a backend already running for a window. Its flags, read only as the first
  argument: `--no-window`, `--stop`, `--autostart on|off|status`, `--shell`, and `--helper <name>`, which runs one
  of the app's helper processes.
- `ade/shell_mode.py` is `haides --shell`: the backend as the child of the desktop window. It reads the person's login
  shell once (so that `claude` is found as in a terminal), puts a window that goes through the parent in place of the
  browser, writes `ADDRESS <url>` lines on standard output and reads the parent's lines on standard input. The end of
  standard input ends it.

## The adapters: the seam to the outside world

`ade/adapters/` holds one module per outside thing. The launcher builds the ones the use cases need over the
process's environment (`launcher.adapters_over`), and a use case only ever receives them, which is what lets a test
give it fakes instead. Some of them:

| module | what it touches |
|---|---|
| `ade/adapters/claude_cli.py` | the `claude` executable: the list, a start, a resume, an attach line, stop, restart, delete, recent output, two checks of the installation |
| `ade/adapters/pty_bridge.py` | a pty running a command line: read, write, resize, close; the one module that writes to a pty |
| `ade/adapters/git_reader.py` | `git`, with a fixed list of read-only subcommands; no hook, nothing fetched, and no other repository than the folder's own; in a folder that is not the session's, none of the person's settings but those that say which files count as changed |
| `ade/adapters/git_place.py` | the disk, through the reader below: which repository a folder belongs to, and what of it is not known to be harmless; no git is run for it |
| `ade/adapters/fs_reader.py`, `ade/adapters/fs_watch.py` | listing and reading a checkout; its changes, as debounced events |
| `ade/adapters/transcript_reader.py` | a session's transcript and its subagents' files, under Claude Code's config folder, read only; the newest transcripts, listed |
| `ade/adapters/fork_source.py` | a fork's job file under Claude Code's config folder (`jobs/<short id>/state.json`), read only: the conversation it was copied from |
| `ade/adapters/env.py` | the process environment: Claude Code's config folder, the app's own folders, the environment a pty is given |
| `ade/adapters/clock.py` | the instant and the timers |
| `ade/adapters/settings_store.py`, `ade/adapters/seen_store.py`, `ade/adapters/record_store.py`, `ade/adapters/diff_seen_store.py`, `ade/adapters/ready_store.py` | the app's own files: settings, key map, layout, palettes; what the person has seen; the record of its own sessions; the Diff sums last seen; the «ready» marks kept across a start |
| `ade/adapters/control_file.py`, `ade/adapters/log.py` | the control file outside callers read; the app's log |
| `ade/adapters/browser.py`, `ade/adapters/shell_window.py` | where a window is opened: a browser, or the desktop window through its parent |
| `ade/adapters/file_manager.py`, `ade/adapters/default_app.py` | the desktop's file manager (an item shown in its folder); the desktop's default program for a file (a folder, a special file, a program that is not text or a `.desktop` file is refused; the opener's answer is read within 2 s) |

### The two hosts

The app runs on two systems: the first host, Linux, and the second, macOS. Only `ade/adapters/host.py` names the
system, and only `ade/adapters/hosted.py` asks it: for each outside thing that differs, it builds the first host's
class or its subclass in `ade/adapters/macos/`, which has the same public names, signatures and construction
(`tests/contract/test_halves.py`). The launcher and the shell's mode take every such adapter from `hosted`, never by
its class:

| port | first host | second host (`ade/adapters/macos/`) |
|---|---|---|
| `env` | the `XDG_*` folders | `~/Library/Application Support/haides` |
| `peer` | the kernel's TCP tables, `/proc/self/net/tcp{,6}` | `/usr/sbin/lsof -F pun -i TCP@<client>:<port>` |
| `browser`, `open_default` | the Flatpak Chrome, Chrome on the `PATH`, `xdg-open` | `open -n -a "Google Chrome"`, then Chromium, then `open <url>` |
| `file_manager` | `gdbus` `ShowItems`, then `xdg-open <folder>` | `open -R <path>`, then `open -R <folder>` (selected, never opened: a bundle would start) |
| `default_app` | `xdg-open <path>` | an allow list: `open <path>` for documents and media; `open -t <path>` for any other text file; a Finder alias and every other type refused |
| `backend_end` | `/proc/<pid>/cmdline` and a pidfd | `sysctl` `KERN_PROCARGS2` and a kqueue on `NOTE_EXIT`; a framework Python (`…/Python.app/Contents/MacOS/Python`) named `python` for the rule |
| `autostart` | `~/.config/autostart/haides.desktop` | `~/Library/LaunchAgents/haides.backend.plist`; switched off in System Settings read from `launchctl print-disabled` |
| `folder_dialog` | a GTK 4 helper (`_folder_dialog_gtk.py`) | an `osascript` «choose folder» helper (`_folder_dialog_osascript.py`), the same protocol; the folder an argument, never part of the script |

On the second host `lsof`, run by the person's account, lists only that account's processes, so a client of
another account has no owner there and is refused, as on the first host. Every other adapter is the same class on
both; the font list (`fc-list`) and the terminal profiles (`dconf`) find nothing on macOS and say so.

Every adapter the launcher's `Adapters` holds has a fake in `tests/fakes/`: a class with the same public names and
signatures, and an `ADAPTER` attribute naming the class it stands for. `tests/test_contracts.py` checks each fake
against its adapter (a coroutine stays a coroutine), so a use case cannot tell the two apart. The fake app,
`tests/fakes/app.py`, runs the real backend and the real page over these fakes; it starts no session and runs no
`claude` (`docs/development.md` says how to run it).

## The pushed state

The page draws; the backend decides. Everything the page draws comes from one typed tree, `State` in
`ade/model/state.py`: the rows of the list and the problem of a list that could not be read, the view (what is
selected, which tab, the open file, the regions shown, their widths), the pane's terminal, who is driving, the
settings and the key map, the panels' contents (the Diff tab, the Files tree, the artifacts, the subagent strip), the
filter's results and the shell's drawer. Every word, mark and colour choice is already made in it; the few choices
the page makes itself, such as what a narrow window leaves out, are said in the module that makes them. The empty
tree is `tests/fixtures/state-empty.json`.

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
- `POST command` with `{name, args}`, answered by the command table;
- the `state` socket: the backend sends `{type: "state", state}` at once and at every change; the page sends nothing;
- the `term` socket (`ade/api/term_socket.py`): the pane's pty bytes, both ways, in binary frames; the page's text
  frames carry its size, three reports (a key or a button pressed, whether a window is visible, whether the terminal
  is on screen) and acknowledgements; the backend's carry the owner, the size and a numbered `reset` at every new or
  closed pty;
- the `shell` socket (`ade/api/shell_socket.py`): the same for the shell's drawer, one socket per place of the drawer
  (a session runs at most two shells side by side); `?slot=1` in its address names the second place, any other value
  is refused before the handshake;
- the `shell-tab` socket (the same module): the same frames for the Shell tab's one widget, whose shell is the tab's
  own (one a session); any `slot=` in its address is refused before the handshake.

The browser is opened on a one-time code that works once, within 10 s, and redirects to the secret path; the secret
is never on a command line. `POST /control` (`ade/api/control.py`) is the one route outside the secret path: other
programs reach it with the token of the control file.
Another account's connection is refused before any of this: `docs/security.md` says what is guarded, and what not.

## The command table

Every action that changes the shared view, a setting, a file of the app or a session is a named command of one table,
`Table` in `ade/usecases/commands/table.py`. The page sends `{name, args}` through `js/api.sendCommand`; another
program runs `haides <command> [arguments]`, which posts it to `/control`. Both end in `Table.call(name, args,
caller)` and get `{ok, result}` or `{ok: false, error}`, so the two ways in cannot drift apart.

The commands are entered by five families, one module each under `ade/usecases/commands/`: `see` (reads: the state,
the table, a diff, a file, the artifacts, the history), `arrange` (the view, the settings, and `pin`: a session kept
at the top of the list), `run` (start, stop, restart, delete, hide, `hide-all`, restore, adopt, forget, `forget-all`,
a folder's past conversations: `resumable`, `resume`, and Claude Code's agent view in the pane: `agent-view`, and its
row's removal: `agent-view-close`), `keys` (typing into the pane) and `person` (what only the person in the window may
do). `haides commands` prints the whole table.

A command is a `Spec` (`ade/model/command.py`): its name, its kind, its arguments with their types, one line of help,
and whether it changes the shared view. The kind decides who may call it:

- `open`: any caller;
- `keys`: typing into the pane, only under the rules of the keys switch;
- `person`: refused at the control route.

Before the handler runs, `Table.call` checks the arguments, refuses a `person` command to an outside caller, and
refuses to an outside caller a command that changes the view, or `keys`, during the quiet period after the person's
last key. Every outside command is logged with its caller, kind and outcome (never its arguments); one that ran is
named in the window until the person's next key. A handler's exception becomes `{ok: false, error}` with its own
text.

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
- `js/api` is the one module that talks to the backend: `fetch` and `WebSocket` appear there and nowhere else.
- `js/keys` maps a chord of the pushed key map to a command, or to an action of the page.
- `js/terminal`, `js/shell` and `js/shell_tab` hold the terminal widgets: the pane's, one for each shell of the drawer
  (two at most, side by side), and the Shell tab's; `js/shell_widget` makes a shell's widget, its socket, its tail and
  its paste for both; `js/shell_pair` draws the drawer's head, its «+» and each shell's «✕». `js/gpu` gives every
  widget its renderer (the GPU's when the browser gives WebGL2, else xterm's own) and draws a new grid in the task
  that made it, so that no frame shows the terminal empty.
- `js/clipboard` gives every widget copy on select and paste on a right press: a selection the pointer made is written
  to the clipboard when the button is released, and a right press pastes the clipboard through the widget's own
  Ctrl+V path (the shell's cleaning included). Where the program asked for mouse reports (vim, htop, tmux), a plain
  press or drag is the program's: a selection is then made with Shift held, and Shift with a right press pastes. A
  refused clipboard is said on the message line. Run from source in Chrome, the browser asks for its permission at
  the first paste.
- `js/context_menu` keeps the browser's own menu from the page, but over an editable field; in a browser this also
  takes «copy» from the diff and the file pane, where a selection is copied with Ctrl+C. The desktop window builds no
  menu.
- One module per region or panel: the session list (`js/sessions`, its head in `js/sessions_head`, its rows' menu
  in `js/sessions_menu`, drawn by `js/popup_menu` as the Files rows' is), the line over the
  pane (`js/topline`; at its right end the help control, `js/help_control`, and the fold), the window's top bar
  (`js/topbar`: the HAIDES mark, `js/mark`, and the name; in the session alone its marks, help and the way back; the
  account's icon and its menu, `js/account_menu`, last; the frame's state, `js/window_frame`; the room the notice
  keeps; in the app's own frame the bar moves the
  window; the window's title, `js/title`, counts who needs you; `js/window_look` tells the shell the colours, the
  bar's height and where the empty pane's mark is), the
  key menu (`js/keymenu`; while the setting hides it, its grip at the window's bottom edge is `js/menu_grip`), the
  notice at the top of the window while it is in front (`js/notice`, handed its events by `js/notify`; its soft tap
  is built live by `js/notice_sound` from the numbers in `js/pop_recipe`), the Diff tab (`js/diff`), the Shell tab
  (`js/shell_tab`, its widget `js/shell_widget`'s), the thin thumbs over every region that scrolls but the left bar's
  three lists (`js/scroll_bars`, one layer under `body`), the Files tree (`js/files`; its rows' menu is
  `js/files_menu`, drawn by the menu at a point, `js/popup_menu`), the artifacts, the subagent
  strip, the file pane, the new-session, history, settings, help and About panels (`js/panel_about`); the new-session
  panel's past conversations (`js/panel_resume`), whose rows are the history's (`js/history_row`); the start card
  (`js/card_empty`, in the card of nothing selected); the box to choose a session while the list is not shown
  (`js/switcher`, its entries in the list's words from `js/row_words`; `js/layout`'s `listShown` says when; the pane's
  card is hidden, in its place, while the box is open); the agent view's row, first in the list (`js/view_row`).
- Every icon of the page is Lucide's, in `js/lucide` (its licence whole in the module's first comment), drawn through
  `js/look` (`icon`, and `kindIcon` for a file's kind); only the HAIDES mark is the app's own drawing (`js/mark`).
- `js/keys_here` says where the keys go (the terminal, the drawer's shell, a panel, the list) from the page's own focus:
  the key menu's menus follow it, and the quiet look lights one line in the accent where the keys are (`accent.css`).
- `js/bar_split` shares the left bar's height between its three sections, by what each one's content needs, and draws
  the dividers that move room between two of them: the page's own layout, like a scroll, with no command and nothing
  kept beyond the page's life.
- `js/shell_bridge` is the one module that knows a host window may be there: in the desktop window it reaches the
  bridge (below); in a browser it answers that there is none.

Style sheets sit directly in `ade/web/`: `style.css` holds the variables and the shared classes, then one sheet per
region. `accent.css`, linked last, holds every rule that paints the accent; `js/breath` keeps every working mark's
breath in one phase. Colours are variables: `style.css` gives each a first value, and `js/theme` sets them from
the pushed settings, where the backend has computed the palette.

The row under the pointer in the left bar's three lists stands on a band in `--row-hover`, the accent mixed into the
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
  launch page (`shell/launch.js`: the kept ground and the mark, always in the window's middle, at the size the page
  last drew it, until the page is there), and the backend, whose first address the same window then loads. Closing the
  window ends the backend, then the app. The window is made with the look its launch page was drawn from as one
  argument (`--ade-kept=`), which the preload exposes as `adeHost.kept`; the page's one classic script,
  `ade/web/js/first_paint.js`, draws the same picture as the page's first paint (`#launch`, `ade/web/launch.css`; only
  with the shell), gone by CSS at the first state or with the link's line, and `ade/web/js/launch_layer.js` starts the
  start card's lit square at the launch mark's opacity, then lets it go to lit in 240 ms (nothing under reduced
  motion).
- `shell/backend.js` starts the backend as its child: packaged, the frozen backend with `--shell`; from source, the
  command given in the environment variable `ADE_SHELL_BACKEND` (with none, nothing is started). It reads the child's
  `ADDRESS` lines: the first decides the page's origin. Ending the backend closes its standard input, then signals it.
- `shell/window.js` makes the one window and watches its page; `shell/guard.js` says what the page may do: nothing
  but the backend's origin navigates it, another `http` or `https` address goes to the desktop's browser, any other
  scheme is refused, only the notifications and the clipboard's read and sanitized write are granted (to the page's
  origin alone), and the page runs with context isolation, the sandbox and no Node integration.
- `shell/frame.js` is the window's frame, one value: `own` (no title bar of the desktop's; the desktop's controls
  drawn over the page's top bar, in the kept colours and height) or `system` (the desktop's frame: the environment
  variable `ADE_SHELL_FRAME`, the second host, a headless run). `shell/fullscreen.js` takes F11 for the window.
- `shell/window_state.js` keeps the window as it was left in one file of the shell's own folder (`window.json`: a
  size, maximised, fullscreen, three colours, the bar's height, the mark's rectangle and the page's inner size it
  was measured in; nothing of the person's);
  `shell/window_keep.js` says what each event of the window keeps of it and limits the writes.
- `shell/message.js` shows one plain sentence of `shell/words.js` in a small window of its own, when something stops
  the app.
- `shell/sandbox.js` reads whether the process was started with Chromium's sandbox switched off; the app then refuses
  to start and says so.

**The bridge.** `shell/preload.js` runs in the page's sandbox before the page and exposes one object, `adeHost`, with
one value, `kept` (the look the launch page was drawn from, frozen; absent when the window was given none), and
seven calls: `chooseFolder(start)`, Electron's folder dialog; `checkForUpdates(onEvent)` and `installUpdate()`;
`windowState()`, `toggleFullscreen()`, `look(values)` and `onWindow(callback)`, the window's own (its frame, its
fullscreen, the colours and the bar's height the page shows); the page no longer calls `toggleFullscreen()`
(fullscreen is F11, the window's own key). Their main-process halves are `shell/folder.js`,
`shell/update_bridge.js` and `shell/window_bridge.js`; each answers only a sender of the page's origin.
`shell/updates.js` is the one module that names the updater and makes the app's one request to the outside,
only when the page asks and only where the build wrote an update feed; a normal build writes none and the answer is
`off`. An AppImage is replaced in place by `shell/replace.js`; a system package is never installed by the app (its
release page is opened instead).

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
  the client's launcher; `claude`, `git`, `fc-list` and `dconf` are named only by the adapter that runs each; git runs
  read-only subcommands only; only the pty's module writes to a pty, and the calls that type into a pty stand at fixed
  call sites; aiohttp, watchfiles and Pygments are imported only where they belong, and no other network module is.
- **Where git is run** (`tests/guard/rules_git.py`): only `ade/usecases/_asked.py` has git run, in a session's own folder,
  and in another one after a look at it; a caller that would have it run in any other way is refused
  (`docs/security.md` says why).
- **The page**: `fetch` and `WebSocket` only in `js/api`; every command name a literal of the table; imports are
  sibling modules or the vendored widget; the radius only through its variable.
- **The shell**: only `shell/backend.js` starts a process (the rule also allows a `cli.js`, which the tree does not
  hold); no module names the network, and only `shell/updates.js` names the updater; only `shell/product.js` reads
  `product.json`; the sandbox is never switched off; CommonJS only.
- **The optional layer**: no module imports it, and its name stands on one line of the launcher.
- **No skipped test**: no `skip` or `xfail` in the Python tests, no `skip`, `todo` or `only` in the shell's.

**The contracts lock.** `tests/contracts.lock` holds every public name of `ade/` with its signature, every export of
the page's modules and every command of the table. `tests/test_contracts.py` fails when a name of the lock is removed
or changed, and lists added ones without failing. `tools/freeze_contracts.py` writes the lock again;
`tools/freeze_contracts.py --check` prints the differences and writes nothing.
