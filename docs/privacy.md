# Yours, on your machine

Free and open source. No account of its own, no telemetry.

<table>
  <tr>
    <td valign="top" width="50%"><b>Your login stays yours</b><br>HAIDES runs your own, unmodified coding CLI and asks for no password, key or token. Signing in is the CLI's own login, typed in its terminal.</td>
    <td valign="top" width="50%"><b>On your machine</b><br>A backend on the loopback address and its window. What it keeps stays in your own folders.</td>
  </tr>
  <tr>
    <td valign="top"><b>No telemetry, no account to make</b><br>HAIDES calls no model and sends nothing about you or your sessions anywhere. On its own it makes one request: a look for a newer release, which says nothing of you. «Updates» in Settings turns it off.</td>
    <td valign="top"><b>Keeps no conversation</b><br>What you type into a terminal and what it prints pass through HAIDES, which writes none of it to a file or its log. Of each session it keeps facts such as its name (which can be the first line of your first prompt), folder, ids and state, never the conversation. Of a session that has not begun yet it can keep the first prompt too, until it has.</td>
  </tr>
</table>

**No login of its own.** HAIDES starts your own, unmodified CLI in a terminal. It has no login form and asks for no password, key or token. Signing in is the CLI's own login, typed into that terminal, and HAIDES never opens the file where a CLI keeps it. What it reads about your account, and what it keeps, is in [the full notes](#the-full-notes).

## What HAIDES does to your sessions, and never does

It starts, stops, restarts and deletes a session only when asked, from the window or with `haides <command>`, each
through that CLI's own command (`docs/sessions.md` lists them); hiding one only takes it off HAIDES's list. And:

