<div align="center">

<img alt="HAIDES · Αἵδης, the unseen one" src=".github/assets/banner-light.svg#gh-light-mode-only" width="44%">
<img alt="HAIDES · Αἵδης, the unseen one" src=".github/assets/banner-dark.svg#gh-dark-mode-only" width="44%">

<img alt="The HAIDES window in a teal glow: four sessions in its list, one of them needing approval, its terminal and an edit to approve. Around it, faded and out of focus, coding sessions in loose terminals. Under it: Every session, in one window." src=".github/assets/hero-light.webp#gh-light-mode-only" width="100%">
<img alt="The HAIDES window in a teal glow: four sessions in its list, one of them needing approval, its terminal and an edit to approve. Around it, faded and out of focus, coding sessions in loose terminals. Under it: Every session, in one window." src=".github/assets/hero-dark.webp#gh-dark-mode-only" width="100%">

Run many coding sessions at once: see which one needs you, switch, type, and close the window without losing any.

<a href="https://github.com/Asynchronousx/HAIDES/releases/latest"><img alt="Release v0.1.1" src=".github/assets/badge-release.svg"></a>
<img alt="Linux x86_64" src=".github/assets/badge-linux.svg">
<a href="LICENSE"><img alt="Licence: AGPL-3.0-only" src=".github/assets/badge-licence.svg"></a>

Runs Claude Code today. More coding CLIs, macOS and Windows are to come.

