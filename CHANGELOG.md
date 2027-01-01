# Changelog

The notable changes of each version, in the form of [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Added

- A link in a Claude Code session shows by its text alone, opened with Shift+click, where the address stood after it. It
  holds for every session that runs when it is opened in HAIDES, also one that was started before. A stopped session
  opened from the list shows the address until it is opened again.

## 1.0.1 — 1 January 2027

HAIDES opens on macOS 27. In a session, Shift+Enter starts a new line and a link says where it leads.

### Fixed

- HAIDES opens on macOS 27. That system does not show the app the connection of its own window, and HAIDES, which serves
  nobody it cannot name, refused the window; now it asks the system's `lsof` whose the connection is.
- Shift+Enter in a session starts a new line without sending the message; before, the message was sent as well.
- A link that a program prints under words of its own says where it leads while the pointer rests on it: the address as
  the browser will read it. Shift+click opens it also where the words look like a file or a version (`README.md`,
  `v1.0.0`); before, those words were taken for a path, and the link could not be opened.

## 1.0.0 — 27 December 2026

Every coding CLI in one window, on Linux, macOS and Windows.

### Added

- HAIDES for macOS on Apple silicon (`.dmg`, `.zip`) and for Windows 11 (an installer that needs no administrator,
  `.zip`), beside the Linux packages. They carry no signature from Apple or Microsoft: the README says what to press
  at the first opening.
- On a Mac the app's menu has «Settings…» (Cmd+,), «New Session…» (Cmd+N) and Help, and a file is shown «in Finder»;
  on Windows, «in File Explorer».
- Codex, OpenCode, Antigravity, Pi and LangChain's Deep Agents Code (`dcode`; Linux and macOS) beside Claude Code:
  their sessions stand in the same list, say their state in the same words and turn orange for the same reason. HAIDES
  offers the ones that are on the computer, and runs nothing of them until you add them.
- A CLI that is not on the computer has its maker's own install line for your system, with a copy, and a link to the
  maker's page. HAIDES runs none of them; the CLI appears in the form by itself once it is there.
- Any other coding CLI, by one small file that says how it is started, how it tells its state and which models it has:
  `docs/your-cli.md`, and `haides --check-cli <name>`, which says line by line what works.
- The model of every CLI is chosen in New session, always at the same place. HAIDES asks the CLI which ones it
  reaches, your own model server's among them; a long list has a search and shows the last ones used first; «Auto»
  says which model it stands for where the CLI tells it. `haides models` and `haides start --model` do the same.
- One session leads the others, on other CLIs, other models and other accounts of yours. Press Cerberus, the hound
  with three heads, over that session: the first time he says what it means and asks for a second press. The first
  words of a prompt then stand in its input line: end the sentence with what you want done. Nothing is sent before you
  press ↵. It gives the others work and reads their answers, starts, wakes, stops, restarts, hides, renames and groups
  them, puts one into its own window, and moves one to another account. It deletes nothing, signs nobody in or out,
  and does not touch the settings. An order is typed only into a session at rest, never where something is asked or
  where words of yours are unsent; permission questions stay yours. At most 20 orders are without an answer at one
  time. Deep Agents Code alone takes no part in it, neither leading nor led: HAIDES cannot read its answers.
- Settings says who leads the others: nobody, one you pick, or any, one at a time. With the last one you tell any
  session to run `haides lead` and what you want done, and it takes the lead with its first order, only in a turn that
  you began. «Stop leading» says which sessions finish their orders and how many orders were dropped; the session that
  led reads why it is over at its next command, and gives the lead back itself with `haides lead-off` when you say so.
- HAIDES asks you three things while a session leads: once before it goes on with your other accounts, once before it
  gives work to sessions that ask no permission, where their CLI says so, and before it wakes a session that you
  stopped by hand. Its line in the list is orange meanwhile and says what for;
  the menu under Cerberus takes a yes or a no. «Leading» in the filter shows the
  sessions of that work alone.
- Several accounts, each in a folder of its own: the box under the person icon shows every account of every CLI, with
  its plan where the CLI tells it, and says what a press does before you press. `add` gives Claude Code, Codex, Pi or
  Deep Agents Code one more account, and OpenCode one more sign-in beside those it keeps itself, among which «choose
  another sign-in» opens its own choice; «Add a CLI…» brings in a CLI that is on the computer, each signed in by the
  CLI's own login. A name is yours to give, or not: one without is «Claude Code 2». «Accounts» in Settings has the
  same lines: rename, sign in or out, switch, forget. Signing out is the CLI's own, asks for a second press, and says
  first which sessions and which terminals it reaches. Forgetting an account deletes nothing.
- With several accounts, one can be the default: «make it the default» on its page under the person icon, or in
  Settings. New session then begins with it in every folder; another one chosen there counts for that session. `haides
  start` with no `--source` uses it too.
- The same conversation under your other account: press the account's name over a Claude Code session and choose, or
  press the account under the person icon. It is the very same one, not a copy: one row, one history, there and back,
  with its name, its pin, its group and your shells. What it changed can still be rewound; its helpers' files, its
  list of tasks and everything it was started with go along, and what cannot be kept, words you typed and did not send
  among it, is said before anything happens. One at work asks first, under the account you pressed: which session it
  is, that it stops here and goes on there. A session of Pi goes on as a copy with the whole conversation, and the
  first one goes to the history. HAIDES never runs a conversation under two accounts at once: where something else
  started it, the row says so, and where it went on from an earlier point it has a row of its own.
- Groups: drop a session anywhere on another one's box, and the two stand under one line with a name. A press on the
  line folds it; it still says «needs you» and how many sessions it holds. A double press on the name renames it. «New
  session in <folder>» from a session in a group puts the new one in that group, under it.
- The list in your own order: drag a row up or down, or move the selected session with Alt+↑ and Alt+↓, or with the
  two arrows each row has in the edit mode. A row dragged among the pinned ones is pinned, and out of them unpinned. A
  new session still comes on top; `newest first` in the edit mode undoes the whole order.
- A small grey sign at the left of each session says which CLI it runs on, and one word says which account where a CLI
  has several. «Sessions» in Settings has four choices, each shown in a small picture: the sign, headings by CLI, a
  number, or neither.
- The list under one heading for each CLI, in the same order and with the same groups. A heading folds, and then says
  how many sessions it has; its sessions begin right under the CLI's sign, and only those of a group are stepped in; the
  headings are put in an order of your own by a drag or the arrows of the edit mode.
- A robot beside the lens (`a`) opens a row with the sign of each CLI: press one to leave its sessions out of the
  list, or to list them again. What you leave out stays out until you quit HAIDES; the robot is lit meanwhile, orange
  when a session left out needs you. The history has the same signs. «Only …» in the menu of a right click on a
  session leaves out those of every other CLI. The name of a CLI or of an account, typed in the filter, finds its
  sessions too.
- A session in a window of its own, beside the main one or on another screen: drag its row out of the left bar, or
  Ctrl (Cmd on macOS) and a press on its row, or the row's menu. One that sleeps starts there; one that cannot go out
  says why beside the pointer. Its row keeps its place, grey, and says «in its own window»; `b` in the
  main window or the icon in its bar brings the session back; closing it puts the session in the history, and asks
  first when the session is at work. It is in one place at a time, and nothing typed or dropped in one window reaches
  the session of another.
- A session in a Git worktree of its own, so that two can work on one repository side by side: off unless you ask for
  it, with `edits` in New session. The CLI makes the worktree; the row, Files and Diff follow the session there.
- New session says `with` which account it starts, and what its CLI takes; where nobody is signed in, the CLI's own
  login opens first and the session starts after it. `start anyway` is there for a CLI that works with a key of your
  own: HAIDES then asks for no sign-in on that account, and never sees the key.
- The window asks before it closes when a session would end with it and has something to lose; `haides --stop` names the
  sessions that ended with the backend.
- A session of another CLI than Claude Code that was closed while its CLI still asked something before it began,
  such as whether you trust the folder, is in the list again, «not begun yet»; a press starts it with the same first
  prompt. A start of Claude Code closed there does not come back: the window names it before it closes.
- After a session is hidden, a line says how it comes back, with «undo».
- «Working» in the filter, one line before the folders: the sessions that work, need you, or are ready, shown
  together; it says how many they are.
- Rest the pointer on a session and a small box says its whole name, its CLI and account, its state in words, its
  folder and its id. «Copy the resume command» in the menu of a right click gives the line that goes on with it in a
  terminal.
- How many sessions need you stands on the app's icon, and stays when the notice is gone: on the Dock, in the Windows
  taskbar, and on the Linux docks that show such a number.
- Markdown, SVG, CSV, TSV, JSON, HTML files and notebooks have a formatted view and their text; one icon, a right
  click or Ctrl+Shift+V goes from one to the other. PNG, JPEG, GIF and WebP files are drawn. Nothing in a file runs,
  and nothing is loaded from outside.
- A press on a file that HAIDES cannot show (a film, a sound, a PDF, a document, a font, an archive) opens it with
  your computer's own program. A program or a script is never opened by a press, whatever its name says.
- A right click on an opened file, or on a file's head in the Diff tab, opens the menu of its line in Files: its place
  in the file manager, the default program, its path. With text marked, «Copy» stands first.
- A line's number, in an open file or in the Diff tab: a press puts its place, `src/app.py:12`, in the session's input
  and sends nothing; with Shift, two lines give a range. Nothing is put in a session that waits for an answer.
- A file dropped on the session puts its path in the input, unsent; several at once, each its own.
- A click on `src/app.py:12-20` in a session opens the file, and so does one on a tool's line, `Update(src/app.py)`.
- While HAIDES loads, its mark and its name stand in the window's middle, and a gate builds itself round them out of a
  light mist, drawn in pixels. The picture belongs to the start screen and answers the pointer; it makes way for a session
  or a panel, and is back as soon as the start screen is. Now and then, and under the pointer, the mark turns into
  Cerberus, the hound with three heads: his orange eyes are sessions that need you. With «reduce motion» on everything
  stands still.
- The start screen says the folder and the CLI a new session would start with, and how many sessions need you. On a
  computer without Claude Code it names the coding CLI that is there, and one key adds it. «Sign in…» in the pane
  opens Claude Code's own login when no account is signed in.
- At a first start one line on the start screen offers to add the sessions that run outside HAIDES, all with one press;
  it asks once, and never somebody who updates.
- On macOS and Windows a newer release is said in the window, and a press opens its page.
- `c`, with the keys in the list, opens the menu under the person icon.
- `haides --help` and `haides --version`.
- A screen reader reads the session list: each session with its name, its state in words, its folder and its place,
  and the one the keys are on is followed. The session switcher, the filter and the history say a session the same
  way. A dot between two facts is heard as a pause, and each sign as a word.
- A screen reader finds its way in the window: each region and each edge that drags it by its name, the tabs as tabs,
  a menu by what it acts on, whether the list is folded, its filter open or its edit mode on. Each panel is a dialog
  with its name; Files is a tree.
- A screen reader reads the pane: each changed file with its counts in words and whether it is unfolded, a file's
  lines by what a press on their number does, the subagents and which one is shown, and what a card or a shell offers.
- A screen reader is told what changes by itself: a session that starts to need you, how many sessions the filter
  shows, the new place of a session you move, files that have loaded, a session that is open or could not be, and that
  the HAIDES backend is not reached.

### Changed

- The line of keys is now the quick commands, under the whole window: Ctrl+Q opens it as the keys go to the list, and
  Ctrl+Q, Esc or a press into the session closes it; closed, the session has the whole height. A small arrow in the
  window's lower right corner opens and closes it too. «Quick commands» in Settings keeps it always shown. Settings
  stands at the upper right, beside the person icon. Its entries stand apart by space alone.
- The help tells the keys in four short groups, each once.
- Settings, Help, the history and About close when their control or their key is pressed again, and what was there
  before is there again: the session with the keys, or the panel under it. The last line of each is a button, «esc
  close».
- What a coding CLI's session may do with `haides`: look and show. It can no longer start, stop, restart, wake, hide
  or delete another, nor read what stands in a session of another account. The one you let lead does more. `haides
  delete` is yours, in the window: a terminal cannot run it either.
- A command from outside no longer ends the session you are typing in, and a session that you stopped stays stopped
  until you say otherwise, also after HAIDES was closed and opened.
- A turn that fails, or whose program ends in the middle of it, is told too: «<name> failed». A session that finished
  while HAIDES was closed is «ready» once HAIDES is open again.
- Every notice makes the same one soft tap; a session that needs you made two before.
- The window is there at once, however long the conversations are, and a CLI that hangs or fails no longer keeps it
  from opening: it is told with its command, its error and the next step. A start that waits for a CLI says so after
  10 seconds and is given up after a minute, in words.
- ↑ and ↓ stop at a CLI's heading and at a group's name too; → opens it, ← folds it, ↵ does either. Folded, it hides
  all its sessions, the open one too, and its name is strong while that one is inside.
- The pages a session published stand in the line over it, after Shell: «Artifacts 7», with a menu that opens each in
  the browser. They have no section in the left bar any more: Sessions and Files have its room.
- A session that has no name yet shows the first eight characters of its id in place of its folder's name, which
  stands on the line below: several new sessions of one folder are told apart. A notice says both, «3cc41e53 in shop
  needs you», and renaming such a session opens an empty field.
- A session shown alone has its name at the top, and a double press there, or on the line over a session, renames it.
- A long branch name loses its middle and keeps both ends, in the Files head and in its list of worktrees; the whole
  name is under a resting pointer.
- A menu shows, at the right of a line, the key that does the same, as you set it: Pin `p`, Hide `d`, History `h`.
- One word for one act: a session is hidden, wherever the window says it, in its menu too, which said «Remove» before;
  «delete» is the other one, for good.
- Several accounts signed out are one line over the sessions, «2 accounts are signed out · open…», which opens their
  list.
- Esc ends a CLI's sign-in that runs in the pane, or press `cancel` over it.
- What is said at the bottom of the window has one look, and its colour tells what it is before you read it. Green, after
  a check: it worked, a sign-in above all, which said nothing before; «signed in to Codex» stands there until your next
  press or key, for you may still be in the browser. Red, after a trash: it is gone for good. The accent, with «undo»: it
  is hidden, and comes back. Yellow: a warning. The second press that forgets a session for good is asked for in red too.
- New session is one box, read from its top to `↵ start`: the folder, the account, what it should do, the model, and
  where it edits. Each has a value as it opens and a press changes it, so that words and ↵ are enough. The table of
  folders with its counts, the block «Another folder» and the command line at the bottom are gone.
- The folder in New session is the one of the session you were on. Its list has the folders you started sessions in, the
  latest first, and one field: what you type narrows them, and finds the folders of your home. At a first start the
  folders of your home stand there at once.
- A first prompt that you typed and did not send is still there when you open New session again.
- The past conversations of the folder, the sessions that run elsewhere and Claude Code's agent view stand behind one
  line of New session, «or resume one», which says how many there are and follows while it is open. Each past
  conversation has its CLI's sign.
- A session's row has no number any more, unless you choose it: how many sessions there are stands beside the word
  Sessions. A pinned session shows its pin before its dot, grey.
- The box to choose a session stands in the middle of the window, on the start screen inside its gate, and its marked
  line on a ground that comes apart into cells. It goes round: after the last session comes the first, and back. In it
  Ctrl+Tab goes one down and, with Shift, one up.
- Every coloured word of a session's row reads at 4.5:1 or more on the selected row too, in the four palettes, and the
  dot of a session at rest is easier to see. An imported palette keeps the hue of a colour that would not read, moved
  toward the text, where it became the text colour before.
- Edit mode says on a line of its own what the second press of the red trash does: how many sessions it hides, and how
  many of them it stops at work. The trash of one session at work says that it stops it.
- Every icon is a new sign made of small square cells, drawn for this app and sharp at every zoom. «Style» in Settings
  draws all of them as thin lines instead: `minimal`, where `retro` is the start. It works at once, nothing in the
  window moves, and `haides style` does the same.
- The words of the window's bars (Sessions, Files, the open session's name, Diff, Shell, its account) are larger, and
  the signs beside them never taller than the words' letters look: in a line short of room the numbers of the Diff go
  first, and the session's name keeps twelve letters.
