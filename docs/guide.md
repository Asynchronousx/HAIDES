# Guide

A walk through the HAIDES window, by what you want to do. Every picture comes from the app's own test fixture: the
sessions, folders, branches and lines in them are made up, and the terminal in them is a stand-in that echoes what
is typed. None of them is a screen of a coding CLI itself.

## First start

HAIDES runs your own coding CLIs, so at least one of them must be installed and signed in with your own account; HAIDES
has no account of its own.

- **Claude Code** is looked for at every start, and every 30 seconds while something is wrong. When it is missing,
  older than the oldest version HAIDES supports, or signed out, the list's bar and the pane say so with the one
  command that fixes it. The control beside the command in the pane copies it whole. With no account signed in, «sign
  in…» under it opens Claude Code's own login in the pane. A Claude Code that is there and fails is told with its
  command, its error and the next step. Several accounts signed out, of any CLI, are one line in the bar that counts
  them. «open…» in it, as in the line of one alone, opens the list of accounts, as `c` does. Behind a company's LLM gateway, a first session may end
  at once with «No LLM gateway: session stopped». Claude Code runs its sessions through a background service of its
  own, and that service was started earlier by a program that had not your gateway's settings. Run `claude daemon stop
  --keep-workers --any` in a terminal (it leaves the sessions running) and start the session again.
- **Codex, OpenCode, Antigravity, Pi and Deep Agents Code** are offered when they are on this computer. Nothing of
  them runs until you add them; then they join with the account they already have here. For one that is not here, «Add
  a CLI…» under the person icon shows its maker's own install line for your system, with a copy, and a link to the
  maker's page. HAIDES runs none of these lines; the CLI appears in the form by itself once it is there.
- **Deep Agents Code** (`dcode`, by LangChain) is offered on Linux and macOS: its makers do not officially support it on
  Windows. It is a heavy one: each open session was seen to take about 490 MB of memory, in three programs. HAIDES can
  open a session of it again once its model has named the conversation, right after the first turn; one that ended
  before is found inside it, with `/threads`. A picture goes in by dropping its file on the session; one from the
  clipboard (Ctrl+V) it takes on macOS alone. In a folder of settings that is new to it, it asks a few questions
  before it takes the first prompt, and the row reads «at rest» meanwhile.
- **Another CLI** joins with one small file, and `haides --check-cli <name>` says line by line what works:
  [Make your CLI work in HAIDES](your-cli.md).

A CLI that hangs, fails or is missing never keeps the window from opening: it says what is wrong and what to do next,
and your list stays. A start that waits for a CLI says so after 10 seconds, and is given up after a minute, in words.

Whenever no session is selected, the pane shows the start screen: the mark, the name, then New session (`n`), Resume
where I left (`↵`, with the last session's name) and Settings (`,`). Each line is a key and also takes a click. New
session says at its right the folder and the CLI it would start with, as its panel opens. With no session at all the
same screen shows New session and Settings: press `n` (or the `+` beside the Sessions head) to start the first
session. While the list is not shown, a fourth line, Choose a session (`↑↓`), opens the session switcher; it says how
many sessions need you, when some do.

While HAIDES loads, its mark and its name stand in the window's middle, and a gate builds itself round them out of a
light mist, drawn in pixels; when HAIDES is there first, the rest of the gate comes in half a second. The picture belongs
to the start screen and answers the pointer. It goes on when you show or hide the list, makes way for a session or a
panel such as Help, and is back as soon as the start screen is. Where the window has little room, beside the list for
example, the mist stands without the gate. Soon after the start the mark turns into Cerberus, the hound with three
heads, for five seconds, then again now and then, and under the pointer at any time; an orange pair of his eyes is a
session that needs you, up to three. With «reduce motion» on in the system everything stands still, and with «Style» at
«minimal» in Settings the mark and the name stand there alone.

At a start the mark stands in the window's middle from the first moment on, and the start screen keeps it there, with
the name and the lines under it, whether the list is shown or not. Only a window too narrow beside the list, or
too short, moves it, just enough for the screen to stay whole.

Leaving a session keeps its tab (Session, Diff or Shell), its open file and whether its shell's drawer was open;
picking it again brings them back, the same shell still running. A Shell tab or drawer whose shell has ended comes
back with its words, and ↵ or a click starts a new one. Resume where I left brings back the last session the same way;
when the window opened on the session alone, it also brings back the bars that were shown, at the widths you left.

## The list and what its marks mean

![The window: on the left the list, eight sessions of six coding CLIs, two of them in orange, and under it the folder's files; on the right the selected session's terminal](images/window.png)

The left bar has two sections: Sessions and Files. Each takes the height its rows need and, when they
need more than the bar has, an equal share. The line between the two drags (a double press balances them again),
and a section's label folds it. The room that is left goes to the lowest open section: with Files folded
its label stands at the bar's bottom, and with Sessions folded Files comes up.

The row under the pointer, in each of the two sections, stands on a quiet petrol band across the bar, its name and its
sign in the accent colour; the selected session and the open file keep their own look. Whatever else can be pressed
answers the pointer the same way: its name and its sign take the accent colour together, and the sign grows a little.
What is open already stays as it is.

Each row of Sessions shows a session's name, and under it its folder. At the right stands its dot, and right under the
dot its state as its CLI reports it: working, waiting for your approval, asking a question, or «waiting» for what it
started itself; a session at rest shows its folder alone, its grey dot saying it waits for you. The words that ask
something of you have the colour of their dot, all others are quiet. In a narrow list the folder's name is cut first,
never the words that need you. Until a session has a name, from you or from its CLI, the first eight characters of its
id (`3cc41e53`) stand there. A session that needs you has an orange dot and words such as «needs approval»; the head
counts them («2 need you») and `w` jumps to the next one; where an open search leaves it out, the search closes. A
working session's dot is the accent colour, whole, with a soft halo that breathes slowly; an idle dot is a quieter
grey; an orange dot glows. A session whose turn ended while you were looking at another one shows a green dot, lit and
still, and the word «ready»: it turns grey again as soon as you open it, and `ready` typed in the filter shows those
sessions alone. A session that finished while HAIDES was closed is «ready» once HAIDES is open again, and a notice
says so; one that was «ready» and not opened before you closed it is «ready» again, without a notice. A session whose
turn is over while a program or a helper that it started runs on says «waiting» under a deep violet dot whose halo
breathes like a working one's: something runs, nothing is asked of you, and it goes on by itself once that has ended.
Its answer is «ready» first, like any other. Claude Code's list calls it working all the while; HAIDES reads in the
session's own record that the turn is over. The [session that leads the others](#one-session-leads-the-others) says
«waiting» too while an order that it gave has no answer yet: no notice tells you that it finished before the last
answer is in. A turn that fails, or whose program ends in the middle of it, is told too: «stopped on an error». The
selected row carries a marker in the accent colour. The counts behind a folder (`+80,−48`) are the lines added and
removed in it; «ends with the window» there, where the list has room for it, says that nothing keeps that session once
HAIDES is closed.

A small grey sign at the left of each session says which CLI it runs on, with one CLI too. Where a CLI has several
accounts, the sign says which CLI and one word says which account («work»): over a session, in New session, and at the
head of its sessions when the list stands by CLI; on a row, the pointer resting there says it. «Sessions» in the
settings puts a number in the sign's place, or nothing, or sorts the list by CLI. How many sessions there are stands
beside the word Sessions, and in its hint where the bar is too narrow for it. Rest the pointer on a session and a small
box beside the list says the rest: its whole name, its CLI and account, its state in words and since when, its folder,
its id, and what started it where that was not you.

The person icon in the top bar is the place for the coding CLIs and their accounts (`c` with the keys in the list):
[which ones there are](#accounts), how each is signed in, and one more. To see the sessions of one CLI alone, use the
robot's row of signs, below.

The list holds the sessions started from the window, the ones you opened into it, and those started or resumed from
Claude Code's agent view. Once opened, that view keeps the row «Agent view» at the top of the list, «Background
sessions» under it; press it (or ↑ from the first session) to go back to it. A session started in a plain terminal
shows «Open in another terminal»: type `/bg` there and it moves here. Rename a session by a double press on its name.
Edit mode (`m`, or the pencil) hides sessions, one at a time with the trash on a row or all at once with the red trash
after the robot (each pressed twice); a hidden session stays its CLI's and is listed in the history (`h`, or the
clock), where it can be restored or forgotten. Each has its CLI's sign there, and the same row of signs leaves some
out; «forget all» is there only while every one is listed. Where the bar has no room for the pencil and the clock,
three dots after the robot open a small menu with both.

Press a session's row, or ↵ on it, and type at once: what you type while it is still opening stands under «Attaching…»
and is in its input as soon as it is there, unsent. A session that may ask you something first gets none of it, and the
line at the foot says so.

After a session is hidden, a line at the foot names it and says how it comes back; «undo» in it does so at once.
Whatever is said there has that look, and its colour tells what it is: the accent, it is hidden and comes back; green,
after a check, what you did worked; red, after a trash, it is gone for good; yellow, a warning or a question.
Several hidden one after the other are counted there, and each press brings back the last. The line goes after eight
seconds, not while the pointer is on it.

The robot beside the lens (`a`) says which CLIs the list shows. It opens a row of signs under the heading, one for
each CLI, whatever accounts of it there are. Two CLIs or more without a drawing of their own share the last sign,
three dots, whose hint names them. Press a sign to leave its sessions out, those of all its accounts, and again to
list them; leave out the last one too and the list says so, with «list all» beside it. A listed sign is as bright as
the names; one left out is grey with a stroke across it, and has an orange dot while one of its sessions needs you: «n
need you» goes on counting every session. Press the robot again to close the row: what you left out stays out until
you list it again or close HAIDES. The robot is then in the accent colour, orange while a session left out needs you,
and its hint says which CLIs are left out. Sessions are moved as ever meanwhile; those left out keep their places. By
the keys, ← and → move over the signs, space or ↵ presses one, Esc goes back to the list with the row open, and `a`
among the signs closes it. After the signs stand, faint, the CLIs you do not have in HAIDES: a press opens the form
that adds one, or says how to get it. «add», at the right end of the row, opens the same form. In a narrow bar the
signs go on under the first ones.

The control before «add» puts the list under one heading for each CLI, or for each account of a CLI that has several
there, with one CLI too: «Sessions» in the settings, «by CLI», is the same switch, one list at first. A heading has the CLI's sign, its name, its account, or that one's number, where there are several (where one
of a CLI's headings has no room for all of that, each of them has the sign and the account alone); press it, or stand
on it with ↑ ↓ and use ← and →, to fold and unfold it. Folded, it hides all its sessions and says how many they are;
with the open one among them its name is strong. It goes on saying «needs you», and a press on those words opens the
session that waits. The order is the one you have in one list, drawn heading by heading: the pinned sessions first,
then as you moved them, then the newest first. Sessions and groups are moved, made and pinned there as in one list,
and a session stays under its own heading. A group with sessions of two CLIs stands under both, each part with its own
sessions; it is one group, so what you do to a part is done to all of it. Drag a heading by its line, or press its
arrows in the edit mode, to put the CLIs in an order of your own; the robot's signs follow it. A second press on the
control, or «Sessions: one list» with a right click on a heading, takes the headings away. The same menu starts a
session on that CLI.

The filter (`/`, or the lens) narrows the list as you type. Opened with nothing typed, it first offers «Working», the
sessions that work, need you, or are ready and not looked at yet (not those that are «waiting»), then the folders the
sessions run in, each with its count: press one (or reach it with ↓ and press ↵) to see its sessions alone; it then
stands in the line, and what you type narrows inside it. ⌫ in the empty line, or a press on it in the line, shows every
session again; Esc closes the filter. «Working» is there while some of the sessions are active and some are not; the
session you open under it stays in the list while it is selected, at rest too. «Leading» stands beside it while [one
session leads the others](#one-session-leads-the-others). Two folders of one name are told apart by their parent. With
more than six folders the last line of the offer, `n more folders`, unfolds the others, sixty at most, with one press
(or ↵); the same line, now `fewer folders`, folds them back; closing the filter folds them too. Words typed find a
session by its name, its folder, its state and, with several, the name of its CLI or account.

Pin a session to keep it at the top of the list: right-click its row and choose «Pin», press `p` with the row
selected, or press the pin beside its trash in the list's edit mode. Pinned sessions stand above all the others, the
last pinned first, each with a small grey pin before its dot. «Unpin», or `p` again, puts the session back in its place.
Hiding a session ends its pin.

A new session comes on top. To put the list in an order of your own, drag a row up or down: the others make way, and it
stays where you let it go; Esc while you hold it puts it back. Without dragging, Alt+↑ and Alt+↓ move the selected
session by one place, and in the edit mode the two small arrows at the end of each row do the same. A row dragged above
a pinned one is pinned too, and one dragged below the last pinned one is unpinned: the small pin before its dot says
so before you let go. The arrows and the keys stop at that border. While a filter shows only some of the sessions, none
can be moved. Once you have moved one, `newest first` under the list in the edit mode puts every session back where its
start puts it; the pinned ones stay on top.

To put sessions together, drop one on another: the other's box lights up at once, and letting go there makes a group
of the two, with its name ready to type. Between two rows the held one moves to that place instead. A press on the
group's line folds it to that one line, which still says how many sessions it holds and «needs you»; it hides them
all, the open one too, and its name is strong while that one is inside. A double press on the name renames the group.
Drag a row in or out of a group, drop it on a folded one to put it in, or drag the group's line to move them all. A
right click on a session offers «Add to a group» or «Take out of the group»; one on the group's line, Rename, Pin and
Ungroup, which leaves every session in the list.

A `/clear` or a `/branch` typed in a session keeps its row, and the row keeps the name you gave it and its pin. The
conversation it left goes to the history under that name; `/resume` typed in the session is the way back to it while
that session runs, and ↵ in the history once it has ended.

Type `/fork` in a session and Claude Code's copy of the conversation joins the list as `<name> - Fork` within a second
or two, while you keep working in the original. Rename it as any row; the name you give stays. A fork made before the
app started is not taken: it is listed with the sessions that run elsewhere.

A right click on a session opens a small menu: Pin, Rename, «Copy the resume command», «Add to a group» (or «Take out
of the group»), Hide, then «New session in <folder>» and History. «Copy the resume command» copies the line that
goes on with the session in a terminal of your own. «New session in <folder>» starts one more session in that row's
folder in one press, with no first prompt and the model and effort last chosen; from a session in a group the new one
stands in that group, under it. With the sessions of several CLIs in the list, «Only …» leaves out those of every
other CLI and opens the row of signs; while one is left out the entry lists all of them again. On the «Agent view» row
it offers Remove, New session and History; on empty room of the list under its last row, New session and History.
Hide asks twice: after the first press the entry reads «again to hide · esc cancel», and a second press within five
seconds hides the session as its trash does: it is listed in the history. Remove takes the «Agent view» row away, in the
same two presses. With the keys in the lists,
the Menu key or Shift+F10 opens the menu of the row under the pointer. A right click never selects a session. In any
menu, a line that a key does too shows that key at its right.

## The terminal

The selected session is attached in the centre and behaves as in a terminal: its commands and keys are its CLI's own,
typed by you. Press ↵ in the list to type in it; `Ctrl+Q`, from anywhere, gives the keys to the list and opens the
[quick commands](#the-quick-commands). One line takes the accent colour where the keys are: under the tabs for the
terminal or a panel, the drawer's top edge for its shell, a field's own box while you type in it; none in the list. A
control or a drag handle under the pointer also takes it.

In the terminal every key but the window's few chords is the CLI's: Esc interrupts it, Shift+Enter starts a new line,
Ctrl+C is its own. On Windows, Ctrl+V and Ctrl+Shift+V paste, as in that system's own terminals. A path or an address
the terminal underlines while the pointer rests on it opens with a click: a file of the session's folder beside the
session, an http address in your browser, and the message line says «opened in your browser». In a tool's line, such
as `Update(src/a.py)`, the link is the path between the brackets. A link a program prints under a text of its own (the
text may differ from the address) says where it leads while the pointer rests on it, and opens with Shift+click only.
Where that text is itself an address, the address you read is the one that opens. Claude Code shows its links so; in a
stopped session opened from the list it writes the address after the text until you open the session again. A path
written from a folder directly under the session's folder is found too, when exactly one such folder holds it.
Ctrl+click an underlined file to see it in its folder in your file manager, the file selected. A path outside the
session's folder that exists is underlined as well, with a dashed line instead of a solid one: a click on it, with or
without Ctrl, shows it in its folder in your file manager, and the message line says «outside this session's folder:
shown in the file manager» (on a Mac «in Finder», on Windows «in File Explorer») until the next key or pointer press.

Each CLI draws its own screen, in colours of its own. OpenCode paints a ground that is nearly black; its theme `system`
leaves the ground to HAIDES and takes HAIDES' colours: type `/themes` in it, then choose `system`. It holds for all of
OpenCode's sessions.

On Linux, Ctrl+V with a picture in the clipboard goes to the CLI, which takes the picture in its own way. Claude Code
answers «no image in clipboard» when its background service was first started without a screen, over ssh for example;
the picture's file dropped on the session goes in all the same.

![The session alone, taking the whole window](images/session-alone.png)

`f`, or the control at the right of the tabs' line, gives the session the whole window under the top bar, as a session
in a terminal of its own; help and the way back stand at the bar's right, and the same key brings the list back. Its
name stands at the top; press it twice to rename the session there, or on the line over the session. There, ↑ or ↓ (the
keys outside the terminal) opens a small box in the middle of the window, on the start screen inside its gate, with the
sessions as the list has them. The marked one stands on a ground in the accent colour that comes apart into cells at its
right; the one you are in keeps its bright name. ↑ ↓ move the mark, and go round from the last session to the first and
back; ↵ or a click chooses, Esc or a press outside closes the box. Ctrl+Tab opens it from anywhere, and so does the start
card's fourth line, «Choose a session»; pressed again it goes one session down, with Shift one up.

In the session alone, with the edge peek on, the pointer resting at the window's left edge shows the list over the
session; the arrow at the end of its head, «Keep the left bar», keeps it beside the session, and `f` folds it away
again.

The window has no title bar of the desktop's: its top bar holds the mark, the notice and, at the right, Settings and
the account's icon beside the desktop's own controls; drag the bar to move the window. F11 puts it in fullscreen and
brings it back. It opens as it was left: its size, and whether it was maximised or in fullscreen. Started with
`ADE_SHELL_FRAME=system` in its environment, it takes the desktop's own title bar back.

Select to copy; a right press pastes (with Shift where the program uses the mouse), and so does Linux' own middle press
with the marked text.

**In a window of its own.** A session can be shown in a window that holds it alone: its name, its state and its
terminal, for a second screen or beside the others. Drag its row out of the left bar and let it go, anywhere to the
right or outside the window (Esc takes it back). A session that sleeps starts in its window. One that is open in another
terminal, on its way to another account, or whose folder is gone stays: the frame under the pointer says why. Or hold
`Ctrl` (`Cmd` on macOS) and press its row, or choose «Open in its own window» in the row's menu; there «Bring it back»
takes it back. Neither of the menu's two has a key until you give it one. It is in one place at a time. Its name dragged
from its window onto the list brings it back too, and it goes on working. In the main window its row stays where it is,
grey, with an arrow that leaves a box in place of its dot and «in its own window» beside its folder, and its Session tab
says «Open in its own window»; ↵ there brings that window to the front, `b` brings the session back, and Diff, Shell and
Files go on working. In its own window every key is the session's but the window's chords: `Ctrl+Q` moves the keys to
the icon at the right of the bar, an arrow into a box, where ↵ brings the session back and Esc returns to the terminal;
Ctrl +, − and 0 zoom every window. A file's link opens in the main window. Closing that window puts the session in the
history, as Hide does: the history's search finds it by name or folder, and ↵ there starts it again with its whole
conversation, in the main window. A session at work asks first, in its window's bar («again: stops it, hides it»): close
it a second time within five seconds, or press Esc to keep it. With words typed in it and not sent, or a program at work
in its shell, the session comes back to the list instead and runs on. The windows close with the main one, and then
every session stays in the list for the next start. In a browser there are none.

**The notice.** A line in the top bar names a session that needs you, is ready or has failed, for about six seconds,
with one soft tap, the same for all; a press opens it, in its own window when it has one. With the window behind, a
desktop notification comes instead. There is none for a session whose own window is in front; one whose window stands
behind is told, and marked «ready», like any other. It never takes the keyboard. How many sessions need you stands on
the app's icon too, until none does: on the Dock, in the Windows taskbar, and on the Linux docks that show such a
number.

**Brought from elsewhere.** «or resume one», in New session, has the Claude Code sessions started outside HAIDES: ↵ adds
one to the list, and «bring it here», pressed twice, closes one in its terminal and goes on with the same conversation in the
window. On Windows HAIDES cannot close it there: type `/bg` in that terminal and the session moves here. The sessions
that were open when HAIDES or the machine stopped come back asleep and wake on a click. At a first start one line on the
start screen offers, once, to add all the sessions that run outside HAIDES (`Tab` goes to its two answers); one that is
open in a terminal opens here once it is closed there.

## Accounts

The person icon opens a small box. With one account it says how your CLI is signed in, shows the address when you press
«show the address», and has what can be done about the account. With no account signed in the icon carries an orange
dot.

With several accounts the box shows every account of every CLI at once. A CLI with several has a line of its own, its
accounts under it; one with a single account is one line. A tick stands at the account of the session in front. At the
right of an account stands what is out of the ordinary («signed out», «not on this computer», «your own key»), else
`default` and the plan it is on, which Claude Code tells and the other CLIs do not. Under its CLI's line an account that
nobody named is called by its plan, else by its folder's name. The line at the foot says, before
you press, what a press would do where the pointer or the keys are:

- **another account of the CLI in front**: the open session goes on with it (Claude Code and Pi,
  [below](#the-same-session-on-another-account)); where a session cannot be moved, New session opens with that account;
- **an account of another CLI**: New session opens with it;
- **one that is signed out**: its CLI's own sign-in opens in the pane;
- **the three dots** at the end of a line: that account's own view, with all that is told below;
- **`add`** beside a CLI: one more account of it;
- **«Add a CLI…»**, under them all: another coding CLI.

By keys, ↑ ↓ go from line to line, ← → along one, ↵ presses, Esc goes back or closes the box.

«Accounts» in Settings has the same accounts in the same order; a press, or ↓ and ↵, opens a line in place. There, and
in an account's own view in the box, the same can be done:

- `rename`: a name of up to 40 characters, or none. An account without a name is called by its CLI and a number,
  «Claude Code 2»; the first of a CLI has none. The number stays the account's while it is there. Two accounts of one
  CLI cannot have the same name. Renaming moves no folder and stops no session.
- `make it the default`, with two accounts or more: New session begins with that account in every folder, and so does
  `haides start` without `--source`. Its line says `default`; `no longer the default` takes it back.
- `sign out` runs the CLI's own sign-out for that account, after a second press within five seconds. The words before
  it say what that means: for the account a CLI has on this computer anyway, you are signed out in every terminal that
  uses it, not only in HAIDES; and sessions of it that are open may stop until you sign in again. The account, its
  sessions, its folder and its conversations stay. Antigravity and Pi have no line that does it: sign out inside a
  session of theirs, with `/logout`; in one of Deep Agents Code, which keeps a key for each provider, with `/auth`.
  OpenCode asks which of its sign-ins to end, in the pane.
- `sign in` or `sign in as someone else` opens the CLI's own login in the pane. What you type there goes to the CLI,
  and HAIDES writes it to no file and no log. Esc, or `cancel` over the pane, ends a sign-in and gives the pane back;
  in Pi and in Deep Agents Code, Esc is the program's own there: press `cancel`. An account added a moment ago goes
  away again when you leave its first sign-in before anybody is signed in; one whose sign-in failed by itself stays,
  «signed out», and the line at the bottom says why in the CLI's own words. `sign in as someone else` puts another
  sign-in in this one's place: to keep both, add an account. OpenCode has `add another sign-in` and `choose another
  sign-in` instead: none takes another's place, and leaving either by Esc changes nothing.
  One that worked says so in the same line, in green: «signed in to Codex», once its CLI says that somebody is; of
  OpenCode, which cannot say, «the login for OpenCode is done». It stands there until your next press or key.
- `forget`, on every account but the first, takes the account's sessions out of the list after a second press. It signs
  nobody out and deletes nothing.

### The same session on another account

The line over a session says which account it runs on, at the right. Where you have two accounts or more of Claude Code,
or of Pi, that name is a control: press it (or reach it with Tab, then ↵) and choose the account the session goes on
with. A press on that account under the person icon does the same. In a narrow window the session's name keeps at least
twelve letters. What gives way for it, in this order: the Diff's numbers, the account's words, then its sign.

- **In Claude Code it is the very same conversation, not a copy:** one row, one history, there and back, as often as
  you like. It is stopped here and goes on there, in the same row, with its name, its pin, its group and its place.
  What it changed can still be rewound, and its list of tasks goes along. Both accounts can read it from then on.
- **In Pi it is a copy with the whole conversation.** It takes the first one's place in the list; the first one goes
  to the history, whole, and is opened again from there.
- It takes a few seconds, and the row says «moving…» meanwhile. A session at work, or at a question, is moved by a
  second press: under the account that you chose stands which session it is, that it stops here and goes on there, and
  «Press again». Helpers at work are stopped with it, and their number stands there. Commands that a session left running in the background do not go along, and HAIDES cannot see
  them: look before you press.
- Words that you typed and did not send would not come along. HAIDES says so first: send them or copy them, or change
  the account once more within half a minute to leave them.
- What it was started with goes along: the model, the effort, the permission mode, the tools you took from it. Where
  the other account keeps the session with options that would allow more there, it does not move and says which; a
  second press goes on as a copy, with everything it was started with. A copy never begins in «bypass permissions».
- The settings, the instructions, the hooks and the connectors are those of the other account's folder from then on.
- An account that nobody is signed in to says «signed out»; a press on it opens its sign-in. Where the CLI has to ask
  whether you trust the folder, it asks in the pane, and the move goes on after your answer.
- The shells you opened for the session go along, with what runs in them, and so do its tab, its open file and its own
  window, where it has one.
- When something does not work, the session is here as it was, and the line at the bottom says why and what to do
  next.
- One conversation is never run by HAIDES under two accounts at once. Where something else started it a second time, its
  row says so and which one to stop. Where the other account does not answer, a press says that the conversation may run
  there; pressed again right after, it is opened here all the same. Where another program went on from an earlier point
  of it, there are two conversations from then on, and two rows: the older one is called «… · from an earlier point»,
  and a line beside its terminal says what it lacks.
- What HAIDES has to say about a move stands beside the session until you have seen it, after a new start too.
- Until you have written in it, a copy has nothing of its own on the disk: when you open it after its program has
  ended, it is begun again from the conversation it came from. That one cannot be deleted before then.

A session changes its account at your press, or at the word of a session that you let lead the others, once you have
said yes to that. Codex, OpenCode, Antigravity and Deep Agents Code cannot take a whole conversation to another
account, so their name stays plain words. With several accounts the icon's orange dot says that a session waits for a
sign-in.

«Add a CLI…» in the box and «Add a CLI or an account…» in Settings open the same form. It offers each coding CLI found
on this computer that can still give something, and says of the others how to get them. One you install meanwhile
appears there by itself; if it does not, quit HAIDES and open it again. One that is not in the window yet joins with
one press, with the account it has here. Claude Code, Codex, Pi and Deep Agents Code can have a second account: give
it a name or leave the field empty (the line under it says what it is called then), and its own login opens in the
pane. OpenCode holds several sign-ins by itself, all in its one account here: `add` beside it opens its own login at
once, and the new sign-in stands beside the others. `choose another sign-in`, behind its three dots, opens OpenCode's
own list of them in the pane; the one you choose holds for all its sessions. New session offers the models of a
provider you have signed in to without a new start. Antigravity has one sign-in, so it has no `add`.

An added account of Claude Code has a folder of its own, `~/.claude-work` for one called `work` and `~/.claude-2` for one
without a name, with its own settings, history and instructions. Since Claude Code 2.1.347 the instructions you keep in
`~/.claude` can stop being read there. To keep them, write `@~/.claude/CLAUDE.md` in the `CLAUDE.md` of the new folder,
and make its `rules` folder a link to `~/.claude/rules`: that is [Claude Code's own
way](https://code.claude.com/docs/en/memory). HAIDES writes neither.

## The Diff tab

![The Diff tab: the files the session's tools wrote, then the folder's other changes](images/diff.png)

`Tab` in the list moves between Session, Diff and Shell. The Diff tab shows what changed in the session's folder. With
Claude Code, first come the files that the session wrote with its own file tools, then the folder's other changes:
another session's, yours, and what a command changed that a session ran, since a command does not say which files it
changes. The other CLIs do not tell HAIDES which files are their own: there all changes of the folder stand in one list.
It is refreshed as files change. Each file folds open to its lines; `o` opens the file the pointer rests on beside the
session. The tab and the row of a Claude Code session show the sums of the first group's lines (`+n,-n`) until they were
seen here; they come back when they change.
On a computer without git the tab says so in one line, and Files shows the folder with no letters.

## Files and the git icon

![A file opened beside the session, its changed lines marked](images/files.png)

Files is a live tree of the session's folder; a letter at the right of a line says it changed. A click on a file opens
it on the right, its changed lines marked; `e` gives it the window alone, and its `×` closes it. The copy icon in the
file's head puts its whole text in the clipboard in one press, as the pane shows it, also while it shows the changes,
and turns into a check for a moment; a file over 1 MB is copied up to 1 MB, and the message line says so. A file that
is not text, an empty one or a deleted one is not copied, and the line says why.

A line's number in an open file lights under the pointer; a press puts the line's place, `guide/pages.py:12`, in the
session's input and sends nothing: you go on typing. With Shift, a first press marks a line and a second one puts both,
`guide/pages.py:12-20`; Esc drops the mark. By keys, Shift+Tab in the list goes to the numbers: ↑ ↓ PgUp PgDn Home End
move, ↵ presses, Shift+↵ marks, Esc goes back. Files dropped on the session put their whole paths there, in quotes and
in their order; a CLI that takes pictures takes a picture's file so. While the session needs an approval, asks
something or shows a menu, nothing is put in it, and the message line says why.

On Linux, Ctrl+Shift+V pastes the path of a file you copied in the file manager, in a session and in a shell.

The numbers in the Diff tab do the same; a removed line's says that it is of the file before the change.

A Markdown file (`.md`) opens formatted: headings, lists, tasks, tables, quotes, code in its colours. The icon after
the file's path shows its text instead, with the lines' numbers and, in a changed file, the changes; pressed again it
brings the formatted page back. A right click in the open file does the same («Show as text», «Show formatted»), and
so does one on the file's line in Files, which opens it that way. By keys it is Ctrl+Shift+V while the file has the
keys: a click in it gives them, and so does Shift+Tab in the list; in a session the chord goes on pasting. The choice
holds for every Markdown file, at the next start too. One that cannot be formatted (over 1 MB, say) stays text: a line
above it says why, and its icon is fainter. A link opens as one in the session does, and a link to a heading goes
there. A picture of the folder is drawn in its place; nothing is loaded from elsewhere, so a picture that is not in
the folder is a link to it.

SVG, CSV, TSV, JSON, HTML files and notebooks (`.ipynb`) have the same two views and the same icon. SVG, tables and
notebooks open formatted; JSON and HTML open as text. The choice is kept for each kind. An HTML page is drawn with its
scripts off and nothing loaded from outside; «Open in the browser» shows it whole. One that cannot be formatted stays
text, and a line says why.

A click in an open file gives it the keys: ↓ ↑ PgDn PgUp Space Home End scroll it. In a formatted JSON file ↓ and ↑ go
to the branches on the screen, ← and → fold and open them, and so does ↵. `Ctrl+Q` goes back to the list.

A picture (PNG, JPEG, GIF or WebP) is drawn in the pane, made smaller when it does not fit, with its size in words
under it: `1280 × 800, 76 KB`. One over 10 MB or 50 million pixels is not drawn, and the pane says so.

**What HAIDES cannot show opens outside it.** A film, a sound, a PDF, an office document, a font or an archive opens
with your computer's own program at a press, and the message line says «opened outside HAIDES». That goes by a list of
kinds, and the file's first bytes must say the same as its name: a program, a script, a launcher or a file HAIDES does
not know is never opened by a press. It is named in the pane, with its place in the file manager. A file too long to
show whole offers «open outside» over its lines.

A right click on a line opens a small menu: Open, Show in the file manager (Show in Finder on a Mac, Show in File
Explorer on Windows), Open with the default program, Copy path, Copy relative path; a file with two views has one line
more, the view it is not shown in. A folder or a link that leads out offers its place in the file manager and the two
copies; a deleted file, «Open» and the two copies. A Ctrl+click on a line shows it in your file manager. With the keys
in the lists, the Menu key or Shift+F10 opens the menu of the line under the pointer; ↑ ↓ choose, ↵ acts, Esc closes.
Nothing in the menu writes, renames or deletes. Open with the default program opens a script too (a text file that can
run); a program that is not text, a launcher (a `.desktop` file), a folder or a special file is refused, and when the
desktop's opener fails the message line says so with its code. The same menu opens by a right click on the opened
file, and on a file's head in the Diff tab; with text marked in it, «Copy» stands first. A Ctrl+click on the opened
file's name shows it in the file manager. In a drawn HTML page the menu is on the file's name.

Right after a pick, a panel still being read says «Loading…» where its content will be, after a short pause, so a
quick read shows nothing in between. Files keeps its title in place, and its tree does not wait for the pages the
session published; their word over the session comes once they are read.

A click on the branch icon in the Files head opens the list of the repository's git worktrees; a right click shows or
hides the branch's name beside it: a long one loses its middle, and a resting pointer says it whole. A dot on the icon
says there is more than one, or another checkout to choose. The chosen one is what Files and the Diff tab show. A file's
icon takes the colour of its kind: blue code, yellow data, purple images, green tables, red PDF. The list also offers up
to five other checkouts the session read or wrote a file in. In a folder that is not a repository, a folders icon stands
in the branch's place. HAIDES only reads the repository: it runs no git command that writes; a worktree that a session
gets of its own is made by its CLI. When git cannot list the worktrees, the Files head says why, in git's own words, and
Files goes on showing the session's folder.

**«Too many programs watch files at once on this computer»** (Linux). The system lets the programs of one person watch
files in a limited number of places, often 128 for all of them together (`fs.inotify.max_user_instances`), and many open
sessions of several CLIs can use them up: an open Antigravity session was seen to take 5 to 8, one of Pi or Codex 1 or 2.
Files and the Diff tab are then read again every 10 seconds instead of at once, and HAIDES tries again by itself every
minute; other programs may say «Too many open files», and a session of OpenCode can stay silent, because its server hangs
as it starts. Close sessions that you do not need, or allow more, which needs the administrator's right: `sudo sysctl
fs.inotify.max_user_instances=512` until the computer is started again, or the same setting in a file of
`/etc/sysctl.d` to keep it.

## Artifacts and subagents

A session of Claude Code that published pages has one word more in the line over it, after Shell: «Artifacts 7», with how
many they are, those made with the claude.ai artifacts connector included. A press opens the list of them under the
word, and a press on one opens it in your browser. By keys, Shift+Tab in the list goes to the word while no file is open;
↵ opens the list, ↑ ↓ choose, ↵ opens the page, Esc goes back. In a narrow window an icon stands in the word's place.
Without pages, or with a CLI that does not name them, nothing is there.

Under the terminal, a strip names the session's subagents, each with its state; a
press on one shows what it did.

## The quick commands

`Ctrl+Q` gives the keys to the list and opens the quick commands: one line under everything with the keys that work
where the keys are now, also while you type in the filter or a new name, or have a menu or a panel open; each key is
bright and its word dim, and a press on one does what the key does. `Ctrl+Q` again, Esc, or a press into the session
closes it, and the session has the whole height. «Quick commands» in the settings keeps the line always shown. While it
is closed, a small arrow stands in the window's lower right corner: a press on it opens the line as `Ctrl+Q` does, and a
press on the same arrow, which then points down, closes it. With the edge peek on, the line also shows while the pointer
rests at the window's lower edge.

`?` opens the help: the keys in four short groups, what the dots in the list mean, and every command HAIDES answers.

While the selected session runs an older Claude Code than the one installed, the quick commands also show `restart to
update`: `r restart to update` with the keys in the list, and the same words with no key while you type in the
session, where a press of the pointer does it. Press it twice, as `r`: after the first press it reads `again to
restart`, and it goes back after five seconds or Esc. The session then restarts on the installed version and the entry
goes. HAIDES installs nothing and restarts nothing by itself: Claude Code updates itself on disk, and a session keeps
the program it was started with until it is restarted. The entry is not shown for a session open in another terminal,
in the edit mode, or while the agent view's row is lit; it also shows while the session works.

From anywhere: `Ctrl+Q` to the list and the quick commands, `` Ctrl+` `` or Ctrl+Shift+S the shell drawer under the
session, and Ctrl +, Ctrl − and Ctrl 0 to zoom. The drawer runs your own login shell in the folder Files shows; its
`+` opens a second one. The Shell tab is a whole-pane shell of the selected session, separate from the drawer.