**[Download](#install)** · [Features](#made-for-many-sessions-at-once) · [Today, and next](#today-and-next) · [Keys](#keys) · [Privacy](#yours-on-your-machine) · [Website](https://asynchronousx.github.io/HAIDES/)

https://github.com/user-attachments/assets/46f2f88b-8369-4f4e-b465-4a9d943a043c

<sub>Sound on · <a href="https://asynchronousx.github.io/HAIDES/#tour">The full tour</a> · <a href="https://asynchronousx.github.io/HAIDES/">Website</a></sub>

</div>

<div align="center">

<img alt="Four coding sessions in loose terminals, each linked by a teal line to its own row in the HAIDES session list: your turn, needs approval, working, ready. Under them: No more stressful terminals: all in one app." src=".github/assets/converge-light.webp#gh-light-mode-only" width="100%">
<img alt="Four coding sessions in loose terminals, each linked by a teal line to its own row in the HAIDES session list: your turn, needs approval, working, ready. Under them: No more stressful terminals: all in one app." src=".github/assets/converge-dark.webp#gh-dark-mode-only" width="100%">

Four coding sessions mean four terminals: one waits for your answer, one finished minutes ago, one is still working, and you only find out by checking each.

HAIDES puts them in one window. Each session runs your own coding CLI, unmodified, in its own terminal, and the list beside them shows which one is working, which is ready and which needs you. Sessions you started before HAIDES come in too: they wait in the new-session panel, ready to be brought in.

</div>

<div align="center">

## Made for many sessions at once

Your own coding CLI, unmodified, in each terminal. HAIDES is the window around all of them.

### All your sessions, one list

The sessions you start here, the ones you open from elsewhere, and their forks, in one list on the left: a `/fork` gets its own row and its own terminal. Filter it by
name, folder or state; pin and rename the ones you keep.

<img alt="The session list, filtered by folder" src=".github/assets/f-list.webp" width="100%">

### Bring in the ones already running

Started sessions before HAIDES and want them here too? They wait in the new-session panel under «Or open a session that runs elsewhere»: ↵ adds one to the list, and one open in another terminal moves over with «bring it here», pressed twice: HAIDES closes it there and continues the same conversation in its window.

<img alt="The new-session panel: five sessions started outside HAIDES, three open in other terminals and two in the background, each with «open it here»" src=".github/assets/f-elsewhere.webp" width="100%">

### See who needs you

Each session says its state in a word: working, ready, or, in orange, needs approval, asks a question or needs you.
When one out of view needs you, a short notice says so.

<img alt="The list of sessions, each with its state, and the notice of a session that is ready" src=".github/assets/f-ready.webp" width="100%">

### Focus on one, see the rest

Give one session the whole window. Rest the pointer on an edge and the list slides in; Ctrl+Tab picks another from
anywhere.

<img alt="One session alone, the switcher open over it" src=".github/assets/f-alone.webp" width="100%">

### See what it changed

Each session's Diff: the files it touched, then the folder's other changes. A file opens beside it, its changed lines
marked.

<img alt="The Diff tab of a session: books/invoice.py, one line removed in red and two added in green, +3 −1; the tests passing in the shell below" src=".github/assets/f-diff.webp" width="100%">

### Every file, one click away

A path the session prints is a link: a click opens the file beside the session, Ctrl+click shows it in your file manager. On the left, Files is its folder, live: a press opens a file, its changed lines marked; a right click opens it in its default program, shows it in the file manager or copies its path.

<img alt="A path in the session's answer clicked: books/invoice.py open beside the session, one line removed and two added; the same file lit in the Files tree on the left" src=".github/assets/f-files.webp" width="100%">

### Close it, keep them

Close the window and every session keeps running. Open it again: they are all there, where you left them.

<img alt="HAIDES opened again: the start screen offers New session, Resume where I left and Settings, the sessions still in the list" src=".github/assets/f-keep.webp" width="100%">

### Your own coding CLI, set up your way

HAIDES runs your own Claude Code, unmodified: your settings and your status line come with it. A new session can name its model and effort, or keep Auto, Claude Code's own default. To change a setting, ask a session: approve its edit, and every session of that folder has it.

<img alt="A session has just added the HAIDES usage bar to its folder's .claude/settings.json, after its own approval prompt; the line now stands under its input: the model, then the context, the 5-hour window and the week, each with its meter" src=".github/assets/f-statusline.webp" width="100%">

For example, the HAIDES usage bar, an extra of this repository: under the input, the model, then the context, the 5-hour window and the week, each with its meter ([how to turn it on](#extra-the-haides-usage-bar)).

<img alt="The HAIDES usage bar: Sonnet 5.5 · ctx 31% 62k · 5h 64% 3h11m · wk 86% 4d5h, each with a meter of ten places from teal to orange" src=".github/assets/usagebar-light.webp#gh-light-mode-only" width="92%">
<img alt="The HAIDES usage bar: Sonnet 5.5 · ctx 31% 62k · 5h 64% 3h11m · wk 86% 4d5h, each with a meter of ten places from teal to orange" src=".github/assets/usagebar-dark.webp#gh-dark-mode-only" width="92%">

### Also in the window

<table>
  <tr>
    <td align="center"><img alt="The new-session panel" src=".github/assets/t-new.webp" width="250"><br><sub>Start a session in any folder, with a first prompt</sub></td>
    <td align="center"><img alt="The Artifacts list" src=".github/assets/t-pages.webp" width="250"><br><sub>The pages it published, and its subagents</sub></td>
    <td align="center"><img alt="A shell open under the session" src=".github/assets/t-shell.webp" width="250"><br><sub>A shell beside each session</sub></td>
  </tr>
</table>
<table>
  <tr>
    <td align="center"><img alt="Help, with the key map" src=".github/assets/t-keys.webp" width="250"><br><sub>Every key shown where it works</sub></td>
    <td align="center"><img alt="Settings, in the haides-light palette" src=".github/assets/t-yours.webp" width="250"><br><sub>Four palettes, dark and light</sub></td>
  </tr>
</table>

Every action is also a command another session can call: `haides <command>` ([From another session](#from-another-session)).

The whole tour, chapter by chapter, is on [the website](https://asynchronousx.github.io/HAIDES/#tour).

</div>

<div align="center">

## Today, and next

What HAIDES 0.1.1 does, and where it goes next. The plan has no dates, and it grows with what people ask for: open an issue with yours.

<table>
  <tr><th>Today · 0.1.1</th><th>Next · no dates</th></tr>
  <tr>
    <td valign="top" width="50%">
      <ul>
        <li>Every session in one list: the ones you start, the ones opened elsewhere, their forks</li>
        <li>Filter, pin, rename and hide; the history brings a hidden one back</li>
        <li>Each session's state in a word; a short notice and a soft sound when one needs you or is ready</li>
        <li>One session alone, and a box to choose another</li>
        <li>Each session's Diff, and a file open beside it</li>
        <li>Its folder's files, live; the pages it published; its subagents</li>
        <li>A shell under each session</li>
        <li>A new session in any folder, with a first prompt</li>
        <li>Four palettes, dark and light; your own palettes, imported; any monospace font you install</li>
        <li>Every action also a command: <code>haides &lt;command&gt;</code></li>
        <li>Close the window: the sessions keep running</li>
        <li>Your own Claude Code: its settings, a model and effort per session; the HAIDES usage bar, an optional extra</li>
        <li>Linux x86_64: deb, rpm and AppImage</li>
      </ul>
    </td>
    <td valign="top" width="50%">
      <ul>
        <li>macOS and Windows</li>
        <li>More coding CLIs beside Claude Code</li>
        <li>A worktree per session, so two can work on one repository side by side</li>
        <li>A comment on a Diff line sent to the session as your own prompt</li>
        <li>One search across the sessions, the history and the files</li>
      </ul>
      <p><b>…and much more.</b></p>
    </td>
  </tr>
</table>

Every key is in [Keys](#keys); every change, release by release, in `CHANGELOG.md`.

</div>

<div align="center">

## Calm by design

Many sessions at once is mostly a question of attention. What published research says, and what HAIDES does about it. Many of these papers were read after the design and match it; none of this is a measured effect of HAIDES.

| | What research says | What HAIDES does |
|:---:|:---:|:---:|
| **Interruptions** | In a lab email task, interrupted people finished sooner with no more errors, but reported more stress, frustration, time pressure and effort. <sub>[Mark, Gudith & Klocke, CHI 2008](https://doi.org/10.1145/1357054.1357072)</sub> | A notice never takes the keyboard or the pane; what you type keeps going into the session in front. |
| **Picking up again** | A leading model of memory predicts that a goal set aside comes back through cues linked to it. <sub>[Altmann & Trafton, Cognitive Science 2002](https://doi.org/10.1207/s15516709cog2601_2)</sub> | A session that finished while you were elsewhere keeps an emerald dot, «ready», until you look at it, even across a restart. |
| **Kept in view** | People went back sooner to a set-aside task whose window stayed in view than to one left covered. <sub>[Iqbal & Horvitz, CHI 2007](https://doi.org/10.1145/1240624.1240730)</sub> | Every session stays in the list with its dot, and the window title counts the ones that need you. |
| **At a glance** | A mark that differs clearly from all the others by one property, such as its hue, tends to be found quickly even among many. <sub>[Healey & Enns, IEEE TVCG 2012](https://doi.org/10.1109/TVCG.2011.127)</sub> | Orange means «needs you» and nothing else, in the list, its count and the notice. |
| **Sound** | With loud sounds, a slower rise startles less. <sub>[Putnam & Roth, Psychophysiology 1990](https://doi.org/10.1111/j.1469-8986.1990.tb00383.x)</sub> | The tap is quiet and has no hard click: it rises over 5 to 6 ms along a smooth curve. |

Every source is listed on [the website](https://asynchronousx.github.io/HAIDES/#research).

</div>

---

## Install

Linux x86_64, from the [releases page](https://github.com/Asynchronousx/HAIDES/releases/latest) of this repository;
macOS and Windows: later. One file for each system:

| system | file | install |
|---|---|---|
| Ubuntu, Debian | [`HAIDES_0.1.1_amd64.deb`](https://github.com/Asynchronousx/HAIDES/releases/download/v0.1.1/HAIDES_0.1.1_amd64.deb) | `sudo apt install ./HAIDES_0.1.1_amd64.deb` |
| Fedora | [`HAIDES-0.1.1.x86_64.rpm`](https://github.com/Asynchronousx/HAIDES/releases/download/v0.1.1/HAIDES-0.1.1.x86_64.rpm) | `sudo dnf install ./HAIDES-0.1.1.x86_64.rpm` |
| any distribution | [`HAIDES-0.1.1-x86_64.AppImage`](https://github.com/Asynchronousx/HAIDES/releases/download/v0.1.1/HAIDES-0.1.1-x86_64.AppImage) | make it executable and start it |

The deb and the rpm add HAIDES to your applications on install. The AppImage joins them with these lines, `A` being
the path where you put it:

    A=~/Applications/HAIDES-0.1.1-x86_64.AppImage
    chmod +x "$A"
    T=$(mktemp -d); (cd "$T" && "$A" --appimage-extract haides.desktop && "$A" --appimage-extract 'usr/share/icons/*') >/dev/null
    mkdir -p ~/.local/share/applications ~/.local/share/icons
    cp -r "$T/squashfs-root/usr/share/icons/hicolor" ~/.local/share/icons/
    sed "s|^Exec=.*|Exec=\"$A\" %U|" "$T/squashfs-root/haides.desktop" > ~/.local/share/applications/haides.desktop; rm -r "$T"

**Already downloaded the AppImage?** Give a coding session this prompt, and it adds HAIDES to your applications:

    Add the HAIDES AppImage to the applications menu of this Linux machine: move the downloaded HAIDES-0.1.1-x86_64.AppImage into ~/Applications and make it executable; in a temporary folder, extract haides.desktop and usr/share/icons from it with --appimage-extract; copy the hicolor icons into ~/.local/share/icons; write the entry to ~/.local/share/applications/haides.desktop with its Exec line set to the AppImage's full path, in quotes, followed by %U; then remove the temporary folder.

Every file is listed with its checksum in the release's `SHA256SUMS`.

<details>
<summary>Notes on the rpm and the AppImage</summary>

- The rpm is not signed: dnf installs it from the file without a signature to check, so check the file against
  `SHA256SUMS` first.
- Over the rpm of 0.1.0, take the old one out first: `sudo dnf remove haides`, then install the new file; your settings
  and your list stay. Put straight over it, HAIDES starts from the menu as before, but `haides` typed in a terminal is no
  longer found.
- The AppImage needs FUSE 2 (`libfuse2`). It may refuse to start where unprivileged user namespaces are restricted
  (Ubuntu 24.04): use the .deb there.
- The AppImage's menu entry, to remove it with the AppImage: `~/.local/share/applications/haides.desktop` and
  `~/.local/share/icons/hicolor/*/apps/haides.png`.

</details>

**Let a coding session install it.** Give a coding session this prompt:

    Install HAIDES on this Linux machine: from https://github.com/Asynchronousx/HAIDES/releases/latest/download/ fetch SHA256SUMS and the file for this system (the .deb on Ubuntu or Debian, the .rpm on Fedora, the AppImage on any other distribution, such as Arch, openSUSE or Fedora Silverblue), check it against its line in SHA256SUMS, and install it with its entry in the applications menu.

The sessions HAIDES runs find its command `haides` on their own `PATH`. For the same command in any other terminal, link
it once, after HAIDES's first start, into a folder of your `PATH` (it answers while HAIDES runs):

    ln -s ~/.local/share/haides/bin/haides ~/.local/bin/haides

## First start

HAIDES lists and drives the sessions of Claude Code, so Claude Code must be installed and **signed in with your own
account**; HAIDES has no account of its own. It asks Claude Code itself (`claude --version`, `claude auth status`) and,
when Claude Code is missing, too old, or signed out, says so in the list's bar and in the pane, with the one command
that fixes it; signed out, `Sign in…` in the account's menu does it in the pane.

**No login of its own.** HAIDES starts your own, unmodified `claude` in a terminal. It has no login form and asks for
no password, key or token. Signing in is Claude Code's own login, typed into that terminal. HAIDES never opens
Claude Code's login file. What it reads about your account, and what it keeps, is in [the full notes](#the-full-notes).

Whenever no session is selected, the pane shows the start screen: the mark and the name, then New session (`n`, or
`+` beside the Sessions head), Resume where I left (`↵`, with the last session's name) and Settings (`,`); each
line also takes a click. With no session at all there is no Resume line. A fourth line, Choose a session (`↑↓`),
shows while the list is not shown. `docs/guide.md` walks the rest of the window, with pictures.

<details>
<summary>The account's menu</summary>

The person icon at the right end of the window's top bar opens the account's menu: how Claude Code is
signed in (the address only when you ask for it) and `Switch account…`, which runs Claude Code's own
`claude auth login` in the pane, where you sign in with another account; no session needs to be selected, and a press
on any row leaves the login. With no account signed in, the icon carries an orange dot and the menu offers `Sign in…`.

</details>

## Usage

### Keys

With the focus in the list (from the default key map, `ade/model/keymap.py`):

| key | what it does |
|---|---|
| ↑ ↓ | move over the sessions (↑ from the first goes to the agent view's row, once opened); with the list not shown, the box to choose one |
| ↵ | type in the selected session (it is opened first if it does not run) |
| Esc | close a panel, the filter or the edit mode, or bring the manager back |
| Tab | Session, Diff, Shell, in turn (not while a panel is open) |
| o | open the highlighted file (the file line the pointer rests on in Files or the Diff tab) |
| e | the open file alone, or the session back |
| f | the session alone, or the manager back |
| F11 | fullscreen, and back (the window's key: never sent to the terminal) |
| n or + | a new session |
| w | the next session that needs you |
| m | edit mode: ↵ renames, `d` hides, `p` pins |
| h | the history: the hidden sessions, to restore or forget |
| / | filter the list |
| s, r, d | stop, restart, hide the selected session (restart and hide are pressed twice); while that session runs an older Claude Code than the one installed, the key menu shows `r restart to update` |
| p | pin the selected session at the top of the list, or unpin it |
| , | settings |
| ? | help: the key map and every command of the table |
| Ctrl+Q | from anywhere, the terminal included: back to the list |
| Ctrl+` or Ctrl+Shift+S | from anywhere: the shell under the session, shown or hidden |
| Ctrl+Tab | from anywhere, the terminal included: the box to choose a session (in a browser tab, Ctrl+Tab stays the browser's) |
| Ctrl + (or Ctrl =), Ctrl -, Ctrl 0 | zoom in, zoom out, back to 100 %, from anywhere |

<details>
<summary>In the terminal, the shells and the files</summary>

In the terminal every other key is Claude Code's: Esc interrupts it, Shift+Enter starts a new line, Ctrl+C is its own;
the wheel and PgUp/PgDn scroll its conversation. A path or an address the window underlines while the pointer rests on
it (a file of the session's checkout, an http address) opens with a click: the file beside the session, the address in
your browser; a path written from a folder directly under the session's folder is found too, when exactly one such
folder holds it; a Shift+click does the same on any path or address. A Ctrl+click on an underlined file shows it in
your file manager instead, its folder open with the file selected; a path outside the session's checkout that exists
is underlined too, and any click on it shows it there the same way. In the Files tree a right click on a line opens
its menu (open, show in the file manager, open with the default program, copy the path or the relative path), and a
Ctrl+click shows the line in your file manager. In the shell every key but the chords above is your shell's. Where
something scrolls (the Diff tab, the open file, a subagent's view, a panel, the shells' history) a thin bar shows at
its right edge while the pointer is over it and for a moment after a scroll, then fades; it takes no width, so nothing
moves when it shows. The left bar's three lists scroll by the wheel and show no bar. The session's terminal shows
none: in Claude Code's current view the conversation is drawn on the terminal's alternate screen and scrolled by
Claude Code itself, so the terminal keeps no history of its own to scroll. The map is kept in `keys.json` in the
settings folder; a map kept there replaces the default whole.

</details>

### From another session

    haides commands                # the table: every command, its arguments and its kind
    haides <command> [arguments]   # for example: haides state · haides select <session> · haides diff <session>

A session is named by its id, a unique prefix of it, or its exact name. `haides <command>` finds the running backend by
its control file (`$XDG_RUNTIME_DIR/haides/control.json`), posts the command to the control route on the loopback with
the token kept in that file, prints the answer as JSON and exits 0 (done), 1 (refused) or 2 (no backend runs:
nothing is started). The window and the command line reach the same handler of the same table and get the same
answer.

<details>
<summary>What the backend refuses to an outside caller</summary>

To an outside caller the backend refuses:

- the person's own commands: the Remote typing switch, the settings that bound callers (a cap of live sessions,
  the quiet period, how long Remote typing lasts) and the folder list of the new-session panel;
- during the quiet period (5 s after the person's last key), every command that changes what the window shows,
  and `keys`;
- `keys` (text typed into the selected session) unless the person switched Remote typing on in the settings panel,
  and then only into the selected session, attached and on screen; the switch ends after 60 minutes, and when the
  last window closes;
- a start past the cap of live sessions, when one is set.

While Remote typing is on the window shows it, and it names each outside command and its caller until the person's
next key.

</details>

### Extra: the HAIDES usage bar

An optional extra of this repository, not in the packages: `extras/statusline.py`, a Claude Code status line in HAIDES's look. One line: the model, then three meters, the context, the 5-hour usage window and the week, each with its percentage. Standard library only, no network, nothing written. To turn it on, ask a session to add it, or add this block to Claude Code's settings (your user settings file, or a project's `.claude/settings.json`), with `<path>` the folder this repository is in:

    "statusLine": {"type": "command", "command": "python3 <path>/extras/statusline.py", "refreshInterval": 60}

### The backend

Closing the window, or ending `haides`, leaves every session running. Two commands reach the backend itself:

    haides --stop              # ends the backend; the sessions keep running
    haides --autostart on      # from source only: the backend starts with the desktop, without a window

## Yours, on your machine

Free and open source. No account of its own, no telemetry.

<table>
  <tr>
    <td valign="top" width="50%"><b>Your login stays yours</b><br>HAIDES runs your own, unmodified coding CLI and asks for no password, key or token. Signing in is the CLI's own login, typed in its terminal.</td>
    <td valign="top" width="50%"><b>On your machine</b><br>A backend on the loopback address and its window. What it keeps stays in your own folders.</td>
  </tr>
  <tr>
    <td valign="top"><b>No telemetry</b><br>HAIDES calls no model and sends no telemetry. On its own, it makes one outside request: a look for a newer release, which Settings turns off.</td>
    <td valign="top"><b>Keeps no conversation</b><br>What you type into a terminal and what it prints pass through HAIDES, which writes none of it to a file or its log. Of each session it keeps facts such as its name, folder, ids and state, never the conversation.</td>
  </tr>
</table>

### What HAIDES does to your sessions, and never does

It starts, stops, restarts and deletes a session only when asked, from the window or with `haides <command>`, each
through Claude Code's own command (`docs/sessions.md` lists them); hiding one only takes it off HAIDES's list. And:

**No byte reaches a session's terminal without a person behind it.** Only what the window's terminal sends (your keys, paste and mouse, and the widget's own replies), or `keys` while your Remote typing switch is on. No permission prompt, trust dialog or question is answered by the app: no auto-yes, no auto-continue.

**Nothing is written outside its own folders**: no Claude Code settings file, no hook, no `~/.claude.json`, no workspace trust. What Claude Code and the browser write for themselves is theirs. Elsewhere it writes only when you ask: an AppImage replaces its own file when you press install on a newer release, and, run from source, `haides --autostart on` writes one entry of the desktop's own autostart (`off` removes it; the packaged app refuses `--autostart`).

No model call of its own, no git command that writes; the one request its code makes outside your machine is the check for a newer release (see [the full notes](#the-full-notes)).

The app does not depend on an optional layer: with none installed it is whole.

### The full notes

HAIDES runs on your machine and keeps what it needs there. It calls no model and sends no telemetry. It keeps no copy
of your conversations. On its own, it makes one request outside your machine: it looks for a newer release, and
Settings turns that off; an install you press downloads the new version. Your coding sessions, and the commands HAIDES
runs to list and check them, talk to their own service, as they do in any terminal.

HAIDES supports Claude Code today, so the notes below name Claude Code and the commands HAIDES runs for it. Each new
coding CLI will get its own notes here.

<details>
<summary>In detail</summary>

**Signing in.** It has no login form and asks for no password, key or token. Signing in is Claude Code's own login,
typed into that terminal: what you type and what it prints pass through HAIDES on the way, as through any terminal,
and are never written to a file or the log. HAIDES never opens Claude Code's login file on its own.

**What it reads about your account.** From `claude auth status` it reads whether you are signed in, how, until when,
and the account's address (and, to be sure you are signed out, whether another way to sign in is named); the address
stays in memory, is shown only when you ask for it, and goes to no file and no log.

**Claude Code's settings.** HAIDES writes none of Claude Code's settings files: the two settings of its own go on
`claude`'s command line (the colour theme of the window's palette, and background sessions that edit their folder in
place), and `docs/sessions.md` lists every `claude` command it runs.

**What it keeps, and where.** What it keeps is yours alone: the settings, the key map and imported palettes in
`~/.config/haides/`; the layout, what it remembers of your sessions and its log in `~/.local/share/haides/` (both
follow `XDG_CONFIG_HOME` and `XDG_DATA_HOME`); while it runs, the file that lets the `haides` command reach it is in
`$XDG_RUNTIME_DIR/haides/`. The log holds events, the command lines run (a prompt in one is replaced by a mark),
folder paths, session names and short error messages from Claude Code and the system; never what you type, a
terminal's output, your prompts or a file's content (`docs/sessions.md` lists each file).

**Your sessions' records.** To show each session's state, its changes and its history, HAIDES asks Claude Code
(`claude agents`), reads git in the session's folder, and reads Claude Code's own session records on your disk. It
never writes those records, and keeps of them only what `docs/sessions.md` lists (a session's name, folder, ids,
times, state and marks), not the conversation.

**Your environment.** Like any terminal, it gives the programs it starts your environment, completed by your login
shell's: a key you keep in an environment variable reaches Claude Code as it would from your own terminal, and HAIDES
writes it to no file and no log.

**The one request it makes on its own.** The one request HAIDES's code makes outside your machine on its own is the
check for a newer release: a GET to the releases feed, once each time the window's page loads, and once when you
switch the check on; the setting «Updates» (Settings) switches it off; it downloads nothing unless you press install.
The feed is the file `latest-linux.yml` of the latest release in the repository that `product.json` names. An
AppImage that installs downloads the file the feed names from the same place and checks it against the feed's
checksum; a deb or an rpm downloads nothing and opens the latest release's page. Electron's spell-checker, which would
download a dictionary, is switched off. The `claude` commands it runs, such as `claude auth status`, make Claude Code's
own requests, as they would from your terminal.

</details>

## Settings and palettes

The settings panel (`,`, or «settings» in the key menu) is in four groups. Each change applies at once and is kept for the next start, in `~/.config/haides/settings.json`.

| group | setting | choices (default in bold) | what it does |
|---|---|---|---|
| **Look** | Theme | **`haides`**, `haides-light`, `dark`, `light`, or one you import | the window's palette, and the ANSI theme (light or dark) of the sessions started from it |
|  | Font | every monospace font installed on this machine, yours too: install it on the system and it is in the list; the terminal's own family first; **Hack Nerd Font Mono**, then the system monospace | the font of every pane; a first start takes the terminal's own font and size |
|  | Text size | 9 to 24 px, **13** | the size of the text |
|  | Zoom | 50 to 200 %, **100 %**, in steps of 10 | the whole window larger or smaller; also Ctrl + and Ctrl − |
| **Alerts** | Notifications | off, needs you, **all** | a desktop notice when a session needs you, or also when one is ready |
|  | Sound | **on**, off | a soft tap with the notice |
| **Start** | Open on | **start screen**, as I left it, session alone | what the window shows when it opens |
| **More** | Corners | **square**, round | the corners of every box |
|  | Coloured labels | **off**, on | off: each colour says one thing; on: labels drawn in filled blocks |
|  | Key menu | **shown**, hidden | the menu of keys at the window's foot, or none |
|  | Updates | **on**, off | the app looks for a newer release; in the app's own window only |
|  | Edge peek | **on**, off | a hidden part of the window shows while the pointer rests on its edge, or never |
|  | Remote typing | **off**, or on for 60 minutes | lets another Claude session type into the selected one; it switches itself off |
|  | Import a palette | a GNOME Terminal profile, a palette file, a VS Code colour theme | adds a palette to Theme (below) |

Three more are kept in the same file but not shown in the panel; they bound what other sessions may do through `haides <command>`, and no outside command can change them: a cap on live sessions (none by default), the quiet period (5 s) and how long Remote typing lasts (60 minutes). When the settings file cannot be read, or holds a value HAIDES does not accept, the panel says so and the defaults apply; the first change after that keeps the old file beside the new one, as `settings.json.refused-<time>`.

<div align="center">

<table>
  <tr>
    <td align="center"><img width="320" alt="haides" src="docs/images/palette-haides.png"><br><img width="190" alt="haides: its ground, the accent, then purple, blue, green, yellow, orange and red" src=".github/assets/swatch-haides.webp"><br><sub><b>haides</b> · Ink and teal flame</sub></td>
    <td align="center"><img width="320" alt="haides-light" src="docs/images/palette-haides-light.png"><br><img width="190" alt="haides-light: its ground, the accent, then purple, blue, green, yellow, orange and red" src=".github/assets/swatch-haides-light.webp"><br><sub><b>haides-light</b> · Ink and teal flame, light</sub></td>
  </tr>
  <tr>
    <td align="center"><img width="320" alt="dark" src="docs/images/palette-dark.png"><br><img width="190" alt="dark: its ground, the accent, then purple, blue, green, yellow, orange and red" src=".github/assets/swatch-dark.webp"><br><sub><b>dark</b> · Monokai</sub></td>
    <td align="center"><img width="320" alt="light" src="docs/images/palette-light.png"><br><img width="190" alt="light: its ground, the accent, then purple, blue, green, yellow, orange and red" src=".github/assets/swatch-light.webp"><br><sub><b>light</b> · neutral, generic</sub></td>
  </tr>
</table>

</div>

Four palettes are built in, two of the brand and two generic: `haides` («Ink and teal flame», made for HAIDES, the one
a first start takes), `haides-light` (its light twin), `dark` (from VS Code's bundled Monokai theme) and `light`; any
other palette can be imported. A settings file already saved keeps its palette while that palette exists; one that is
gone gives `haides` and says so. Sessions started from the window use Claude Code's ANSI theme of the palette's kind
(light or dark), so they take the palette's colours; a change of kind applies to sessions started afterwards.

<div align="center">

<img width="640" alt="Settings, with the import of a palette open" src="docs/images/import.png">

</div>

«+ import a palette…» imports one from a terminal profile of GNOME Terminal (one click each, read with `dconf`) or
from a file: a palette file, or an editor's colour theme in VS Code's JSON. A palette missing a colour is refused with
the colour named; a role colour that fails its contrast limit takes the text colour.

## The window, in detail

Every part of the window, in short; `docs/guide.md` walks the same with pictures, by what you want to do.

### The list

| | |
|---|---|
| **Three sections** | Sessions, Files and Artifacts on the left. Drag the line between two; a double press balances them; a label folds its section. |
| **A row** | Name, folder and Claude Code's own state. Orange: it needs you (`w` jumps to the next). The accent, breathing: working. Green «ready»: its turn ended while you looked elsewhere, kept across a restart. `+80,−48`: lines its folder added and removed. |
| **Rename** | A double press on the name. The name and the pin survive `/clear` and `/branch`. |
| **Pin** | `p`, or «Pin» in the row's menu: pinned rows stay at the top. |
| **Hide, restore, forget** | Edit mode (`m`): `d` or the row's trash, pressed twice; the red trash hides every row shown. The history (`h`) restores or forgets. |
| **Filter** | `/` narrows the list as you type; opened empty, it offers the folders, each with its count. `ready` shows the ready ones. |
| **Row menu** | A right click: Pin, Rename, Remove, «New session in» its folder, History. |
| **Sessions from elsewhere** | The new-session panel lists the sessions started outside HAIDES: ↵ adds one; «bring it here» moves one from its terminal. `/bg` in a plain terminal's Claude Code moves the session here. A `/fork` made while HAIDES runs joins as «… - Fork». Sessions open when HAIDES or the machine stopped come back asleep and wake on a click. |
| **Agent view** | The new-session panel's last row opens Claude Code's agent view; from then on it keeps a row at the top. |

### The pane

| | |
|---|---|
| **Tabs** | Session, Diff, Shell; Tab moves between them. Each session keeps its tab, its open file and its drawer. |
| **The terminal** | Claude Code's own keys. A click opens an underlined path beside the session, or an address in the browser; Ctrl+click shows a file in the file manager. A dashed underline: outside the session's folder. |
| **Copy and paste** | Select to copy; a right press pastes (with Shift where the program uses the mouse). |
| **Subagents** | A strip under the terminal names each one with its state; a press shows what it did. |
| **Diff** | The files the session touched, then the folder's other changes, against `HEAD`. |
| **The session alone** | `f`: the session takes the window. ↑ ↓ there, or Ctrl+Tab from anywhere, opens a small box to choose another. |
| **Shell drawer** | ``Ctrl+` `` or Ctrl+Shift+S: your login shell under the session, in the folder Files shows; «+» opens a second. |
| **Shell tab** | A whole-pane shell of its own, kept as it is while you move between tabs. |

### Files and Artifacts

| | |
|---|---|
| **Files** | The session's folder, live. A press opens a file beside the session, its changed lines marked; `e` gives it the window; the copy icon takes its whole text. |
| **A line's menu** | A right click: Open, Show in the file manager, Open with the default program, Copy path, Copy relative path. Nothing in it writes. |
| **Worktrees** | The branch icon lists the repository's worktrees and the other checkouts the session worked in; Files and Diff follow the one chosen. |
| **Artifacts** | The pages the session published, those of the claude.ai artifacts connector included; a press opens one in the browser. |

### Around them

| | |
|---|---|
| **Top bar** | The window's own: drag it to move. The mark opens About; the person icon opens the account's menu. |
| **The notice** | A line in the top bar names a session that needs you or is ready, for about six seconds, with a soft tap; a press opens it. With the window behind, a desktop notification instead. |
| **Key menu** | The keys at the window's foot. Its arrow hides it; the lower edge shows it again. |
| **Panels** | New session, history, settings, help and About take the pane's place. |
| **Fullscreen** | F11. The window opens again as it was left: its size, maximised or fullscreen. |
| **The look** | Colour only where it means something: orange needs you, green ready, the accent working. The file icons are one grey. |
| `ADE_SHELL_FRAME=system` | Brings the desktop's title bar back. |

## Run from source

    python3.14 -m venv .venv
    .venv/bin/pip install --only-binary :all: -c constraints.txt -e '.[test]'
    .venv/bin/haides

From source the window opens in a browser (Google Chrome's app mode when it is there). `docs/development.md` says
the rest: what it needs, the demo with made-up sessions, the checks, the packages. An optional layer, a separate
Python package installed beside the app, can add facts of its own to each row; `docs/architecture.md` describes its
seam.

## Documents

| document | what it holds |
|---|---|
| `docs/guide.md` | the window, by what you want to do, with pictures. |
| `docs/sessions.md` | the `claude` commands HAIDES runs, what it remembers and where, what it never does to a session. |
| `docs/security.md` | what HAIDES defends against and how, what it does not, and how to report a problem. |
| `docs/architecture.md` | the layers, the adapters, the pushed state, the command table, the page, the desktop window. |
| `docs/development.md` | the run from source and the fake app, the checks, the guard, the packages and their smokes. |
| `docs/site-films.md` | the site's two films and its pictures, and how a film is swapped. |
| `CHANGELOG.md` | the notable changes of each version. |

## Contributing

Bug reports and ideas: open an issue. For a change larger than a fix, open an issue first, so the change and its tests can be agreed before the work; `docs/development.md` says how to run the app and its checks. A security problem is reported privately, as `docs/security.md` says.

## The name

HAIDES is the ancient Greek spelling of Hades (Αἵδης, *Haídēs*), long read as «the unseen one»: it keeps watch over the
sessions you can't see.

## Licence

HAIDES is licensed under the GNU Affero General Public License, version 3 (`AGPL-3.0-only`): the text is in
`LICENSE`, the copyright line and the attributions in `NOTICE`, and the third-party software it carries, with its
licences, in `THIRD_PARTY_NOTICES.md`.

HAIDES is an independent open-source project. It is not affiliated with, endorsed by or sponsored by Anthropic.
Claude and Claude Code are trademarks of Anthropic, PBC.

## Trade marks

The name HAIDES and the HAIDES logo are reserved. As section 7(e) of the licence allows, it grants no right under
trademark law to use them: a modified version is distributed under another name and another logo.

<br>

<div align="center">

<hr width="50%">

<img alt="HAIDES · Αἵδης, the unseen one" src=".github/assets/banner-light.svg#gh-light-mode-only" width="30%">
<img alt="HAIDES · Αἵδης, the unseen one" src=".github/assets/banner-dark.svg#gh-dark-mode-only" width="30%">

**Every session, in one window. HAIDES keeps watch over the ones you can't see.**

<sub><a href="#install">Download</a> · <a href="https://asynchronousx.github.io/HAIDES/">Website</a> · <a href="CHANGELOG.md">Changelog</a></sub>

</div>
