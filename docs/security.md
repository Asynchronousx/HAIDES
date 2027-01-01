# Security

What the app guards, against whom, and what it leaves to the machine. Each claim names the file that makes it true.

## What it is

A Python backend that listens on the loopback address only (`ade/serving.py`); a page it serves, shown in the
person's browser or in the app's own desktop window (`shell/`); and the Claude Code sessions it lists, holds in a
terminal and types into through a pty (`ade/adapters/pty_bridge.py`). Whoever drives the page can type into a session,
which is code run as the person: that is what the checks below keep to the person alone.

## Who it defends against, and how

- **Another web page in the person's browser.** Every request passes one guard (`ade/api/server.py`). A `Host` other
  than `127.0.0.1` or `localhost` on the backend's own port is refused (DNS rebinding), and so is an `Origin` other
  than the app's own (another page's script or WebSocket) (`ade/api/access.py`, `check_source`).
- **Whoever reads the browser's command line.** The window is opened on a one-time code that works once, within 10 s,
  and is traded for a redirect to the secret path; the secret is never on a command line (`ade/api/access.py`,
  `new_code` and `redeem_code`; `ade/launcher.py`). In the desktop window the address travels on a pipe instead
  (`ade/adapters/parent_link.py`). Every address of the page, its modules and its sockets starts with the secret,
  compared in constant time; anything else is 404 (`check_page_request`).
- **Another account of the same machine.** Before anything else, the guard asks the kernel's TCP tables which account
  owns the client's end of the connection, found by all four values (both addresses, both ports), once per
  connection (`ade/adapters/peer.py`). Only the backend's own account is served (`same_account` in
  `ade/api/access.py`): another account gets 403 on every route, whatever it learned (a code read from a command
  line, the token), and a code it offers is not spent. A connection the tables do not show is refused too, after one
  more read, and so is one whose client went before the answer. A refusal ends its connection, so that who asks again is
  asked about anew, and the first of each cause is written to the log (`ade/api/server.py`).
- **The same on a Mac.** An account that the kernel's list names is the answer. Where the list names none, the system's
  `lsof` is asked (`ade/adapters/macos/peer.py`): on macOS 27 the app does not find the connection of its
  window there, for the window is another process. Run as the person, `lsof` sees the programs of that account and no
  others, so it names the person or nobody. One runs at a time, for two seconds at most, and answers all who asked
  before it began (`ade/adapters/macos/peer_lsof.py`): however many connections another account opens, the window waits
  for two runs at most, not behind each of them.