## Keys

With the focus in the list (from the default key map, `ade/model/keymap.py`):

| key | what it does |
|---|---|
| ↑ ↓ | move over the sessions, and over the lines of the groups and the CLIs (↑ from the first goes to the agent view's row, once opened); with the list not shown, the box to choose one |
| ↵ | type in the selected session (it is opened first if it does not run) |
| Esc | close a panel, the filter or the edit mode, or bring the manager back |
| Tab | Session, Diff, Shell, in turn (not while a panel is open) |
| o | open the highlighted file (the file line the pointer rests on in Files or the Diff tab) |
| e | the open file alone, or the session back |
| Ctrl+Shift+V | in an open file with two views (a click in it gives it the keys): its text, or formatted again |
| f | the session alone, or the manager back |
| F11 | fullscreen, and back (the window's key: never sent to the terminal; on a Mac, the green button) |
| n or + | a new session |
| w | the next session that needs you |
| c | the menu of your CLIs and accounts, under the person icon |
| m | edit mode: ↵ renames, `d` hides, `p` pins |
| a | the row of signs that says which CLIs the list shows |
| h | the history: the hidden sessions, to restore or forget |
| / | filter the list |
| s, r, d | stop, restart, hide the selected session (restart and hide are pressed twice); while that session runs an older Claude Code than the one installed, the quick commands show `r restart to update`. When words you typed there were not sent, or a program still runs in its shell, they say so first: the same keys once more go ahead |
| p | pin the selected session at the top of the list, or unpin it |
| Alt+↑, Alt+↓ | move the selected session up or down in the list, in and out of an open group too |
| ←, → | on a heading or a group: fold it, open it; on a session: fold its group; unfold it, or the next folded one |
| , | settings; again: closed |
| ? | help: the key map and every command of the table; again: closed |
| Ctrl+Q | from anywhere, the terminal included: to the list, with the quick commands; again: back, and they close |
| Ctrl+` or Ctrl+Shift+S | from anywhere: the shell under the session, shown or hidden |
| Ctrl+Tab | from anywhere, the terminal included: the box to choose a session; again: the next one, round from the last to the first, with Shift the one before (in a browser tab, Ctrl+Tab stays the browser's) |
| Ctrl + (or Ctrl =), Ctrl -, Ctrl 0 | zoom in, zoom out, back to 100 %, from anywhere |

On a Mac the zoom is on ⌘ (⌘ +, ⌘ −, ⌘ 0), Ctrl+Shift+S is ⌘⇧S and Ctrl+Shift+V is ⌘⇧V; the other keys are the same,
Ctrl+Q among them.

In the terminal the wheel and PgUp/PgDn scroll the CLI's conversation. The terminal shows no bar for it: where the CLI
draws the conversation on the terminal's alternate screen, as Claude Code does, it scrolls it itself, so the terminal
keeps no history of its own to scroll. Where something of the window scrolls (the Diff tab, the open file, a subagent's
view, a panel, the shells' history) a thin bar shows at its right edge while the pointer is over it and for a moment
after a scroll, then fades; it takes no width, so nothing moves when it shows. The left bar's two lists scroll by the
wheel and show no bar. In the shell every key but the window's chords is your shell's. The map is kept in `keys.json` in
the settings folder; a map kept there replaces the default whole. A line in it that this version cannot use is left out
and named once; all others stay. An act that asks for a second press, as «forget all» or signing out does, asks for it
from a key of your own too.

## From another session

The window's actions are also commands that a session, or a terminal of yours, can call:

    haides commands                # the table: every command, its arguments and its kind
    haides <command> [arguments]   # for example: haides state · haides select <session> · haides diff <session>
    haides --help                  # the lines a person types; haides --version says the version

A session is named by its id, a unique prefix of it, or its exact name: the one you gave it; the name its CLI has for
it answers too, as long as no other session is called so. `haides <command>` finds the running backend by its control
file (`control.json`; [where](privacy.md#the-full-notes)), posts the command to the control route on the loopback with
the token kept in that file, prints the answer as JSON and exits 0 (done), 1 (refused) or 2 (no backend runs: nothing
is started). The window and the command line reach the same handler of the same table and get the same answer.

Who calls decides what is done:

| who calls | what it may do |
|---|---|
| you, in the window | everything |
| a terminal of your own, or a script | what the window does, but not your own commands: deleting, who leads, signing in and out, the settings, the shells |
| a session of any coding CLI | look and show: read the state, a diff or a file of a session of its own account, select a session, open a web address in your browser. It starts, stops, wakes and hides nothing |
| the session that leads the others | the same, and all that you do with sessions and the list and can undo: [one session leads the others](sessions.md#one-session-leads-the-others) |

What stands in a session, its words, its files and what it changed, is read by sessions of the same account alone; the
names and states in the list are read by all. HAIDES knows a session by the id that its CLI gives to every program it
runs, and else by the program that started the command. This keeps order among sessions; it is no wall against a
program that runs as you and means harm: [who can reach the backend](security.md).

During the quiet period (5 s after your last key) nothing from outside changes what the window shows, and a start past
the cap of live sessions, when one is set, is refused. Nor does anything from outside end the session in front of you,
or one that you typed in during the last five seconds, or take it out of its window. The window names each outside
command and its caller until your next key.

## One session leads the others

For a piece of work that several sessions share: one of them hands it out, reads what comes back, and sends back what
is wrong, while you do something else. The others may run on other CLIs, with other models, and on other accounts of
yours.

- **Who may.** «Who leads the others» in Settings, under «Remote typing and control»: nobody, as at first; one you pick;
  or any, one at a time. More than now asks for a second press. This is not the «Remote Control» of Claude Code, which
  goes on with a session from another device.
- **Start it.** Cerberus, the hound with three heads, stands beside the «?» of a session's line, in grey: press him. The
  first time he says what leading means, and «Let this session lead the others» is pressed twice; that sets «one you
  pick» in Settings, and from then on one press on him is enough. While the session leads he is in
  the accent colour with red eyes, there and on its row in the list. The first
  words of your prompt then stand in its input line: «You lead my other sessions now, `haides lead` says how. I want: ».
  HAIDES sends nothing: end the sentence and press ↵, or change it, or delete it. Where nothing can be written there, as
  while a question is open, the message below says so, and it leads all the same. «Tell it again that it leads» in his
  menu writes the same words again, for a session that has forgotten, as after `/clear` or a compaction. One session
  leads at a time: with another one leading, a second press moves the lead. A key for it can be set (`keys.json`:
  `lead-on`); it has none at first.
- **Or say it.** With «any, one at a time», tell any session: run `haides lead`, then what you want done. It takes the
  lead with its first order, only in a turn that a prompt of yours began, and another one can take it once its work is
  done. A session can also be talked into it by a page that it reads in such a turn, which is why it is asked twice
  ([what HAIDES can hold](security.md)).
- **Follow it.** Press him again: each session it gave work to and how that one stands, a press on it goes there;
  how many orders it gave; «Stop leading». Where an order waits, the line says for what, as for words that you
  typed there and did not send. Before the first order it says «no order yet», and what to do while you have not told
  it yet. «Leading» in the filter shows these sessions alone, and the box over a session says who leads it.
- **What it does.** What you do with sessions and with the list, and can undo: it gives them work and reads their
  answers, starts new ones of any CLI, account and model you have, wakes, stops, restarts, hides and brings back,
  renames, pins, moves, groups, opens one in its own window, and moves one to another account.
- **What stays yours.** Deleting, signing in and out, your accounts, Settings, who leads, what runs outside HAIDES,
  and every question that a session asks you. It types only into a session at rest, never into an open question and
  never over words of yours that are unsent. A question that a session wrote as plain words at the end of its turn is
  no open question: an order may follow it. It stops nothing within five seconds of your last key there. A session
  that it starts asks for permission as one that you start does.
- **When it asks you.** Its dot in the list turns orange, its line there says what for, and the menu's
  first line has the question; a press on it is your yes. The line under it is your no: what waited for that yes is
  dropped, the session is told that you said no, and it is asked again only with a new order. Three questions: may it go on with your other accounts, may
  it give work to sessions that ask no permission (each asked once, for as long as it leads), and may one that you
  stopped by hand go on. The second is asked where the CLI says how it stands, as Claude Code, Codex and Pi do;
  nothing tells HAIDES that of OpenCode or Antigravity. It is asked before a start too, where HAIDES knows beforehand
  that the new session asks no permission, as with Pi; where it cannot know, the first prompt goes, and the question
  comes before the next order.
- **What it costs.** Every order is a turn of the session that gets it, and every answer is one more of the session
  that leads: both spend their plan as your own prompts do. There is no limit on their number, and at most 20 are
  without an answer at one time.
- **End it.** «Stop leading» in his menu, at once; or «nobody» in Settings; or tell the session, which gives the lead
  back with `haides lead-off`. The sessions at work finish their orders, what was not typed is dropped, and the message
  below says which. Where any session may lead, «Stop leading» also sets «one you pick». The session that led reads why
  at its next command, and tells you what is still open.

A session's own window does not have the sign: seen and ended it is in the main window. Nor does a session whose CLI
cannot lead: [which can](sessions.md#one-session-leads-the-others). It stops when HAIDES closes, and the question before
that says so.

## The four palettes and the import

| `haides` | `haides-light` |
|---|---|
| ![haides](images/palette-haides.png) | ![haides-light](images/palette-haides-light.png) |
| ![haides: its ground, the accent, then purple, blue, green, yellow, orange and red](../.github/assets/swatch-haides.webp) | ![haides-light: its ground, the accent, then the same colours](../.github/assets/swatch-haides-light.webp) |
| **`dark`** | **`light`** |
| ![dark](images/palette-dark.png) | ![light](images/palette-light.png) |
| ![dark: its ground, the accent, then the same colours](../.github/assets/swatch-dark.webp) | ![light: its ground, the accent, then the same colours](../.github/assets/swatch-light.webp) |

Four palettes are built in, two of the brand and two generic: `haides` («Ink and teal flame», made for HAIDES, the one
a first start takes), `haides-light` (its light twin), `dark` (from VS Code's bundled Monokai theme) and `light`; any
other palette can be imported. A settings file already saved keeps its palette while that palette exists; one that is
gone gives `haides` and says so. Sessions started from the window use Claude Code's ANSI theme of the palette's kind
(light or dark), so they take the palette's colours; a change of kind applies to sessions started afterwards.

![Settings, with the import of a palette open](images/import.png)

«Import a palette…» imports one from a terminal profile of GNOME Terminal (one click each, read with `dconf`) or from
a file: a palette file, or an editor's colour theme in VS Code's JSON. A palette missing a colour is refused with the
colour named. A colour whose words would not read at 4.5:1 on the window's ground and on the selected row keeps its hue
and moves toward the text until they do; one that no such step makes readable takes the text colour, and the list of
palettes says which. A palette whose name is taken by another one gets the next free name, `theme 2`; none is written
over.

## The settings

The settings panel (`,`, or Settings at the upper right, beside the person icon) is in groups; «Accounts» is told
[above](#accounts). The same press again closes it, and what was there before is there again; Help, the history and
About do the same. Each change applies at once and is kept for the next start, in `settings.json`
([where](privacy.md#the-full-notes)).

| group | setting | choices (default in bold) | what it does |
|---|---|---|---|
| **Look** | Theme | **`haides`**, `haides-light`, `dark`, `light`, or one you import | the window's palette, and the ANSI theme (light or dark) of the sessions started from it |
|  | Style | **retro**, minimal | how the signs of the window are drawn, those of the coding CLIs and Cerberus among them: in small squares, or as thin lines. Each stays in its place and as large as it was |
|  | Font | every monospace font installed on this machine, yours too: install it on the system and it is in the list, the one your system uses as its monospace too; the terminal's own family first; one that is set and not installed says so there, with the font drawn in its place; **Hack Nerd Font Mono**, then the system monospace | the font of every pane; a first start takes the terminal's own font and size |
|  | Text size | 9 to 24 px, **13** | the size of the text |
|  | Zoom | 50 to 200 %, **100 %**, in steps of 10 | the whole window larger or smaller; also Ctrl + and Ctrl − |
| **Alerts** | Notifications | off, needs you, **all** | a desktop notice when a session needs you, or also when one is ready or has failed |
|  | Sound | **on**, off | a soft tap with the notice |
| **Session list** | Sessions | **logo**, by CLI, numbers, off | each row with the sign of its CLI; the list under one heading for each CLI, in the same order and with the same groups; each row with its number; or the names alone. A small picture under it shows the choice |
| **Remote typing and control** | Who leads the others | **nobody**, one you pick, any, one at a time (more is pressed twice) | who may type into the others and direct them: [one session leads the others](#one-session-leads-the-others) |
| **More** | Open on | **start screen**, as I left it, session alone | what the window shows when it opens |
|  | Corners | **square**, round | the corners of every box |
|  | Quick commands | **when asked**, always | the line of keys at the window's foot: by Ctrl+Q, or always there |
|  | Updates | **on**, off | the app looks for a newer release; in the app's own window only |
|  | Edge peek | **on**, off | a hidden part of the window shows while the pointer rests on its edge, or never |
|  | Import a palette | a GNOME Terminal profile, a palette file, a VS Code colour theme | adds a palette to Theme (below) |

Two more are kept in the same file but not shown in the panel; they bound what other sessions may do through `haides <command>`, and no outside command can change them: a cap on live sessions (none by default) and the quiet period (5 s). A line of the file that this version cannot use is left out and named once; all others stay. When the file cannot be read at all, the panel says so and the defaults apply; the first change after that keeps the old file beside the new one, as `settings.json.refused-<time>`; if that copy cannot be made, the change is not saved and the panel says why.

You may change the file by hand while HAIDES runs: what you wrote counts from the next change you make in the window, or
from the next start. If something in it cannot be used, the panel says what, and your file is kept beside the new one in
the same way. The file may be a link into another folder; HAIDES then writes the file the link leads to.

![New session: the folder and the CLI, the first prompt, the model, where it edits and the start, in one box](images/new-session.png)

New session (`n`) is one box, read from its top: `in` a folder, `with` an account, what it should do, `model`, `edits`,
and `↵ start`. Everything has a value as it opens, the likely one, and the keys are in the prompt: write what you want
done, or nothing, and press ↵. With nothing written the session opens and waits for you. Shift+↵ makes a new line. What
you typed and did not send is there again when you open New session the next time.

A value is a word with a small arrow. Press it, and its list opens in the box, under its own line; a choice closes it
and gives the keys back to the prompt. Tab goes from one value to the next, and so do the arrows: ↑ at the start of
the text goes up to the folder, ↓ at its end down to the model. Esc closes an open list, then New session.

**`in`** is the folder of the session you were on, else the last one you started a session in. Its list has one field,
and under it the folders you started sessions in, the latest first. Type to narrow them; a name or a path finds the
folders of your home as well: Tab completes it or walks through the rows, `/` goes into one, and the dim line under
the field says where ↵ leads. The button at the field's end opens your system's own dialog. At a first start no folder
is known: the list stands open on the folders of your home, and `~/`, the home itself, is taken by a press on it or by
typing it.

**`with`** says which CLI starts, by its sign, and on which account: the default one, where you chose one, else the
one the list shows alone, else the one the folder was last used with (after a session went on with another account,
that one), else the last one used. Where HAIDES cannot tell which you mean, its list stands open under the likely one,
and ↵ starts on that one all the same. The list has every account whose CLI is on this computer, and «add a CLI or an
account…», after which New session is there again with your words. The model and the effort are the ones you last chose
on that account.

Where nobody is signed in, the account's box says «signed out» and the start reads `↵ sign in`: the CLI's own login
opens in the pane first, and the session starts once you are signed in. A CLI that works with a key of your own may say
that nobody is signed in all the same: `start anyway`, under the box, starts the session as it is. HAIDES remembers
that for the account, never the key, and asks it for no sign-in again; `sign in` in the account's own view takes it
back. From a terminal it is `haides start <folder> --source codex --unsigned`.

**`model`** stands at the same place for every CLI, with the effort where the CLI has one. HAIDES keeps no list of its
own: it asks the CLI which models it reaches, as it is set up on your computer. «Auto» is the CLI's own choice, and
where the CLI tells which one that is, the word names it: «Auto · qwen-large». Up to six models are boxes. More are a
list under their providers, the last ones used first: type to search, ↑ ↓ to move, ↵ to choose, Esc to close the list.
A CLI that takes a model but lists none, as Deep Agents Code, has a field for its name (there `provider:model`). Where
it says «chosen in …», the model is chosen in that CLI. A model you chose last and that is no longer offered is said
under the box, and the start goes back to Auto. A model you change inside Antigravity counts until HAIDES is closed:
opened again, the session has the model it was started with.

**`edits`** is there in a folder of a Git repository and says where the session works: in this folder, or in a copy of
it, a Git worktree of its own, which the CLI makes, at its start (Codex) or at its first edit (Claude Code), so that
two sessions can work on one repository side by side. The next session edits the folder itself again.

What has to be said stands in one line under the box: why nothing could start, that nobody is signed in, that a model
is offered no more.

**`or resume one`** is the last line, there when there is something to go on with: «12 here, 1 elsewhere». It opens in
place, below the box: the past conversations of that folder on that account, each with its CLI's sign, its name and
its first words, ↵ to go on with one; then the sessions that run outside HAIDES; then Claude Code's agent view, which
opens in the pane, and from then on the list's first row, «Agent view», opens it again.

## A newer version

The app looks for a newer release once, when its window opens, and says it once on the message line:
`1.0.1 is available`. What to press stands at the left of the quick commands (Ctrl+Q): «install» on an AppImage, which
replaces its own file and runs the new version from the next start; «download» with every other package, which opens the
release's page in your browser and fetches nothing. The setting «Updates», in «More», turns the look off.

To put a newer version over the old one by hand: on Windows start the new installer; on a Mac quit HAIDES, put the old
one in the Trash and install the new one as the first time; with a deb or an rpm install the new file as the first one.

## Start at login

From source only: the packaged app refuses `--autostart`.

    haides --autostart on     # from the next login, the backend starts with the desktop, without a window
    haides --autostart status # on, off, or on but switched off in the desktop's settings
    haides --autostart off    # no longer

`on` writes one entry of the desktop's own autostart, which the desktop lists among its startup applications, where it
can also be switched off. Then `haides` opens the window of the backend already running.

## Closing the window, and stopping the backend

Closing the window, or ending `haides`, leaves the sessions running that their CLI keeps, every Claude Code session
among them: the window never discards work. A session of another CLI that nothing keeps says so on its row, «ends with
the window». While one of those is at work, waits for you or holds words you have not sent, the window asks «Close
HAIDES?» first and names it: «keep it open» has the keys, and Esc is the same; «close» ends it, and so does a second
press on the close control. It comes back where it was at the next start, when its CLI can open a session again.

A CLI may ask something before a session has begun, such as whether you trust the folder. A session of another CLI than
Claude Code that was closed there is in the list again at the next start, «not begun yet»; ↵ or a click starts it again
with the same first prompt. Claude Code asks before it has a session at all: such a start does not come back, so the
window names it before it closes, «a session that is starting».

To end the backend itself:

    haides --stop             # ends the backend; the sessions keep running, and it names those that ended with it

`haides --stop` exits 0 (ended), 2 (none ran) or 1 (refused, or still ending after 10 s). It is not `haides stop <session>`,
which stops one session. One backend runs per person: a second start finds the first and starts nothing.

## The status line (optional)

![The HAIDES usage bar: Sonnet 5.5 · ctx 31% 62k · 5h 64% 3h11m · wk 86% 4d5h, each with a meter of ten places from teal to orange](../.github/assets/usagebar-dark.webp#gh-dark-mode-only)
![The HAIDES usage bar: Sonnet 5.5 · ctx 31% 62k · 5h 64% 3h11m · wk 86% 4d5h, each with a meter of ten places from teal to orange](../.github/assets/usagebar-light.webp#gh-light-mode-only)

`extras/statusline.py` draws Claude Code's status line in the look of HAIDES: the model, then the context, the 5-hour
window and the week, each as a meter of ten places with its percentage. It is not part of the app and needs only
Python 3's standard library: no network, nothing written. To use it, ask a session to add it, or add to Claude Code's
settings (your user settings file, or a project's `.claude/settings.json`), with `<path>` the folder of this repository:

```json
"statusLine": {"type": "command", "command": "python3 <path>/extras/statusline.py", "refreshInterval": 60}
```

Its colours are the dark palette's: on a light terminal the teal reads weak.

## About

![About: the version, the creator, the repository and the licence](images/about.png)

HAIDES is the ancient Greek spelling of Hades (Αἵδης, *Haídēs*), long read as «the unseen one»: it keeps watch over the
sessions you can't see.

The HAIDES mark is always on screen, at the left end of the window's top bar. A press on it opens About: the
version, the creator, the repository, the licence, and the
notice below. A creator or a repository not chosen yet is drawn as a placeholder (`<creator>`,
`github.com/<owner>/haides`).

---

HAIDES is an independent open-source project. It is not affiliated with, endorsed by or sponsored by the makers of the
coding CLIs it runs. Claude and Claude Code are trademarks of Anthropic, PBC. Antigravity is a trademark of Google
LLC. Codex is made by OpenAI, OpenCode by Anomaly, Pi by Earendil and Deep Agents Code by LangChain. The names stand
here only to say which programs HAIDES runs.
