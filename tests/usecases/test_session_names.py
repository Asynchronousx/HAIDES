"""What a session is called, one story told with every kind of CLI: Claude Code (its stand-in), the made-up CLI whose
terminals the app keeps, the same with a server of its own and with a list of its own, and the files the app brings for
Codex, OpenCode, `agy`, Pi and Deep Agents Code, the made-up program standing in for each (none is run here). The words are those of
the list, of a notice and of the history. The rule itself is in `tests/unit/model/test_session_name.py`.

Would catch: a CLI whose new sessions are called by its folder or by nothing; a word that changes under the person's eyes
when the CLI tells its own id or when the app starts again; a name of the person's that a CLI's replaces.
"""
import asyncio                                                               # the app is one loop
import base64                                                                # how a program writes a title
import json                                                                  # what a CLI prints
from pathlib import Path                                                     # the files the app brings

import pytest                                                                # every kind

from ade.model.cli_description import filled, parse                          # what a file says
from tests.usecases.held_app_rig import FOLDER, TEXT, HeldApp                # the app, a described CLI beside Claude Code
from tests.usecases.rig import entry                                         # a session, as Claude Code lists it

BROUGHT = Path(__file__).resolve().parents[2] / "ade" / "clis"               # Codex, OpenCode, `agy`, Pi, `dcode`
LISTS = Path(__file__).resolve().parents[1] / "programs" / "madeup-lists.toml"  # one with a list of its own
ALONE = TEXT.partition("[server]")[0] + "[lines]" + TEXT.partition("[lines]")[2]  # nothing but its terminal keeps it
THEIRS = "01a2b3c4-0001-7000-8000-00000000000a"                              # an id of the CLI's own, made up


def brought(name: str) -> str:
    """The file of this CLI as the app brings it, for the made-up program."""
    text = (BROUGHT / f"{name}.toml").read_text(encoding="utf-8")
    return text.replace(f'name = "{name}"', 'name = "madeup"', 1).replace(f'program = "{name}"', 'program = "madeup"', 1)


class Kept:
    """A CLI whose terminals the app keeps, by its file `text`. Its program calls a session as its window's title, where
    the file knows one, else beside its state. `tells`: how the app hears the CLI's own id, for one that tells it late."""
    remembers = False                                                        # its program's words are in no file

    def __init__(self, text: str, tells: str = ""):
        """Nothing is started."""
        self.text, self.tells = text, tells
        self.window = parse(text, "madeup").title                            # `{name} | {folder}`, or none

    def ready(self, app: HeldApp) -> None:
        """Its server runs."""
        if (server := parse(self.text, "madeup").server) is not None:
            app.lines.prints[server.check] = (0, server.running)

    async def begins(self, app: HeldApp) -> str:
        """A person starts one and gives it no prompt: its key, and what it is to be called."""
        key = await app.started(prompt=None)
        assert app.its(key).session_id.startswith(key.partition("/")[2])     # the app's own id for it, not the CLI's
        return key

    async def does(self, app: HeldApp, state: str, name: str = "") -> None:
        """Its program says what it does, and what it calls the session once it has a name for it."""
        title = base64.b64encode(name.encode()).decode()
        if name and self.window:
            app.terminals[-1].emit(f"\x1b]2;{self.window.format(name=name, folder='project-1')}\x07".encode())
        app.says(f"state={state}" + (":kind=permission" if state == "blocked" else "")
                 + (f":title={title}" if name and not self.window else ""))
        await app.passes(0.3)

    async def opens(self, app: HeldApp, key: str) -> None:
        """A click on its row gives it a terminal again."""
        clicked = asyncio.ensure_future(app.do("select", session=key, now=True))
        await app.until(lambda: app.terminals and app.terminals[-1].opened)
        await clicked

    async def learnt(self, app: HeldApp, key: str) -> None:
        """The app knows the CLI's own id now."""
        if self.tells == "report":                                           # signed, when the first turn has ended
            app.tells("madeup", *filled(parse(self.text, "madeup").resume, id=THEIRS), cwd=FOLDER)
        if self.tells == "list":                                             # by the title, looked at twice
            ids = parse(self.text, "madeup").ids                             # in lines, or as one JSON answer
            answer = json.dumps({ids.at: [{ids.key: THEIRS, ids.name: "mend the bill"}]})
            app.lines.prints[ids.listed] = (0, answer if ids.key else f"{THEIRS}  mend the bill\n")
        for _ in range(20):                                                  # a list is looked at now and then
            await app.passes(2)
        assert app.its(key).raw["id"] and app.its(key).raw["id"][:8] != app.its(key).id  # it is opened by this one