- **The person's other programs.** `POST /control` is the one route outside the secret. It takes `Authorization:
  Bearer <token>` compared in constant time, refuses any `Origin`, and opens the command table only, never the page or
  a socket (`ade/api/access.py`, `check_control_request`; `ade/api/control.py`). The token lives in memory and in the
  control file, mode 0600 in a 0700 folder (`ade/adapters/control_file.py`). An outside caller may not run a `person`
  command (delete, who leads the others, the folder dialog, the settings, the shells, resume, forget, forget all, an
  account added or forgotten), and may not change the view during the quiet period after the person's last key
  (`ade/usecases/commands/table.py`, `ade/model/driving.py`); each outside command is logged without its arguments.
- **A session that acts on the others.** A session of a coding CLI looks and shows; it starts, stops, hides and wakes
  nothing (`ade/model/may.py`), and it reads what stands in sessions of its own account alone
  (`ade/usecases/content_border.py`). The one that leads the others does with sessions and the list what the person
  does and can undo. Settings says who may lead: nobody, as at first; one that the person picks by a press on the sign
  in the main window; or any, one at a time. The control route refuses the setting and the press to every caller, and
  more is allowed only at a second press. The press on the sign puts the first words of a prompt in that session's
  input, for the person to end and to send; no other caller has that. The one that leads never deletes, never signs
  in, never touches a setting, may give the lead back and pass it to nobody, and never answers what a session asks. The
  person is asked once before it uses another account, once before it gives work to a session that asks no permission,
  and before it wakes one that they stopped (`ade/usecases/lead_asks.py`, `ade/usecases/lead_gate.py`). A session that
  it starts gets no wider permissions than one of the person's own. Its orders go under one typing rule
  (`ade/usecases/typing_rule.py`), never into an open question, so an order cannot answer a permission prompt. Each says
  that it is no approval of the person's; a model may still be talked into something, which its CLI's own permissions
  bound.
- **What «any, one at a time» means.** Any session can take the lead with its first order, also one that something it
  has read talked into it, as long as it is in a turn that its person began. An order of another session, a program left
  running and a turn that a CLI began by itself take it for nobody (`ade/usecases/lead_takes.py`). What the one that
  leads may do is the same as above. The settings file alone never allows it: without the mark that the press in
  Settings leaves in the data folder, `any` counts as «one you pick», and the panel says so.
- **What the end of a leading holds.** From then on the next command of that session is refused, and it reads why. A
  program that runs as the person and sets out to get round it still can: under another session's id from the
  background, or from the background with its own id taken away, where it counts as the person's own terminal. And any
  session can use its own CLI's commands in its shell.
- **Which session calls** is told by the variable that its CLI sets with the session's id, and no other CLI's beside
  it. What the leading session itself runs, its subagents too, has its id. A caller without any CLI's variable counts
  as the person's terminal only when no session started it (`ade/usecases/who_calls.py`, `ade/adapters/parents.py`),
  and as a session when that cannot be read. An id of one session with another session's process above it counts as a
  session that nobody knows. The id is not a secret: a program that runs as the person outside every session and sets it
  passes for the lead. It could read the other sessions' answers, give them orders within the same limits and typing
  rule, and start sessions; it could not turn the setting on, choose the session that leads, answer a question put to
  the person, or delete.
- **A path or a link that leaves where it should stay.** A file a caller names is resolved, then confined to the row's
  checkout segment by segment (`ade/usecases/_checkout.py`, `ade/model/paths.py`). Only `http` and `https` addresses
  leave the app, one argument each, with no shell (`ade/model/paths.py`, `ade/adapters/browser.py`). A link a program
  prints in a terminal (an OSC 8 link, whose shown text may differ from its address) opens on Shift+click only,
  through the same `open-link` as a plain address; a plain click opens nothing and the browser's own `window.open` is
  never used (`ade/web/js/link_open.js`). While the pointer rests on such a link a hint says its address as the browser
  will read it: a look-alike letter of the host as `xn--…`, no name or password before the host
  (`ade/web/js/link_leads.js`). Words that hold an address themselves never open the one behind them.
  A file is opened once without blocking and looked at through the open file:
  a path swapped for a pipe or a device after it was listed is refused at once, never waited on
  (`ade/adapters/fs_reader.py`).
- **A text put in a session at the wrong moment.** A press on a line's number types `path:line` into the session,
  where a character could answer an approval or choose from a menu. The backend reads Claude Code's list again at the
  press and refuses while the session waits for anything, or when the list cannot tell (`ade/model/input_text.py`,
  `ade/usecases/input_text.py`). The page then gives the text to the terminal as one bracketed paste, never as keys,
  to the program the pane showed at the press and to no other, and only while that program takes a paste (`typeText`
  in `ade/web/js/terminal.js`). It is never sent for the person. A file's name with a control character is refused,
  and the command (`reference`) is a person's: `/control` refuses it. Between the read of the list and the paste about
  0.2 s pass: an approval that appears in that time would receive the paste. A file dropped on the session goes the
  same way (`dropped`): its path alone, in quotes; nothing of the file is read. On a session whose screen has not stood
  for two seconds yet the file waits, and the session is asked about after that wait. Several are a paste each, 25 ms
  apart, the session asked about once before the first and the pane before each. The page learns the path from the
  window's bridge (`filePath` in `shell/preload.js`), which answers only for a file the person let go there.
- **Data drawn on the page.** No module of the page writes HTML: text goes through `textContent`, and an attribute is
  set by name through the DOM's own calls, its value never parsed as markup (`ade/web/js/`).
- **A Markdown file written to do harm.** Shown formatted, it is still someone's text. The backend parses it into a
  closed set of pieces (`ade/model/markdown/`, pure) in a worker thread, with a bound on the pieces, on their depth and
  on the length of a text read for marks: a megabyte written against it takes seconds, never minutes
  (`tests/unit/model/test_markdown_cost.py`). The page makes one element of its own for each piece
  (`ade/web/js/markdown.js`). What the parser does not know, HTML and a script included, is drawn as it was written. No
  element takes an id, a style or an address from the file, so nothing runs and nothing is loaded from elsewhere: a
  picture from elsewhere is a link. A link is one only when its address is `http` or `https`, which opens through
  `open-link` as a plain address does, or a path that stays in the checkout, which opens through `open-file` and is
  confined again after the disk's links are followed. Any other address, and one with a hidden character, stays text. On
  hover a link says where it leads, which its words may not.
- **A file with a view of its own.** SVG, tables, JSON, notebooks and HTML are shown formatted under the same rule:
  nothing in the file runs, and nothing is loaded from outside. An HTML page is drawn with its scripts off. A file
  that HAIDES cannot show is given to the computer's own program at a press alone, by a closed list of kinds, and only
  where its first bytes say the same as its name; a program, a script, a launcher or an unknown file never is
  (`docs/architecture.md`, «To add a view of a file»).
- **A picture that is not what it says.** The pane draws four kinds, PNG, JPEG, GIF and WebP, told by a file's first
  bytes and never by its name; an SVG, which can hold a script, is drawn as a picture, where no script runs. The file
  is confined as any file of the pane is and read up to 10 MB (`ade/usecases/pictures.py`). A hundred bytes can say
  50,000 × 50,000: the sides are read from the file's own header, every frame counted, and past 50 million pixels none
  of it reaches the page (`ade/model/picture.py`). The page makes the image of the answer's own bytes, so no address
  is asked, and draws it only when the browser finds the sides the header said (`ade/web/js/picture.js`). The pixels
  are decoded by the browser engine, inside its sandbox: for a picture opened in the pane, and for one that a Markdown
  file opened there names.
- **An argument that becomes an option.** Every `claude` line is an argument vector run without a shell, its prompt
  after a bare `--`, and a session id or label that begins with `-` is refused (`ade/adapters/claude/cli.py`); git runs
  one list of read-only subcommands (`ade/adapters/git_reader.py`).
- **A repository whose own settings start a program.** Git obeys the settings of the repository it runs in. The app runs
  it in the folder a session works in, since Claude Code asked for trust there first, and in the other worktrees of that
  repository; in any other folder only where each of its settings is on a short list of those that start nothing and
  lead nowhere else when changes are read (`ade/usecases/_asked.py`, `ade/model/git_settings.py`). Where one is not, git
  is not run: Files shows the tree, and the Diff tab says so in one line, with the setting and its file on hover. A
  session opened in such a folder has git run there, since Claude Code asks for trust before it works in it. It asks for
  each repository by itself, one inside another included. `/cd` asks too before it moves a session to a folder that is
  not trusted yet, and a «no» keeps the session where it is
  ([its documentation](https://code.claude.com/docs/en/permissions#project-allow-rules-and-workspace-trust)). Which
  repository a folder belongs to is read from the disk, with no git (`ade/adapters/git_place.py`), and never taken from
  what the app was started from. A repository that has no `.git`, whose files lie in a folder like any others, is asked
  nowhere, the session's own folder included. Wherever the app runs git, it fetches nothing and starts no hook
  (`ade/adapters/git_reader.py`).
- **The person's own programs on somebody else's files.** What a person sets up for git holds in every repository: a
  filter, Git LFS for one, runs on each file that asks for it by name. In a folder that is neither the session's own nor
  another worktree of its repository, git is therefore run with none of the person's settings nor the machine's, but for
  those that say which files count as changed (an ignore file, line ends, whose folders are trusted), and no file is
  written there (`run_apart`, `ade/adapters/git_reader.py`). A file that such a filter keeps is compared there as it
  lies on the disk: it may be shown as changed, in a fresh clone for example, until git is run in that folder once.
- **A tampered update.** The desktop window loads the updater only for an `https:` feed, or for the loopback form a
  test build writes; a downloaded file must be the feed's AppImage entry, its sha512 is computed again while it is
  copied, and only then is it renamed over the app; there is no downgrade, no pre-release, no automatic download or
  install (`shell/updates.js`, `shell/replace.js`). The build refuses any other feed, and only a release build names
  one: the latest release of the repository that `product.json` names, whose form is checked to the letter
  (`packaging/build.py`, `tools/product.py`). A release publishes one feed file for the three packages; a deb or an
  rpm reads its version alone and opens the release's page. The packages are not signed, so the feed's checksum is the
  only integrity: that is why the feed must be `https:`.
- **What leaves the computer by itself.** One request: the look for a newer release, made once by each start of the
  window, never on a timer, and turned off by the setting «updates» (`ade/web/js/update_line.js`, `shell/updates.js`).
  Measured on the published 0.1.0 package on 22 December 2026, in a container with a recorder in the internet's place
  and no session running: in 20 minutes one name was asked for, the release host's, once; with the setting off, none in
  10 minutes. What a coding CLI asks of its own servers while it runs is its own.
- **The desktop window's page.** Context isolation, the sandbox and no Node integration; navigation off the backend's
  origin refused; only the notifications and the clipboard granted, to that origin alone (`shell/guard.js`); a start
  with the sandbox switched off is refused (`shell/sandbox.js`).

## What it keeps of what a person writes

`docs/sessions.md` says which files the app keeps and what is in each («What the app remembers, and where»). Of a
session that its CLI lists, as Claude Code does, that is the name in the list. For a coding CLI that lists none the app
keeps what brings a session back, and one thing of it are words that a person typed.

- **Kept**, in `held-<id>.json` in the app's data folder, mode 0600 in a 0700 folder (`ade/adapters/held_store.py`): the
  first line of a session's first prompt, 80 characters at most, as the session's name; with it the id its CLI knows it
  by, its folder, its last state and when that was said. The account's `record-<id>.json` holds the same name. Both let
  go of it when the session is deleted, or hidden and then forgotten.
- **Kept until a session has begun**, in the same file: what it was started with, the whole first prompt among it, so that
  a start whose CLI still asked something can be made again after the app was closed (`ade/model/held/first.py`). It is
  taken out at the session's first turn, when its CLI tells its id, or with the session; the app sends it again only on a
  press.
- **A conversation that goes on with another account of Claude Code** gets a second name in that account's folder (a
  hard link, a copy where the disk has none), with its helpers' files, the copies a rewind puts back and its list of
  tasks: whoever can read either folder can read it. No login file is read or written for it
  (`ade/adapters/claude/same.py`).
- **In no file, and not in the log**: the rest of a prompt, once its session has begun; what such a CLI calls a session,
  which may tell its subject and is only shown (`said_name` in `ade/model/row.py`); what it asks leave to run. The name
  above is not in the log either.
- **Read, and never written**: the end of one file of the CLI's own, 256 KiB at most, where the file that describes the
  CLI names one (`ade/adapters/last_lines.py`): an id that is not always told is looked for there, and only then. For
  Codex it is `session_index.jsonl`, which holds the names of its sessions. No file that comes with the app names one
  that holds a login, and a test keeps it so (`tests/unit/test_shipped_clis.py`).

## What it does not defend against

- **The person's own account, and anything running as it.** Such a program can read the control file, the
  transcripts and the sessions themselves; the account check cannot tell it from the person. That includes a relay
  the person runs that other accounts can reach (an `ssh -D` proxy, an `ssh -L` forward): its sockets are the
  person's, so whatever comes through it passes. `lsof` on a Mac tells who holds a connection, not who made it: one that
  another account made and handed to a program of the person's, which keeps it open, passes as well.
- **A repository the person trusted.** Once Claude Code was told to trust a folder, its files may run commands there,
  and git obeys the repository's settings when the app asks it. `claude -p` and the SDK ask nothing: Claude Code counts
  the folder they run in as trusted, and so does the app. The folder of another coding CLI's session counts the same,
  since that CLI works there, whether it asked first or not.
- **The machine's administrator.**
- **An account that reads the list of processes**, where the system shows it everybody's. The first prompt of a session
  is an argument of the program that takes it: where the CLI lists its sessions, as `claude --bg`, while a start runs,
  else as long as the terminal it was started in is open. What is typed in a session later is in no such list.
- **An account that keeps the app or the machine busy.** It is never served, but it can hold so many connections open
  that the app takes no more, or load a Mac until `lsof` needs longer than its two seconds. The person's window is
  refused as well then, until that is over.
- **A machine where the kernel's TCP table cannot be read** (`/proc/self/net/tcp`; on a Mac, neither the kernel's list
  nor `lsof`). Then every client is refused: the browser's window, the desktop window's page and the command-line client
  alike (`haides <command>` and `haides --stop` print «the backend answered HTTP 403»). The log says why, once
  (`server.account_refused`): the app prefers not to serve over serving another account.
- **Points not handled yet**, named plainly:
  - the desktop window refuses `--no-sandbox` alone; Electron's other switches (`--inspect`,
    `--remote-debugging-port`, `--ignore-certificate-errors`) and its fuses are left as Electron ships them;
  - the real app's fixed port (`ade/model/settings.py`) keeps a browser's clipboard permission from one start to the
    next, so while the app is down another account that holds that port serves a page the person's browser trusts
    with the clipboard (`ade/web/js/clipboard.js`);
  - the page is served without a Content-Security-Policy (no module writes HTML from data, so nothing is known to
    use the gap today);
  - the private check's history mode (a tool kept outside the public tree) finds the name, the home folder, project
    folders, session ids and git's address in commits, but not a path written with `~`, a private repository's bare
    name, a binary file's content or an annotated tag: a pass there clears those five kinds only.

## Reporting a problem

Through the repository's security advisories.