- The state of a session stands alone at the right of its row, right under its dot; the counts of lines, and that it ends
  with the window, stand behind its folder. So every state ends on the same line, and the folder's name is whole wherever
  there is room. What needs you is orange, «ready» is green, the rest is quiet. What has no room goes as a whole.
- Remote typing is now «Remote typing and control». It typed keys into the session in front; now the session that leads
  gives the others whole orders with `haides tell`, and reads their answers. Its switch is the group of that name in
  Settings, and `haides keys` has gone.
- Whatever can be pressed answers the pointer the same way: its name and its sign take the accent colour together, and
  the sign grows a little.
- «Switch account…» is now «sign in as someone else».
- In a narrow left bar the pencil and the history stand behind three dots, in place of going away.
- The first group of a session's Diff, and the count on its row, hold the files its own file tools wrote. A file it
  only read no longer counts, and what one of its shell commands changed stands under «other changes in this folder».
- A file too long to show whole offers «Open outside». A press on a web link in a session says «opened in your
  browser».
- The command a first start asks for (to install, update or sign in to Claude Code) stands on a line of its own with a
  control that copies it, and is never broken inside a word, in the pane and in the list's bar.

### Removed

- «Coloured labels», the setting that drew labels in filled blocks. A settings file that has it is read whole, and the
  key goes at the next change; «Corners» stays.

