# Security

What the app guards, against whom, and what it leaves to the machine. Each claim names the file that makes it true.

## What it is

A Python backend that listens on the loopback address only (`ade/launcher.py`); a page it serves, shown in the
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
  more read, and the first refusal of each cause is written to the log (`ade/api/server.py`).
- **The person's other programs.** `POST /control` is the one route outside the secret. It takes
  `Authorization: Bearer <token>` compared in constant time, refuses any `Origin`, and opens the command table only,
  never the page or a socket (`ade/api/access.py`, `check_control_request`; `ade/api/control.py`). The token lives in
  memory and in the control file, mode 0600 in a 0700 folder (`ade/adapters/control_file.py`). An outside caller may
  not run a `person` command (the folder dialog, the settings, the shells, resume, forget, forget all), and may not
  change the view or type into the pane during the quiet period after the person's last key
  (`ade/usecases/commands/table.py`, `ade/model/driving.py`); each outside command is logged without its arguments.
- **A path or a link that leaves where it should stay.** A file a caller names is resolved, then confined to the row's
  checkout segment by segment (`ade/usecases/_checkout.py`, `ade/model/paths.py`). Only `http` and `https` addresses
  leave the app, one argument each, with no shell (`ade/model/paths.py`, `ade/adapters/browser.py`). A link a program
  prints in a terminal (an OSC 8 link, whose shown text may differ from its address) opens on Shift+click only,
  through the same `open-link` as a plain address; a plain click opens nothing and the browser's own `window.open` is
  never used (`ade/web/js/link_open.js`). A file is opened once without blocking and looked at through the open file:
  a path swapped for a pipe or a device after it was listed is refused at once, never waited on
  (`ade/adapters/fs_reader.py`).
- **Data drawn on the page.** No module of the page writes HTML: text goes through `textContent`, and an attribute is
  set by name through the DOM's own calls, its value never parsed as markup (`ade/web/js/`).
- **An argument that becomes an option.** Every `claude` line is an argument vector run without a shell, its prompt
  after a bare `--`, and a session id or label that begins with `-` is refused (`ade/adapters/claude_cli.py`); git runs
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
- **The desktop window's page.** Context isolation, the sandbox and no Node integration; navigation off the backend's
  origin refused; only the notifications and the clipboard granted, to that origin alone (`shell/guard.js`); a start
  with the sandbox switched off is refused (`shell/sandbox.js`).

## What it does not defend against

- **The person's own account, and anything running as it.** Such a program can read the control file, the
  transcripts and the sessions themselves; the account check cannot tell it from the person. That includes a relay
  the person runs that other accounts can reach (an `ssh -D` proxy, an `ssh -L` forward): its sockets are the
  person's, so whatever comes through it passes.
- **A repository the person trusted.** Once Claude Code was told to trust a folder, its files may run commands there,
  and git obeys the repository's settings when the app asks it. `claude -p` and the SDK ask nothing: Claude Code counts
  the folder they run in as trusted, and so does the app.
- **The machine's administrator.**
- **A machine where the kernel's TCP table cannot be read** (`/proc/self/net/tcp`). Then every client is refused: the
  browser's window, the desktop window's page and the command-line client alike (`haides <command>` and `haides --stop`
  print «the backend answered HTTP 403»). The log says why, once (`server.account_refused`): the app prefers not to
  serve over serving another account.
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