**No byte reaches a session's terminal without a person behind it.** What the window's terminal sends: your keys,
paste and mouse, and the replies a terminal owes to the program in it. When you stop, hide or delete a session of
Codex, OpenCode, Antigravity, Pi or Deep Agents Code that is at work: that CLI's own keys to end its turn. And, only
while a session leads the others, as you allow in Settings: its orders, and the lines that tell it of an answer, each
typed when the session is at rest, with nothing asked there and nothing of yours unsent
([how](sessions.md#one-session-leads-the-others)). The press that lets it lead writes the first words of your prompt in
its input line and sends nothing. To know when a turn is over, and to give the lead an answer, HAIDES reads the CLI's
own record of those sessions; it keeps no copy. No permission prompt, trust dialog or question is answered by the app:
no auto-yes, no auto-continue.

**Nothing is written outside its own folders**: no CLI's settings file, no hook, no `~/.claude.json`, no workspace trust. What a CLI and the browser write for themselves is theirs. Elsewhere it writes only when you ask: an account you add gets its folder, empty; a Claude Code session that you move to another account gets its record there too ([below](#the-full-notes)); an AppImage replaces its own file when you press install on a newer release; and, run from source, `haides --autostart on` writes one entry of the desktop's own autostart (`off` removes it; the packaged app refuses `--autostart`).

No model call of its own, no git command that writes; the one request its code makes outside your machine is the check for a newer release (see [the full notes](#the-full-notes)).

The app does not depend on an optional layer: with none installed it is whole.

## The full notes

HAIDES runs on your machine and keeps what it needs there. It calls no model and sends no telemetry. It keeps no copy
of your conversations. On its own, it makes one request outside your machine: it looks for a newer release, and
Settings turns that off; an install you press downloads the new version. Your coding sessions, and the commands HAIDES
runs to list and check them, talk to their own service, as they do in any terminal.

The first part is about Claude Code, the second about every other CLI, the third about HAIDES itself.

<details>
<summary>Claude Code, in detail</summary>

**Signing in.** HAIDES has no login form and asks for no password, key or token. Signing in is Claude Code's own
login, typed into that terminal: what you type and what it prints pass through HAIDES on the way, as through any
terminal, and are never written to a file or the log. HAIDES never opens Claude Code's login file.

**Signing out** is Claude Code's own command as well, `claude auth logout`, run for the account you chose, after you pressed
`sign out` twice. HAIDES opens, moves and deletes no login file for it. For the account in `~/.claude` it signs you out on
this computer, in every terminal that uses that account, not only in HAIDES. Forgetting an account signs nobody out.

**What it reads about your account.** From `claude auth status` it reads whether you are signed in, how, until when,
your plan, and the account's address (and, to be sure you are signed out, whether another way to sign in is named). The
plan and the address stay in memory and go to no file and no log; the address is shown only when you ask for it.

**Claude Code's settings.** HAIDES writes none of Claude Code's settings files: the two settings of its own go on
`claude`'s command line (the colour theme of the window's palette, and background sessions that edit their folder in
place), and `docs/sessions.md` lists every `claude` command it runs.

**Your sessions' records.** To show each session's state, its changes and its history, HAIDES asks Claude Code
(`claude agents`), reads git in the session's folder, and reads Claude Code's own session records on your disk. It
never writes those records, but for one case, below, and keeps of them only what `docs/sessions.md` lists (a session's name, folder, ids,
times, state and marks), not the conversation.

**A session you move to another account of Claude Code** stays one conversation: its record gets a second name in that
account's folder, with its helpers' files, the file copies a rewind puts back and its task list. Both accounts can then
read it. A task list that ended in one account is taken out of the other one's folder and kept in HAIDES's own, under
`set-aside/tasks` in the second folder of the table under «HAIDES itself». Deleting the session deletes it there too; forgetting it in
the History leaves it.

**A second account** is a folder of its own, the way Claude Code itself keeps several (`CLAUDE_CONFIG_DIR`): its settings,
its conversations and its sign-in are in that folder, and nothing of your environment that names a login goes with it.

</details>

<details>
<summary>Codex, OpenCode, Antigravity, Pi, Deep Agents Code and any other CLI, in detail</summary>

**When anything of it runs.** Not before you add it. To offer it, HAIDES looks for its program on your `PATH`, and runs
nothing of it.

**Signing in** is the CLI's own login, in that terminal: `codex login`, `opencode auth login`, `agy login`; in Pi you
type `/login`, in Deep Agents Code `/auth`. HAIDES never
opens the file where a CLI keeps it. **Signing out** is the CLI's own too, after a second press: `codex logout`, `opencode
auth logout` in the pane; in Antigravity and Pi you type `/logout` in a session, and
Deep Agents Code removes a provider's key by `/auth`.

**What it runs.** Each session is the CLI's own program in a terminal that HAIDES keeps. Beside it run the few
commands that the CLI's file names: whether you are signed in, which models you have, its own server where it has one;
for OpenCode also the line that makes a session with the model you chose. `docs/sessions.md` lists them, and the files
are in `ade/clis/`.

**What it reads.** A session says its state, its id and its name through its terminal, and git says what it changed.
Of Codex HAIDES reads one file more, the list of its session names (`session_index.jsonl`); Antigravity and Deep
Agents Code list their conversations by a command of their own. It opens a conversation of theirs for three things: to
know whether a turn of OpenCode failed, to give the session that leads the others its answers, and to go on with it on
another account. It keeps no copy.

**What goes on after the window.** Sessions of Codex, OpenCode and Antigravity run in that CLI's own server, which
HAIDES starts when none runs, and go on. Pi and Deep Agents Code have no server that outlives the window: a session of
theirs ends with it on every system. On Windows HAIDES does not start Codex's server: a session of Codex goes on there
while that server runs already; else it ends with the window, says so on its row, and comes back where it was at the
next start.

</details>

<details>
<summary>HAIDES itself, in detail</summary>

**What it keeps, and where.** What it keeps is yours alone, in one place for each system:

| system | settings, key map, imported palettes | layout, what it remembers of your sessions, log |
|---|---|---|
| Linux | `~/.config/haides` | `~/.local/share/haides` |
| macOS | `~/Library/Application Support/haides/config` | `~/Library/Application Support/haides` |
| Windows | `%LOCALAPPDATA%\haides\config` | `%LOCALAPPDATA%\haides` |

On Linux both follow `XDG_CONFIG_HOME` and `XDG_DATA_HOME`. While it runs, the file that lets the `haides` command reach
it is in `$XDG_RUNTIME_DIR/haides/`, on the other two systems in the second folder. The log holds events, the command
lines run (a prompt in one is replaced by a mark), folder paths, session names and short error messages from a CLI and
the system; never what you type, a terminal's output, your prompts or a file's content (`docs/sessions.md` lists each
file). Of a CLI that keeps no list of its own, a session's name is the first line of your first prompt, 80 characters at
most: that line is in a file of HAIDES, never in its log. While such a session has not begun, because its CLI still asks
whether you trust the folder, say, that file holds the whole first prompt, so that closing HAIDES does not lose it; it
is taken out as soon as the session has begun, or is deleted.

**Your environment.** Like any terminal, it gives the programs it starts your environment, completed by your login
shell's: a key you keep in an environment variable reaches your CLI as it would from your own terminal, and HAIDES
writes it to no file and no log.

**The one request it makes on its own.** The one request HAIDES's code makes outside your machine on its own is the
check for a newer release: a GET to the releases feed, once each time the window's page loads, and once when you
switch the check on; the setting «Updates» (Settings) switches it off; it downloads nothing unless you press install.
The request carries no name, no number of this installation and nothing of your sessions. The feed is one small file
of the latest release in the repository that `product.json` names: `latest-linux.yml`, `latest-mac.yml` or
`latest.yml`, by your system. An AppImage that installs downloads the file the feed names from the same place and
checks it against the feed's checksum; every other package downloads nothing and opens the latest release's page.
Electron's spell-checker, which would download a dictionary, is switched off. The commands it runs of a CLI, such as
`claude auth status`, make that CLI's own requests, as they would from your terminal.

</details>
