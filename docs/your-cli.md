# Make your CLI work in HAIDES

HAIDES shows the sessions of coding CLIs in one window: which of them works, which waits for a person, and for what.
Yours can be one of them. You write one file that says how it is started, and run one check that says what HAIDES can do
with it. No code is added to HAIDES, and nothing of HAIDES is put into your CLI. What your CLI tells its terminal
decides how much a person sees of it, and each part of that is worth something without the next.

The examples are of a CLI that is made up. It comes with the source of HAIDES and does all that stands on this page:
`tests/programs/made_up_cli.py` is the program, in plain Python, and `tests/programs/madeup.toml` the file that
describes it. A second file, `tests/programs/madeup-lists.toml`, describes the same program as a CLI that lists its
sessions itself.

## The first file

1. **Write it.** It has the name of your CLI and stands in `clis/` of HAIDES' config folder, so
   `~/.config/haides/clis/madeup.toml` on Linux,
   `~/Library/Application Support/haides/config/clis/madeup.toml` on macOS and
   `%LOCALAPPDATA%\haides\config\clis\madeup.toml` on Windows. This is enough to begin with:

   ```toml
   name = "madeup"
   label = "Made up"
   program = "madeup"
   versions = []

   [lines]
   start = []
   ```

2. **Check it.** `haides --check-cli madeup` runs your CLI in a terminal as the app does. It says line by line what
   HAIDES can do with it, and what would change each «no» ([The check](#the-check)).
3. **Go on from there.** What your CLI can do already goes into [the file](#the-file). What it does not tell its
   terminal yet is in [Say what it is doing](#say-what-it-is-doing) and [Say how it comes
   back](#say-how-it-comes-back); a CLI that knows all its sessions can [list them](#or-list-your-sessions-yourself)
   instead. Then check again.

HAIDES takes up no CLI because its file or its program is there. A person adds it, as they add an account.

## What a CLI does, and what a person gets

| your CLI | in HAIDES |
|---|---|
| runs in a terminal | its sessions stand in the list and run in the pane. Their state reads «open»: nobody knows what they are doing |
| says what it is doing (OSC 7501) | «working», «needs approval», «asks a question», «needs a sign-in», «ready», «stopped on an error»; the list, the counter and the notices call a person when they are needed, whether its terminal is shown or not |
| says how a session is opened again (OSC 7577), or takes, lists or writes down an id (`[id]`) | the session comes back after its terminal was closed or the computer was restarted, where it was |
| keeps its sessions in a server of its own (`[server]`) | the work goes on when HAIDES closes. Without a server a row says «ends with the window» |
| has a view of all its sessions (`overview`) | sessions that were started elsewhere: the view opens in the pane, and the one a person picks there is a row of the list |
| lists its sessions itself, wherever they were started (`[sessions]`) | the most there is: the state, the name and the wait of each come from your CLI, with no terminal of HAIDES in between. One is started out of sight, opened, stopped, deleted, and its last output read, by lines of your own |
| lists its models and takes one (`[models]`) | a session starts with a model of that account, chosen in New session |
| names the pages a session published | the word «Artifacts» with their number over the session, and a menu that opens each in the browser. HAIDES reads them from Claude Code alone: no line of this file gives them yet, and the word is not there for your CLI |
| signs in by a line of its own (`[account]`) | its own sign-in opens in the pane, HAIDES says when nobody is signed in, and a second account has a folder of its own |
| goes on in one account with a conversation that another account of it keeps (`[carry]`) | the account's name over a session changes its account: the whole conversation goes on there |

## Say what it is doing

This is the one that changes most for a person, and it is no invention of ours: OSC 7501, «Program Status»
(<https://superlogical.com/rex/docs/build/program-status>), of which HAIDES reads revision 0.4. A program writes a short
sequence to its terminal whenever its state changes; the terminal draws nothing for it.

**Ask first**, once, as the program starts. Write `ESC ] 7501 ; ? ESC \` and right behind it `ESC [ c`, a question that
every terminal answers. One that takes reports answers the first question first, with the states and the kinds it knows
(`ESC ] 7501 ; ?:states=idle,working,…:kinds=permission,… ESC \`), and then your program reports. From any other it
hears the second answer alone, and says nothing. HAIDES answers both at once.

**Then say each change**, as `ESC ] 7501 ; state=working ESC \`:

| say | when |
|---|---|
| `state=working` | from the moment a prompt is taken to the end of the turn, between its steps too |
| `state=blocked:kind=permission` | it waits for a yes or a no |
| `state=blocked:kind=question` | it asks something, or shows a choice |
| `state=blocked:kind=auth` | it needs a sign-in |
| `state=done` | the turn is over, and there is an answer to look at |
| `state=error` | it has given up on the turn |
| `state=idle` | nothing is under way, and there is nothing new |
| `state=clear` | takes back all that it said |

- **A report takes the place of the one before.** What it does not say again is gone, so the title stands in each.
- **`title=` is the name of the session**, in base64 of UTF-8, 192 bytes at most: its name in the list when a person
  gave no prompt at the start. It is shown and kept in no file. With neither, the list shows the first eight characters
  of an id until the person names the session: the id HAIDES gave it at its start, or yours where you list your sessions.
- **`id=` is for a part**: another session of the same program, a subagent. Without one a report is about the session
  that this terminal shows. Of several, what waits for a person comes first in the list, then what works.
- **A progress bar (OSC 9;4) stands for «working»** until the first report, and for nothing else.

## Say how it comes back

OSC 7577, «Program Resume» (<https://superlogical.com/rex/docs/build/program-resume>), of which HAIDES reads revision
0.6. HAIDES gives each terminal a token of its own, in the variable `OSC7577_TOKEN`. As soon as a session can be opened
again, and each time that way changes, the program writes the line that does it, signed with the token:

    ESC ] 7577 ; pid=<its own> : time=<seconds since 1970> : argv=<base64>,<base64>,… : cwd=<base64> : mac=<…> ESC \

without the blanks. `mac` is the SHA-256, in hexadecimal digits, of all that stands between `7577;` and `:mac=`, then a
colon and the token. In Python both reports are this long:

```python
import base64, hashlib, os, sys, time

TOKEN = os.environ.pop("OSC7577_TOKEN", "")     # taken out: no command that the program runs is handed it


def b64(text):
    return base64.b64encode(text.encode()).decode()


def say(state, kind="", title=""):
    """What it is doing."""
    more = (f":kind={kind}" if kind else "") + (f":title={b64(title)}" if title else "")
    sys.stdout.write(f"\x1b]7501;state={state}{more}\x1b\\")
    sys.stdout.flush()


def comes_back_with(*argv):
    """The program and its arguments, for the session that is open now."""
    if not TOKEN:                               # a terminal that takes no such report
        return
    line = ",".join(b64(one) for one in argv)
    body = f"pid={os.getpid()}:time={int(time.time())}:argv={line}:cwd={b64(os.getcwd())}"
    mac = hashlib.sha256(f"{body}:{TOKEN}".encode()).hexdigest()
    sys.stdout.write(f"\x1b]7577;{body}:mac={mac}\x1b\\")
    sys.stdout.flush()
```

**HAIDES runs no line that a program tells it.** It takes the session's id out of it, and only when the line is,
argument by argument, the `resume` line of your file. That line is what it runs. A CLI that does without this protocol
is asked for the id in another way: see `[id]`.

## Or list your sessions yourself

The two reports speak of a session in a terminal that HAIDES opened. A CLI that knows all its sessions, wherever they
were started, needs neither of them. HAIDES asks it for the list, again and again, and a row says what the list says. It
keeps no terminal and nothing about a session then: a line of your CLI shows one in the pane for as long as a person
looks at it. The table `[sessions]` says how, and with it the whole file of the CLI that is made up is this:

```toml
name = "madeup-lists"
label = "Made up, with a list"
program = "madeup"
versions = []
marks = ["MADEUP_SESSION"]

[sessions]
list = ["sessions"]
attach = ["attach", "{id}"]
start = ["start"]
prompt = ["start", "--", "{prompt}"]
stop = ["stop", "{id}"]
delete = ["delete", "{id}"]
output = ["output", "{id}"]
at = "sessions"
id = "id"
state = "doing.now"
reason = "doing.for"
name = "title"
folder = "folder"
started = "began"
updated = "changed"
process = "pid"
states = { busy = "working", waiting = "blocked" }
reasons = { approval = "permission", choice = "question", login = "auth" }

[lines]
overview = ["overview"]

[models]
list = ["models"]
read = "lines"
model = ["--model", "{model}"]

[account]
variable = "MADEUP_HOME"
folder = ".madeup"
login = ["login"]
status = ["login", "status"]
```

`madeup sessions` prints one JSON answer, with an object for each session:

```json
{"sessions": [
  {"id": "366f93e8", "title": "tidy the imports", "doing": {"now": "waiting", "for": "approval"},
   "folder": "/home/ada/work", "began": 1797928200, "changed": 1797928260, "pid": 41370},
  {"id": "0b9d52a4", "title": "name the tests", "doing": {"now": "stopped", "for": null},
   "folder": "/home/ada/work", "began": 1797921000, "changed": 1797921360, "pid": null}
]}
```

The names in it are your own, and so are the words. The file says where each thing stands, with dots on the way
(`doing.now`), and what a word for a state means:

| a word means | when |
|---|---|
| `working` | a turn is under way |
| `blocked` | it waits for a person; `reason` says what for |
| `permission`, `question`, `auth` | the same, where one word says both |
| `done` | the turn is over, and there is an answer to look at |
| `idle` | nothing is under way, and there is nothing new |
| `error` | it has given up on the turn |
| `stopped` | it does not run, and can be taken up again |

A word that is one of these already needs no entry in `states`.

- **The list is quick and changes nothing.** It is run every two seconds while the window is visible, and every ten
  otherwise, in the person's home folder and without a terminal. It has thirty seconds and one MiB, starts no server and
  asks nobody. Where nothing runs yet it is empty, and ends with 0.
- **It has every session**, those that do not run too. One that it leaves out goes from the list of HAIDES as well, and
  comes back when it is listed again. Where HAIDES was closed meanwhile, the session stands there as asleep until then,
  and nothing can be done to it.
- **One wrong entry hides no other.** HAIDES says how many it cannot read, and why. Until there is none it starts no
  session of your CLI: it could not tell the new one from the others.
- **A start ends once the session is in the list**, with 0. HAIDES then opens the one that is new in that folder. A
  person's start runs in the pane, where they can answer what your CLI asks first; one that a program asks for runs
  without a terminal, and has two minutes.
- **`attach` is a window on the session, and not the session.** HAIDES ends it by a hang-up whenever a person looks at
  another one.

## The file

TOML, 64 KiB at most. A line is a list of arguments: what follows the program, never the program itself and never text
for a shell. `{prompt}`, `{id}`, `{model}` and `{effort}` are filled inside the argument they stand in, which stays one
argument whatever it then holds. A file with a key that is unknown, missing or wrong is refused whole, by the name of
that key. A person's own file takes the place of one that comes with HAIDES under the same name.

The whole of it, for the CLI that is made up:

```toml
name = "madeup"
label = "Made up"
program = "madeup"
versions = []
marks = ["MADEUP_SESSION"]

[lines]
start = ["--tells"]
prompt = ["--tells", "--prompt={prompt}"]
resume = ["--tells", "--session", "{id}"]
overview = ["overview", "--tells"]
interrupt = ["\u001b"]
end_commands = "/stop"

[server]
start = ["server", "start"]
check = ["server", "status"]
running = "is running"

[id]
from = "report"
shape = "{hex:8}"

[models]
list = ["models"]
read = "lines"
model = ["--model", "{model}"]

[account]
variable = "MADEUP_HOME"
folder = ".madeup"
login = ["login"]
status = ["login", "status"]
```

### At the top

| key | what it says | |
|---|---|---|
| `name` | the file's own name without `.toml`: small letters, digits and dashes, 32 at most | needed |
| `label` | the name a person reads, 40 characters at most | needed |
| `program` | the program's name, looked up on the PATH of the person's login shell; never a path | needed |
| `versions` | those the file was tried with, for whoever reads it: `["1.0"]`, or `[]` | needed |
| `history` | `true` for a program that draws in the ordinary screen, so that what is gone by stands above it: its terminal keeps those lines. `false` for one with a screen of its own | `false` |
| `waits` | `true` when it says `blocked` each time it waits for an answer, whatever the reason: an approval, a question, a menu, whether a folder is trusted. A file that a person drops on a session, or the line of a file they point at, goes into its input as one paste and is not sent; never while your CLI says that it waits, and with `true` not before it has said anything | `false` |
| `marks` | the variables it sets for the commands of a session, the one that tells a session by itself first. HAIDES may have been started from one of its sessions, and hands none of them on | none |
| `title` | the form of its window title, as `{name} \| {folder}`, for a CLI that tells the session's name there and not in its reports | none |
| `sign` | a small drawing that tells your CLI's sessions from those of other CLIs: the data of one SVG path on a grid of 14 by 14, `"M3 11V3l4 5 4-5v8"`, 1000 characters at most. HAIDES draws every sign alike, in the grey of its texts and as wide as the signs beside it, 12 to 25 squares: in small squares that follow this line, or as a thin line with round ends where Settings says «Style: minimal». It fills nothing in. Straight lines and slopes of 45° come out cleanest; two lines beside each other stay apart at every size when a third of the drawing's longer side is between them | a capital letter of `program` |
| `systems` | where your CLI runs, for one that does not run everywhere: some of `["linux", "macos", "windows"]`. On another system HAIDES does not offer it | all three |
| `place` | where your CLI stands among those that can be added: a whole number from 1, the lowest first | after all that have one, by its name |

### `[install]`

How a person gets your CLI, for one who does not have it. HAIDES shows the line with a button that copies it, and a link
to the page; it never runs the line. Printable ASCII alone, 300 characters at most, on one line.

| key | what it says | |
|---|---|---|
| `page` | where you say how to install it: `"https://madeup.example/install"` | needed in this table |
| `unix` | your own line for macOS and Linux | the page alone |
| `windows` | your own line for Windows | the page alone |

### `[lines]`

| key | what it does | |
|---|---|---|
| `start` | opens a session that waits for its first prompt; `[]` for a program that takes no argument | needed |
| `prompt` | opens one that starts with `{prompt}`. HAIDES types no prompt: without this line a session starts without one | none |
| `resume` | opens a session again, by its `{id}`; it needs `[id]` | none |
| `overview` | opens the CLI's own view of all its sessions | none |
| `interrupt` | the control keys that end a turn, four at most, pressed one after the other: `["\u001b"]` for Escape. HAIDES presses them when a person stops, hides or deletes a session that works or waits, and closes its terminal once your CLI says that the turn is over. Without this line HAIDES stops no session at work: a person ends its turn in its terminal | none |
| `end_commands` | a command of your CLI that ends the programs a turn leaves running when it is cut short, such as `/stop`; for a CLI that ends them with the turn there is nothing to say here. HAIDES types it after the keys, in a new terminal of the same session, so it needs `interrupt` and `resume` | none |
| `worktree` | what is added to a start, before all its other arguments, for a session that works in a Git worktree of its own. Your CLI makes the worktree, before it writes its first word to its terminal; HAIDES finds it in `git worktree list`. Without this line HAIDES offers no worktree for your CLI | none |

With an id of ours (`from = "ours"`) both `start` and `prompt` hold `{id}` as well.

### `[server]`

For a CLI whose sessions go on when their terminals close. The first three keys, or no table.

| key | what it does |
|---|---|
| `start` | starts the server, and ends once it runs. HAIDES runs it where the check says that none does (on Windows only for a CLI with `needed`), and stops no server ever |
| `check` | says whether it runs |
| `running` | a text that `check` prints only when it runs; the code it ends with says nothing. Not `running`, where the other answer is «not running» |
| `needed` | `true`: the program shows nothing without its server. Where the server does not start, a session is refused with the server's own words, and no empty terminal opens |

### `[sessions]`

For a CLI that lists its sessions itself ([above](#or-list-your-sessions-yourself)). Beside it `title`, `history`,
`[server]`, `[id]` and all of `[lines]` but `overview` would do nothing, and are refused.

| key | what it says | |
|---|---|---|
| `list` | the line that prints them all, as one JSON answer | needed |
| `attach` | shows the session `{id}` in the terminal it runs in, and takes up one that was stopped | needed |
| `start` | starts a session that waits for its first prompt | none |
| `prompt` | starts one with `{prompt}` | none |
| `stop` | ends the work of the session `{id}`, which stays in the list | none |
| `delete` | takes the session `{id}` out of the list | none |
| `output` | prints what the session `{id}` showed last | none |
| `at` | where the list stands in the answer; left out, the answer is the list | none |
| `id` | the key of a session's id: letters, digits, `.`, `_` and `-`, 128 at most, the first a letter or a digit | needed |
| `state` | the key of what it does | needed |
| `folder` | the key of the folder it works in, a whole path with its links followed: HAIDES knows a new session by it | needed |
| `reason` | the key of what it waits for | none |
| `name` | the key of the name a person reads | none |
| `started` | the key of when it was started: seconds or milliseconds since 1970, or a date as ISO 8601 writes it. Without it HAIDES takes the moment it first saw the session | none |
| `updated` | the key of when its state changed last, written the same way: for how long it has waited | none |
| `process` | the key of the number of the process that runs it; nothing, `null` or 0 where none does. A session with one opens as soon as a person passes over its row, and can be stopped; one without opens by a click | none |
| `states` | what your words for a state mean, `{ busy = "working" }`: one of the words [above](#or-list-your-sessions-yourself) | none |
| `reasons` | what your words for a reason mean: `permission`, `question` or `auth`; it needs `reason` | none |

Its lines run in the session's folder, the list and `[models]` in the person's home folder. The words for a model stand
behind the command that a line begins with: `madeup start --model small -- <prompt>`.

### `[id]`

Where HAIDES learns what the CLI calls a session. Without an id a session cannot be opened again by itself: a person
finds it in the CLI's own view.

| key | what it says | |
|---|---|---|
| `from` | `report`: the program tells it (OSC 7577). `ours`: HAIDES makes it, and the CLI takes it at the start. `list`: a line prints the sessions, and the one a terminal shows is found by its title. `none`: nobody can know | needed |
| `shape` | what one looks like: plain characters, `{hex:8}` for so many hexadecimal digits, `{word:26}` for so many letters and digits; one of ours holds `{hex:…}` alone. What a program says is used only when it has this shape | needed for `ours` and `list` |
| `list` | for `list`: the line that prints one session a line, its id and at the end its title, with two blanks or a tab between columns, or all of them in one JSON answer (`id`, below). It is asked as a terminal opens and when a title changes, never again and again | with `list` |
| `id` | for a `list` that prints one JSON answer instead of lines: the key of a session's id, with dots on the way | lines are read |
| `name` | the key of its title there | needed beside `id` |
| `at` | where the list is in that answer; left out, the answer is the list | none |
| `told` | the shape of the ids the CLI makes itself, when it says in `id=` of its reports (OSC 7501) to which session a person has gone on inside the terminal | none |
| `folders` | for `report`: options that may stand before the `resume` line in what the program tells, each with a folder after it, as in `madeup --home <folder> --session <id>`. HAIDES passes over them: it gives an account's folder by `variable` | none |

A person may go on to another session in the same terminal: a new one, an older one, a copy. A program that tells its id
says the new one. Where a session is found by its title (`list`, `[id.file]`), let the title go first, by a state
without `title=` or by the title of the window, and have a new session do its first work without one: HAIDES then knows
that a new one has begun, whatever it will be called. Else a new session with the title of the last one passes for it.

### `[id.file]`

For `report` alone, where the program cannot always tell it: a file the CLI keeps of its sessions, one JSON object on
each line, a line for each name it gives one. HAIDES takes a session from there when it alone has the name that its
terminal tells; one that is not there yet is looked for again each time the program says what it does. It reads the end
of the file, 256 KiB at most, only while it wants an id, and never writes in it. All three keys, or no table.

| key | what it says |
|---|---|
| `path` | where the file is, below the account's folder; it ends in `.jsonl`. It needs `folder` in `[account]` |
| `id` | the key of a session's id |
| `name` | the key of its name, as the terminal tells it: in the title of the window (`title`), or with the state |

### `[answer]`

Your CLI's own record of a session: what was asked, what was said last, whether the turn has ended. With it, a session
of your CLI can be given work by a session that [leads the others](sessions.md#one-session-leads-the-others), and the
answer is read from here, whole. Without it nobody types there but the person. It needs `[id]` or `[sessions]`: the
record is found by the id. HAIDES reads it and never writes it.

| key | what it says | left out |
|---|---|---|
| `file` | where the record is: a file with one JSON object on each line, the newest last. Below the account's folder, or below the person's home when `[account]` names no `folder`; `{id}` once, `*` for any part of a name. It ends in `.jsonl` | `list` says it |
| `list` | instead of a file: prints one JSON answer with the newest entry first, `{count}` of them at most, of the session `{id}` | `file` says it |
| `at` | the key of that answer with the entries in it | the answer itself |
| `entry` | the key of an entry's own id | needed beside `list` |
| `began` | the entry that says: the session works | the prompt opens the turn |
| `prompt` | the entry with words that were given to the session | needed |
| `prompt_text` | where those words stand | needed |
| `words` | the entry with words that it said | none |
| `words_text` | where those stand | needed beside `words` |
| `ended` | the entry that says: this turn has ended by itself | needed |
| `ended_text` | where the last words of the turn stand in it | the last `words` are taken |
| `cut` | the entry of a turn that was stopped, or failed | never told |
| `failed` | the entry of a turn that failed, for a CLI whose program says `idle` for it too | its program's word stands |
| `part` | where the words are a list of parts: the `type` of those that are text | every part with text |
| `mode` | the key of the mode a session works in | not told |
| `plain` | the modes whose turns end with nothing asked | needed beside `mode` |
| `freedom` | the key that says what a session may do without asking | not told |
| `unasked` | its words for «it never asks» | needed beside `freedom` |
| `approvals` | `false`: the CLI never asks for an approval | `true` |
| `untold` | files below the account's folder that may ask something and not tell it, as patterns: while one is there, nothing is typed | none |
| `untold_here` | the same, below the session's own folder | none |

`began`, `prompt`, `words`, `ended`, `cut` and `failed` are tables of keys, the ones on the way with dots between them, each with
the text it must hold, with several of them, or with `false` when it must not be there:
`{ type = "ended", question = false }`. A turn that no entry ends counts as one at work, and nothing is typed then.

### `[models]`

New session has `model` for every CLI, at the same place. With this table a person chooses there; without it it says
that the model is chosen in your CLI. HAIDES keeps no list of its own: yours is asked for when a person opens
the choice and the last answer is older than a minute.

| key | what it says | |
|---|---|---|
| `list` | the line that prints the models of the account that is signed in. Left out, a person types a model's name | none |
| `read` | `lines`: an id on each line, and after two blanks or a tab its name. `table`: a head with the names of the columns, then a line for each model with as many columns, two blanks or a tab between them; what stands above the head is passed over. `json`: one answer. The next keys say where things stand in it | needed with `list` |
| `model` | what gives a start one of them: `["--model", "{model}"]`, put before the rest of its line | needed, or `before` |
| `at` | for `json`: where the list is, with dots on the way (`data.models`); left out, the answer is the list | none |
| `id` | for `json`: the key of a model's id. For `table`: how an id is put together from the columns, `{provider}/{model}` | needed for both |
| `name` | the key, or the column, of the name a person reads | the id |
| `group` | the provider, under which a long list has a head of its own: the key, the column, or for `lines` the sign that ends it in an id, `/` or `:`. For `lines` a word without that sign is no model | none |
| `efforts` | how hard a model can be told to think. For `json`: the key. For `table`: the words themselves, `["low", "high"]` | none |
| `thinks` | for `table`: which models take these efforts, `{ thinking = "yes" }` | needed with `efforts` |
| `only` | for `json`: what a model has to say to be offered, `{ hidden = false }` | all |
| `effort` | what gives a start one of the efforts: `["--effort", "{effort}"]`; it needs `efforts` | none |
| `forgets` | `true` for a CLI that opens a session again without the model it was started with: HAIDES then puts `model` and `effort` before the `resume` line too, as they were chosen at the start. A model that a person changes inside such a CLI counts until its terminal is closed | `false` |
| `before` | for a CLI that takes no model as it starts: a line that is run before the session's terminal opens, and that makes the session with its model. It holds `{id}`, and may hold `{folder}`, `{model}` (the whole id), `{provider}` and `{bare}` (the id without its provider). In an argument that is JSON each is written as JSON text, in an address behind its `?` as an address asks for it. It needs `list`, an id that is `ours`, and no `model` beside it. When it ends with another code than 0 the start is refused with its words: no terminal opens | none |
| `before_effort` | the same line, with `{effort}`, for a model that is set together with an effort | none |
| `ready` | beside `before`: a line that prints which models your CLI has in `{folder}` at this moment. Before a first prompt it is run again and again, for 15 seconds at most, until it names the model: in JSON an object with the id, or with `{provider}` and `{bare}`; else a line that begins with the id. For a CLI that drops a prompt, or sends it elsewhere, while it still reads its settings | none |
| `variables` | variables that the two lines which only ask are run with, beside the person's own: `list` here and `list` of `[models.set]`. For a CLI that starts more for one question than the answer needs: `{ MADEUP_WATCH = "0" }`. HAIDES asks one such line at a time, and gives up after 20 seconds: what the line had started then ends with it | none |
| `setup` | where a person sets models up in your CLI, for the sentence that says it lists none: 120 characters at most | the CLI's name |

### `[models.set]`

Which model a start has that names none, so that «Auto» can say it. With `before`, a start with a first prompt names
that model too: a CLI that sends the prompt before it has read its settings would send it elsewhere. It is `list` or `file`.

| key | what it says | |
|---|---|---|
| `list` | a line that prints the settings as JSON for `{folder}`; in a list of them the last one that names a model counts | needed, or `file` |
| `file` | a file of the account's folder, `.json` or `.toml`. HAIDES reads it and never writes it | needed, or `list` |
| `here` | such a file in a session's own folder. While it names another model than `file`, nothing is said: whether it counts is your CLI's to say | none |
| `model` | the key of the model, with dots on the way | needed |
| `provider` | the key of its provider, where the model stands there without it: the id is then `<provider>/<model>` | none |
| `effort` | the key of the effort that is set with it | none |

### `[models.set.agent]`

For a CLI whose agents can each have a model of their own in the same settings: that one comes before the model of all.

| key | what it says | |
|---|---|---|
| `agents` | the key of the table that holds the agents by their names | needed |
| `usual` | the name of the agent that a start gets while the settings name no other | needed |
| `default` | the key that names another one | none |
| `model` | the key of its model, below the agent | needed |
| `provider` | the key of its provider, below the agent, as above | none |
| `effort` | the key of its effort, below the agent, as above | none |

### `[account]`

| key | what it says |
|---|---|
| `variable` | the environment variable that names an account's folder. With it a person can have two accounts side by side, each in a folder of its own |
| `folder` | the folder of its usual account, below the person's home, such as `.madeup`: the one that counts where `variable` names none. An account that a person adds in that folder is refused: it is the usual one |
| `login` | the CLI's own sign-in, run in the pane, where the person answers it |
| `logout` | the CLI's own sign-out for the account it runs with. HAIDES runs it after a second press of `sign out`, with the variable of that account, waits for it to end, and then asks `status` again. Leave it out when your CLI signs out inside a session: HAIDES then says so | none |
| `logout_asks` | `true` when that line asks something, as which sign-in to end: it then runs in the pane, where the person answers | `false` |
| `login_adds` | `true` when your CLI keeps several sign-ins by itself, so that `login` once more adds one and takes none away. Without `variable`, `add` beside your CLI then opens that login. An account of it never leaves the window because a sign-in was left | `false` |
| `choose` | the line that opens your CLI's own choice among those sign-ins, run in the pane, such as `["auth", "switch"]` | none |
| `status` | ends with 0 when somebody is signed in and with 1 when nobody is; what it prints is not read. With it, New session has `start anyway` for a person whose CLI works with a key of their own |

### `[carry]`

What starts a session of another account with the whole conversation of this one. With it, a press on the account's name
over a session offers the other accounts of your CLI. It needs `variable` of `[account]`, an id and `resume`.

| key | what it says |
|---|---|
| `file` | where your CLI keeps what was said in a session, below the account's folder: `sessions/*/*_{id}.jsonl`. `{id}` stands in it once; `*` is any name within one folder. HAIDES looks for the file by its name and never opens, copies or writes it |
| `line` | what follows the program, `{file}` for the whole path of that file: `["--fork", "{file}"]`. It is run with the other account's variable, in the session's folder |

The line has to do four things, or your CLI is better without the table: the other account holds the whole conversation,
the new session has an id of its own and tells it as any other, it stands at rest until a person writes, and the first
file stays as it was. HAIDES stops the first session before it runs the line, and opens it again when the line fails.

## The check

    haides --check-cli <cli> [--prompt "<text>"] [--folder <folder>]

`<cli>` is the name of a file in `clis/`, the path of one that is still under work, or a program. A program that a file
describes is checked as that file says, also when you give its path: a build of your own that is on no PATH, say. For one
that no file describes yet the check ends with the file to begin with. Claude Code is built in and needs no file: the
check says so and runs nothing. With a package, type it in a Shell of HAIDES (the tab, or the drawer under a session),
where `haides` is a command. From source it is `.venv/bin/haides`, in any terminal.

**It sends nothing to a model**, unless you give it a prompt, and its first line says which of the two it is. A prompt
that your CLI has to ask you about, such as a file to write, shows the most:

    This check sends one prompt to a model: «permission».
    Made up, as ~/.config/haides/clis/madeup.toml describes it: /usr/bin/madeup, run in /tmp/haides-check-jydcady2.

    yes  starts in a terminal: `madeup --tells --prompt=permission`, with something to read after 0.1 s.
    yes  says what it is doing (OSC 7501): it asked whether its terminal hears it, was answered at once, and said idle,
         blocked; «permission» is what it calls the session.
    yes  says when it waits for a person (OSC 7501): it said that it waits for a permission.
    yes  is drawn again when you come back to it (SIGWINCH): it drew its screen after its size had changed.
    yes  can be opened again (OSC 7577): `madeup --tells --session 366f93e8` opened it again, and it said blocked, with
         the prompt on its screen.
    yes  goes on when its window closes ([server]): its server was started, and the session was still there after its
         window had been closed.
    yes  opens its own view of its sessions ([lines] overview): `madeup overview --tells` opened it.
    yes  its models ([models]): `madeup models` gave 2: small, large.
    yes  who is signed in ([account]): `madeup login status` says that nobody is; `madeup login` signs in.

A «no» is no fault of your CLI: it is what a person does not get, and it says what would change it.

It ends with 0 when the CLI starts and says what it is doing, else with 1, so that a build can run it; a line that it
cannot read ends with 2. HAIDES need not be open, and nothing is written in its folders. The CLI runs in a new empty
folder, or in the one you give, and is ended as by a window that closes. Its server is started where none runs, as in
the app, and left running: a session that was tried stays in it.

### The check of a list

A CLI that lists its sessions is checked by its list, as HAIDES goes by it. The check starts one session with your line
and watches it there. It opens the session, closes that window, and opens it again. Then it reads the last output, stops
the session, opens it once more, and deletes it:

    This check sends one prompt to a model: «permission».
    Made up, with a list, as ~/.config/haides/clis/madeup-lists.toml describes it: /usr/bin/madeup, run in
    /tmp/haides-check-8uk2ov5d.

    yes  lists its sessions, wherever they were started ([sessions] list): `madeup sessions` listed 2 in 0.1 s.
    yes  starts a session ([sessions] prompt): `madeup start -- permission` ended after 0.2 s, and its list had it as
         17dd24b4.
    yes  says what it is doing ([sessions] state): its list said blocked; «permission» is what it calls the session.
    yes  says when it waits for a person ([sessions] reason): its list said that it waits for a permission.
    yes  can be opened again ([sessions] attach): `madeup attach 17dd24b4` opened it, and again after its window had
         been closed and after it had been stopped, with the prompt on its screen.
    yes  goes on when its window closes ([sessions] attach): its list had it still after its window had been closed, and
         said blocked.
    yes  its last output can be read ([sessions] output): `madeup output 17dd24b4` printed it, and last «permission».
    yes  can be stopped ([sessions] stop): `madeup stop 17dd24b4` ended its work, and its list said stopped.
    yes  can be deleted ([sessions] delete): `madeup delete 17dd24b4` took it out of the list.
    yes  opens its own view of its sessions ([lines] overview): `madeup overview` opened it.
    yes  its models ([models]): `madeup models` gave 2: small, large.
    yes  who is signed in ([account]): `madeup login status` says that nobody is; `madeup login` signs in.

It touches no other session. Where somebody starts one in the same folder at that moment, it cannot tell the two apart
and does nothing to either. A session that is not deleted, since no line of yours does it, stays in your list, and the
last lines of the check say which one it is.

## What goes wrong most

Seen in real CLIs that say their state, with what it did to a person.

- **At rest in the middle of a turn.** One said `idle` between two steps in 22 of 69 turns. HAIDES waits half a second
  before it believes a rest that follows work; a longer one reads as the end. Say `working` until the turn is over.
- **«Working» while a question waits.** Nobody is called, and the session stands still for an hour. Say `blocked` before
  you draw the question, and `working` once it is answered. An approval that is refused by itself after some minutes
  does the same to a person who comes back.
- **At rest on the way back.** A session that still works, or waits, and is opened again says `idle` first. No terminal
  can notice. The first word has to be the state the session is in.
- **At rest before it takes keys.** What was typed at the first `idle` was lost, six times of six. That is why a first
  prompt is an argument here, and why `prompt` is worth having.
- **A first picture without its input.** One drew its title row, and the line it reads from 0.2 s later; what was typed
  in between was thrown away. HAIDES keeps what a person types while your screen comes, until three rows of it can be
  read, or fewer for two seconds. Draw the input with the first of them.
- **A way back to nowhere.** The line was well made, the id in it was that of no session, and an empty one opened. The
  check looks for your prompt on the screen that comes back.
- **The token in every hand.** `OSC7577_TOKEN` was left in the environment of each command the CLI runs, and any of them
  could then say how the session comes back. HAIDES takes that word from the program it started alone; take the variable
  out all the same.
- **A list that says «at rest» of every session.** Worse than no list: nobody is ever called, and nothing shows that
  something is amiss. The state has to be the one of this moment, a question that waits before all.
- **Another session's state without its `id`.** A CLI with several windows told the work of one in the terminal of
  another, as if it were its own.
- **Two windows of one folder, started together.** Seven of twelve started, the others ended with «database is locked».
  HAIDES starts them one after the other; other programs do not. Wait for the lock.
- **Alive after its window has gone.** A session is opened again only when its last program has ended, and one took five
  seconds. End when the terminal hangs up (SIGHUP).
- **Nothing drawn when the size changes.** The pane comes back to an empty screen: it asks for a drawing by a change of
  size (SIGWINCH), and the whole screen has to follow, not the last line.
- **An error said after the last of many tries.** Three quarters of a minute of «working» in which nothing works. Try
  again a few times, then say `error`.
- **A start that is refused without a reason.** Where your program ends before its session is there, its terminal goes
  with it. HAIDES says the code, and of what your program wrote the last line that names an error, else the last one:
  let that line say what is wrong and what to do.

## What HAIDES never does

- It installs no hook, no extension and no plug-in in your CLI, and changes none of its settings.
- It reads no login and no key. Who is signed in is asked of your CLI, by the line in the file.
- It types nothing by itself. What reaches the program is what a person types, points at or drops there, what every
  terminal answers when it is asked, and, only when a person stops, hides or deletes a session at work, the keys of
  `interrupt` and the command of `end_commands`. With `[answer]` in the file, and only while a person lets a session
  lead the others, that session's orders are typed too, each into a session at rest
  ([how](sessions.md#one-session-leads-the-others)).
- It runs no line but those of the file, with the one program the file names, and none of them through a shell.
- It ends your program by a hang-up, as a terminal window that closes does, and ends none of its servers.
- It writes down nothing that your program says in words, its titles included.