### Fixed

- A session whose turn is over is no longer shown as working, also while a command it started runs on: it is at rest,
  and has the green mark until you look at it.
- A session of Claude Code whose turn is over while a program or a helper that it started runs on, and which goes on by
  itself after that, says «waiting», with a deep violet dot. It was shown as working for as long as that took. Its
  answer is «ready» first, «Working» leaves it out, and an order of the session that leads is typed there. The session
  that leads says «waiting» too, while an order that it gave has no answer yet.
- A session whose program was busy when it was shown draws its whole screen.
- On a screen of another scale (a second screen, or the system's scale changed while the app is open) a session and its
  shells count their columns again; the last ones ran out of the window at the right.
- A session that fails to start after some seconds says so, with the CLI's name and the reason, also when New session
  is closed.
- The font your system uses as its monospace stands in Settings' list of fonts, also where it is one file of several
  weights. A font that is set and not installed says so there, with the one drawn in its place.
- With the quick commands always shown, a message stands in their place and the session keeps its height: a row less
  while it stood made the coding CLI draw its screen twice.
- Where the line over the session is short, the notice of a command from outside the window keeps who gave it: «from
  build watcher» stands when the words before it have no room.
- A damaged list of sessions comes back as it was last written. One line of `keys.json` or `settings.json` that this
  version does not know no longer costs the others.
- A session brought here from another terminal, or woken after the computer was started again, keeps its name, and no
  longer says that it needs you.
- A key of your own on an act that cannot be taken back (forget all, hide all, delete) asks for a second press, as the
  mouse does.
- An imported palette never replaces another one of the same name: it gets the next free name.
- A computer whose clock is wrong for a while no longer empties the history. «Forget all» forgets what the history
  showed when you pressed it; a session hidden meanwhile stays.
- When the system has no room for another file watch, Files goes on too, and the watch comes back by itself.
- On Linux a middle press on an icon or a heading no longer writes the marked text into the session that has the keys;
  it pastes where you point, in a terminal or a field.
- On Linux a file copied in the file manager and pasted with Ctrl+Shift+V puts its path in the session or in the shell;
  nothing came of it, and nothing was said. With no text in the clipboard the message line says so.
- Ctrl+Q works while the menu under the person icon is open: the menu closes and the list has the keys.
- A press beside a session's text, on an empty place of the window, on the arrows that hide and show the list, or on the
  control that shows the session alone leaves the keys with the session: what was typed after it was lost, or acted on
  the list. So does the history, opened by its button and closed again.
- A key held down is one press: a `d` held too long hid one session after the other.
- In a window too narrow for the list, Ctrl+Q shows it; the keys went to a list that nobody saw.
- The ↵ that ends a rename no longer reaches the session behind it. While you compose a letter (Japanese, an accent on a
  Mac), ↵ and Esc belong to the letter: they start no session and keep no half a name.
- `haides` finds a session by the name you gave it, and what the window says of a session calls it by that name.
- A command that runs inside a CLI's sandbox is told to run outside it, so that a session of Codex can use `haides`.
- Esc in New session and in Settings gives the keys back to the list or to the session, whichever had them; closing a
  file leaves them with the session or the shell that had them.
- A Claude Code session whose folder was deleted can be hidden, stopped and removed; it came back to the list each
  time.
- The filter draws no caret while the pointer rests on one of the lines it offers, and `n more folders` says as many
  as it opens: sixty at most.
- A list that is scrolled keeps its place when the lines at its top are folded away or leave it.
- The line of keys lists those that work in the filter's line, in a rename, in an open menu and in a panel while the
  keys are there; it listed the list's, which do nothing there.
- With the edge peek, the left bar ends above the window's bottom edge; the last lines of Files stood under it.
- What the app read of a session's conversation leaves its memory when the session leaves the list.
- A line you change by hand in `settings.json` while the app runs is no longer written over by the next change in the
  window. A `settings.json` that is a link stays one: the file it leads to is written.
- Files lists a session's folder again when it was away for a while and came back; it stayed at «the session's folder is
  gone» until another session was chosen.
- A worktree you had chosen in Files and removed in a terminal gives way to the session's own at once, and Files says
  so; it said that the session's folder was gone, and the Diff tab that this was no repository.
- When the disk is full the window says that a new name, a pin or a group cannot be saved now. It stays as long as the
  app runs, and is saved as soon as there is room.
- The conversation that a `/clear` typed in another terminal left while the app was closed is in the history.
- `w` goes on to a session that needs you also when an open search leaves it out: the search closes.
- Hiding, stopping, restarting or deleting a session whose terminal holds words you have not sent, or hiding one with a
  program at work in its shell, says so first and goes ahead when you ask once more; they were gone with no word.
- A new file so long that only its beginning is read has no number of lines beside it; it had that of the beginning. A
  new file that is deleted while it is open says so; it said «no change against HEAD».
- What is refused says what to do next, and never the system's error number: a folder that is gone, a CLI that was not
  found, an act that does not apply to a session. A name that is refused stays in its field, to be mended.
- `Tab` with no session open leaves the start screen; it took it away for an empty pane.
- A name that holds the unseen signs which turn text round no longer turns the line that names the session.
- The Diff tab says when only a file's mode changed, and Files names the commit when no branch is checked out.
- With a contrast theme of the desktop the marked line of a menu or a list, and the button that ↵ would press, have an
  edge; they looked like the others.
- Ctrl+\ acts in the shell drawer when a script started the app in the background; the shell had inherited from the
  script to ignore it. Started with `nohup`, the app no longer hands that on to the programs in its terminals.
- What is typed right after a press on a session is in its input once it has opened, whole; the first letters were lost
  and the rest stood there as if it had been typed so. ↵ pressed too early sends nothing, and a session that may ask
  something first gets none of it: the message line says so.
- A click on another session opens it at once, also when it comes while the app reads its list. At times the pane went
  back to «Attaching…» for two seconds more, the oftener the longer the conversation, and a session that was asleep
  could stay asleep.
- A session open in another terminal is recognised where the environment exports `COLUMNS`.
- The command `haides` stays after an update of the rpm. The older package took it away once the newer one was in, and
  the app then started from the menu alone; an update to this version also brings back a command that was lost so.

## 0.1.1 — 22 December 2026

### Security

- Looking at a folder prepared by somebody else (an unpacked archive, a cloned project) could start a program under
  your account and, where Git LFS is set up, write and delete files in another folder. HAIDES shows what a session
  changed by asking git, and git obeys the settings kept inside each folder; some of them name a program. It took
  opening that folder in the Files switch, starting a session in it, or moving one there. Now git is asked in the
  repository the session works in, and in any other only when its settings can start nothing, and there without your
  own git settings. A folder that is left out is shown with its files, and the Diff tab says why it shows no changes.
  Please update.

### Fixed

- The keys go to the pane when a session starts, so that a question asked there, such as whether to trust the folder, is
  answered at once.

## 0.1.0 — 20 December 2026

### Added

- HAIDES: one window over Claude Code's background sessions: the list of the sessions started in the app or opened
  into it, each with Claude Code's own state, the sessions that need you marked, and those that finished while you
  were looking elsewhere marked «ready» until you open them, a restart of the app included.
- The selected session live in a terminal, with Claude Code's own keys, and beside it what it changed (the Diff tab),
  a live tree of its folder, the pages it published, its subagents and any file opened next to it.
- Start (with a model and an effort), stop, restart and delete from the window; hide, restore, forget and rename.
- A row keeps the name given in the app and its pin through `/clear` and `/branch`; the conversation left goes to the
  history.
- Pin a session («Pin» and «Unpin» in the rows' menu, the key `p`, a pin beside the trash in the edit mode): pinned
  sessions stay at the top of the list, the last pinned first, each with a small pin under its number, in the accent.
- Every listed session hidden at once from the edit mode: a red trash after the lens, pressed twice; each goes to the
  history, where it can be restored.
- A session open in another terminal brought over, and a session running elsewhere opened into the app.
- A fork of a session (`/fork`) made while the app runs joins the list as `<original> - Fork`, quietly; forks that
  already existed stay among the sessions elsewhere.
- The sessions open when the app or the machine stopped come back asleep in the list, and wake on a click.
- A drawer under the session with the person's own login shell, in the folder the Files tree shows.
- Each session keeps its own tab, open file and shell drawer across a switch and across starts; «Resume where I left»
  brings back the window as it was left.
- Every action one command of one table, which another program reaches with `haides <command>`; typing into a session
  from outside only while the person's Remote typing switch is on.
- Palettes (four built in, more imported from a GNOME Terminal profile or a file), the font, the size, the zoom and
  the corners; the key map; desktop notifications while the window is hidden.
- What is missing said in the window, with the command that fixes it: Claude Code absent, too old, or signed out.
- A desktop window of its own over the same backend, packaged as an AppImage, a deb and an rpm.
- The licence, the GNU Affero General Public License, version 3 (`AGPL-3.0-only`, `LICENSE`), with the name and the
  logo reserved, a `NOTICE` and the third-party notices generated from the pinned dependencies' own files
  (`THIRD_PARTY_NOTICES.md`); all three ship in every package.
- The app's icon set (hicolor 16 to 512 and scalable, a symbolic icon), in the three packages and the window.
- A user's README and a guide with pictures (`docs/guide.md`), the pictures made by a script from the fake app.
- The filter (`/`, or the lens) narrows the list as you type and, opened with nothing typed, offers the folders the
  sessions run in: a press shows one folder's sessions alone, and with more than six folders one line unfolds the rest
  and folds them back.
- «New session in <folder>» in a row's menu: one more session in that row's folder, in one press.
- A check for a newer release when the window opens, switched off in Settings; nothing is downloaded unless you press
  install.

### Changed

- One name, `haides`, wherever a person or the system sees one: the command, the folders (`~/.config/haides`,
  `~/.local/share/haides`, `$XDG_RUNTIME_DIR/haides`), the log `haides.log`, the autostart entry `haides.desktop`, the
  icons and the packages' files (`HAIDES-<version>-x86_64.AppImage`, `HAIDES_<version>_amd64.deb`,
  `HAIDES-<version>.x86_64.rpm`). A source install keeps its old command `ade` until `pip install -e .` runs again.