class Listed:
    """A CLI that lists its sessions itself."""
    remembers, text = True, LISTS.read_text(encoding="utf-8").replace('name = "madeup-lists"', 'name = "madeup"')

    def ready(self, app: HeldApp) -> None:
        """Its list, as the last start of the app has left it."""
        app.lines.prints[("sessions",)] = (0, getattr(self, "printed", '{"sessions": []}'))

    async def begins(self, app: HeldApp) -> str:
        """Its list has a new one."""
        await self.does(app, "working")
        return "madeup/b81f03d2c4"

    async def does(self, app: HeldApp, state: str, name: str = "") -> None:
        """What its list says of the session now."""
        one = {"id": "b81f03d2c4", "folder": FOLDER, "title": name, "began": 1794508000, "changed": 1794508000,
               "doing": {"now": state, "for": "approval"}, "pid": 4242}
        self.printed = json.dumps({"sessions": [one]})
        self.ready(app)
        await app.sessions.poll_once("madeup/")

    async def opens(self, app: HeldApp, key: str) -> None:
        """Nothing: its list says all."""

    async def learnt(self, app: HeldApp, key: str) -> None:
        """It has had no other from the start."""
        assert app.its(key).id == "b81f03d2c4"


class ClaudeCode:
    """Claude Code's stand-in: what `claude agents` lists."""
    remembers, text, listed, talk = True, TEXT, (), f"3cc41e53{THEIRS[8:]}"  # the conversation it is at

    def ready(self, app: HeldApp) -> None:
        """Its list, as the last start of the app has left it; the server of the other CLI runs."""
        app.cli.entries = list(self.listed)

    async def begins(self, app: HeldApp) -> str:
        """Its list has a new one, with no name."""
        await self.does(app, "working")
        return "3cc41e53"

    async def does(self, app: HeldApp, state: str, name: str = "") -> None:
        """What it lists of the session now."""
        waits = {"status": "waiting", "waitingFor": "permission prompt"} if state == "blocked" else {}
        self.listed = (entry("3cc41e53", state=state, name=name or None, sessionId=self.talk, **waits),)
        self.ready(app)
        await app.sessions.poll_once()

    async def opens(self, app: HeldApp, key: str) -> None:
        """Nothing: its list says all."""

    async def learnt(self, app: HeldApp, key: str) -> None:
        """A `/clear`: the same row, another conversation."""
        self.talk = THEIRS
        await self.does(app, "blocked", "mend the bill")
        assert app.its(key).session_id == THEIRS


KINDS = {"claude code": ClaudeCode, "kept by the app": lambda: Kept(ALONE), "with a server": lambda: Kept(TEXT),
         "with a list": Listed, "codex": lambda: Kept(brought("codex"), "report"),
         "opencode": lambda: Kept(brought("opencode")), "agy": lambda: Kept(brought("agy"), "list"),
         "pi": lambda: Kept(brought("pi"), "report"),
         "deep agents code": lambda: Kept(brought("dcode"), "list")}


async def next_start(tmp_path, app: HeldApp, cli) -> HeldApp:
    """The app ends and starts again, over what it has left on the disk."""
    await app.end()
    again = HeldApp(tmp_path, app, cli.text)
    cli.ready(again)
    await again.begin()
    await again.passes(1)
    return again


@pytest.mark.parametrize("kind", KINDS)
def test_what_a_session_is_called_from_its_start_to_the_history(tmp_path, kind):
    """No name: the first eight signs of its id, in the notice with its folder. Then its CLI's name for it; after the app's
    next start that one where a file has it, else the same eight signs as before, whatever its CLI's own id is. The
    person's own name stays; taken back, it is as without one. The history says what the list said last."""
    async def story():
        cli = KINDS[kind]()
        app = HeldApp(tmp_path, text=cli.text)
        cli.ready(app)
        await app.begin()
        key = await cli.begins(app)
        short = (key.partition("/")[2] or key)[:8]                           # what a person reads of its id

        def called() -> tuple:
            """What the list calls it, and whether anybody has named it."""
            row, = app.rows()
            return row["name"], "unnamed" not in row

        def told() -> "tuple[str, str]":
            """The last notice."""
            return app.hub.state()["events"][-1]["title"], app.hub.state()["events"][-1]["body"]

        assert called() == (short, False) and len(short) == 8                # at the start
        await cli.does(app, "blocked")
        assert told() == (f"{short} in project-1 needs you", "project-1, needs approval")
        await cli.does(app, "working", "mend the bill")                      # after its first prompt
        assert called() == ("mend the bill", True)
        await cli.does(app, "blocked", "mend the bill")
        assert told() == ("mend the bill needs you", "project-1, needs approval")
        await cli.learnt(app, key)
        assert called() == ("mend the bill", True)

        app = await next_start(tmp_path, app, cli)
        assert called() == (("mend the bill", True) if cli.remembers else (short, False))
        await cli.opens(app, key)
        await cli.does(app, "working", "send the bill")                      # it says it again, or another
        assert called() == ("send the bill", True)
        await app.do("rename", session=key, label="mine")
        await cli.does(app, "done", "file the bill")
        assert called() == ("mine", True)                                    # nothing replaces it

        app = await next_start(tmp_path, app, cli)
        assert called() == ("mine", True)
        answer = await app.do("rename", session=key, label="")               # taken back
        last = "file the bill" if cli.remembers else short
        assert called() == (last, cli.remembers) and answer["name"] == last
        await app.do("hide", session=key)
        assert app.rows() == [] and (await app.do("history"))[0]["name"] == last
        await app.end()
    asyncio.run(story())
