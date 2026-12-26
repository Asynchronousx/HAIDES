"""Two accounts of Claude Code in the whole backend: the real wiring over the real adapters (`launcher.adapters_over`,
`build`, `start`), with a made-up `claude` that keeps one account per folder. The real `claude` is never run.

Each verb is done to a session of either account by the command that a page or a script sends, and the folder that each
run was given is read back. Both accounts hold a session of one short id and of one conversation, as a copied folder
does, so that nothing is right by luck. Would catch: a session of one account opened, stopped, restarted, deleted,
resumed or read with the other's folder, a credential of the app's start handed to an added account or kept from the
default one, or one account's list lost with the other's.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # a transcript's lines
import subprocess                                                            # a repository of the test's own
from pathlib import Path                                                     # folders

import pytest                                                                # one case a verb

from ade import launcher                                                     # the real composition
from ade.adapters.env import Env                                             # the environment of a start
from ade.model.own import all_listed                                         # whatever is listed is the app's own
from ade.model.source import full_key                                        # a row's key across the accounts
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a page's command; a script's
from tests.contract.made_up_claude import FOLDER, MadeUpClaude, session      # the program; an entry
from tests.fakes.browser import FakeBrowser                                  # no window is opened
from tests.fakes.file_manager import FakeFileManager                         # and no folder shown
from tests.usecases.rig import Sink                                          # a page's terminal socket

WORK, HOME = "claude@work", ""                                               # the added account; the default one
A, NEW = "0000000a", "000000a1"                                              # listed by both; the first one each starts
TALK, PAST = (f"00000000-0000-4000-8000-0000{id}" for id in (A, "0000000c"))  # a conversation; a past one
SCRIPT = Caller(Via.CONTROL, label="made-up caller")                         # a script, or another session
SECRET = "ANTHROPIC_API_KEY"                                                 # set where the app was started
GIT = ("git", "-c", "user.name=made up", "-c", "user.email=made-up@example.invalid")  # nobody's name


def repository(folder: Path) -> Path:
    """A repository with one commit and two changed files, `home.txt` and `work.txt`."""
    folder.mkdir()
    for name in ("home.txt", "work.txt"): (folder / name).write_text("before\n", encoding="utf-8")
    for args in (("init", "-q"), ("add", "-A"), ("commit", "-q", "-m", "made up")):
        subprocess.run([*GIT, *args], cwd=folder, check=True, capture_output=True, timeout=30)
    for name in ("home.txt", "work.txt"): (folder / name).write_text("after\n", encoding="utf-8")
    return folder


def told(config: Path, conversation: str, name: str, repo: Path) -> None:
    """The transcript of `conversation` in the account's folder: its first words, an edit and a page of `name`'s."""
    call = {"type": "tool_use", "id": "toolu_1", "name": "Edit", "input": {"file_path": str(repo / f"{name}.txt")}}
    lines = ({"type": "user", "message": {"role": "user", "content": f"asked at {name}"}, "cwd": str(repo)},
             {"type": "assistant", "message": {"role": "assistant", "content": [call]}, "cwd": str(repo),
              "timestamp": "2026-01-02T03:04:05.678Z"},                      # long before any process of a test
             {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_1"}]}},
             {"type": "frame-link", "frameUrl": f"https://example.invalid/{name}", "title": f"page of {name}"})
    path = config / "projects" / "-made-up" / f"{conversation}.jsonl"        # where Claude Code keeps it
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")


class Both:
    """The backend running over the made-up program, with a page at its pane: the default account, and `work`, which the
    page's command adds."""

    def __init__(self, root: Path):
        """Built; nothing is run."""
        self.claude, self.repo = MadeUpClaude(root), repository(root / "repo")  # the program; where all work
        self.folders = {HOME: self.claude.home / ".claude", WORK: root / "claude-work"}  # whose is which
        for (id, config), name in zip(self.folders.items(), ("home", "work")):
            self.claude.account(config, signed_in=True, who=f"{name}@example.invalid",
                                entries=[session(A, str(self.repo), name=f"at {name}")])
            told(config, TALK, name, self.repo), told(config, PAST, name, self.repo)  # one id, two contents
        self.backend, self.sink = self.built(), Sink()                       # the real wiring; a page

    def built(self) -> launcher.Backend:
        """One start of the app over these folders, nothing read yet."""
        adapters = launcher.adapters_over(Env(self.claude.environment(**{SECRET: "made-up"})))  # the real ones
        adapters.browser, adapters.file_manager, adapters.dialog = FakeBrowser(), FakeFileManager(), None
        adapters.claim = all_listed                                          # what each lists is drawn
        return launcher.build(adapters)

    async def __aenter__(self):
        """Started as the launcher starts it, a page at the pane, `work` added and read."""
        await launcher.start(self.backend)
        pane = self.backend.terminal
        page = pane.join(self.sink)
        self.sink.attach(pane, page), pane.resize(page, 100, 30)             # its size, told
        pane.report(page, "visible", True), pane.report(page, "on_screen", True)
        await self.does("account-add", name="work", folder=str(self.folders[WORK]))
        await self.until(lambda: len(self.drawn()) == 2, "both listed")      # side by side
        return self

    async def __aexit__(self, *_said):
        """Stopped as the launcher stops it: the pane's client is hung up."""
        await launcher.stop(self.backend)

    async def does(self, command: str, /, caller: Caller = PAGE_CALLER, **args) -> object:
        """One command, which must work; what it answers."""
        answer = await self.backend.table.call(command, args, caller)
        assert answer["ok"] is True, (command, args, answer)
        return answer["result"]

    async def until(self, seen, what: str) -> None:
        """Wait until `seen()` holds, ten seconds at most."""
        for _ in range(1000):
            if seen(): return
            await asyncio.sleep(0.01)
        raise AssertionError(f"never: {what}")

    def drawn(self) -> list[str]:
        """The keys of the list, in order."""
        return [row["key"] for row in self.backend.hub.state()["rows"]]

    def bar(self) -> str:
        """What the list's bar says is wrong; nothing: empty."""
        return (self.backend.hub.state()["rows_problem"] or {}).get("message", "")

    def shown(self, id: str, key: str) -> bool:
        """Whether the pane holds what `claude attach` prints for this session of this account."""
        return f"attached to {key} in {self.folders[id]}".encode() in b"".join(self.sink.out)


async def _open(app, id):
    """A person opens the session in the pane."""
    await app.does("select", session=full_key(id, A), now=True)
    await app.until(lambda: app.shown(id, A), "its own session in the pane")


async def _script(app, id):
    """A script starts one."""
    answer = await app.does("start", SCRIPT, folder=str(app.repo), **({"source": "work"} if id else {}))
    assert answer["key"] == full_key(id, NEW) in app.drawn()


async def _start(app, id):
    """A person starts one in the pane; it is then opened there."""
    answer = await app.does("start", folder=str(app.repo), **({"source": id} if id else {}))
    assert answer["key"] == full_key(id, NEW) == app.backend.hub.view.selected
    await app.until(lambda: app.shown(id, NEW), "the new session in the pane")


async def _resume(app, id):
    """A person goes on with a past conversation of that account, listed by its own first words."""
    listed = await app.does("resumable", folder=str(app.repo), **({"source": "work"} if id else {}))
    assert [row["session_id"] for row in listed["rows"]] == [full_key(id, PAST)]  # the open one is not offered
    await app.does("resume", session_id=full_key(id, PAST), folder=str(app.repo))
    await app.until(lambda: app.backend.hub.view.selected == full_key(id, NEW), "the resumed session selected")


def _act(command: str):
    """One command on the session itself."""
    async def act(app, id):
        await app.does(command, session=full_key(id, A))
    return act


@pytest.mark.parametrize("does, line", [
    (_open, ("attach", A)), (_script, ("--bg",)), (_start, ("--bg",)), (_resume, ("--resume", PAST)),
    (_act("stop"), ("stop", A)), (_act("restart"), ("respawn", A)), (_act("logs"), ("logs", A)),
    (_act("delete"), ("rm", A))], ids=("attach", "script", "start", "resume", "stop", "restart", "logs", "delete"))
def test_each_verb_runs_on_the_account_of_its_session(tmp_path, does, line):
    """Done to one of the default account, then to one of `work`: one run each, with that account's folder and its
    environment. No other run of the test is given a folder and a credential of the app's start together."""
    async def case():
        async with Both(tmp_path) as app:
            for id in (HOME, WORK): await does(app, id)
            return app
    app = asyncio.run(case())
    assert app.claude.whose(*line) == [None, str(app.folders[WORK])]         # none set for the default one
    given = {(run["env"][FOLDER], run["env"][SECRET]) for run in app.claude.runs()}  # every run there was
    assert given == {(None, "made-up"), (str(app.folders[WORK]), None)}


def test_the_next_session_of_a_repository_begins_as_the_last_one_after_a_restart_too(tmp_path):
    """The account of the person's last start there and its model are in a file of the app's own, which a script's start
    leaves alone. Another start of the app reads it, and answers for a worktree that git has made elsewhere."""
    async def case():
        async with Both(tmp_path) as app:
            kept = app.backend.adapters.env.app_dirs().data / "starts.json"
            await _script(app, WORK)
            before = kept.exists()
            await app.does("start", folder=str(app.repo), source="work", model="opus", effort="auto")
        subprocess.run([*GIT, "worktree", "add", "-q", str(tmp_path / "side")], cwd=app.repo, check=True, timeout=30)
        app.backend = app.built()                                            # the next start of the app
        await launcher.start(app.backend)
        said = [await app.does("start-choice", folder=str(folder)) for folder in (tmp_path / "side", tmp_path)]
        await launcher.stop(app.backend)
        return app, before, json.loads(kept.read_text(encoding="utf-8")), kept.stat().st_mode & 0o777, said
    app, before, held, mode, said = asyncio.run(case())
    assert before is False and mode == 0o600
    assert held == {"version": 1, "folders": [{"folder": str(app.repo), "source": WORK}],
                    "accounts": [{"source": WORK, "model": "opus", "effort": None, "recent": ["opus"]}]}
    its = {"source": WORK, "model": "opus", "effort": "auto", "dropped": {}, "recent": ["opus"]}
    assert said == [{**its, "ask": False, "repository": True}, {**its, "ask": True, "repository": False}]  # there; in a
                                                                             # folder never used, which none holds


def test_a_session_of_no_account_starts_another(tmp_path):
    """Whichever account it runs on: only the session that leads the others gives them work."""
    # Catches: an agent at work that sends a folder to an account by leaving a word out.
    def inside(id): return Caller(Via.CONTROL, session(id, "/")["sessionId"], "made-up caller")  # a program in it

    async def case():
        async with Both(tmp_path) as app:
            folder = str(app.repo)
            return app, [await app.backend.table.call("start", {"folder": folder}, inside(id)) for id in (A, "x")]
    app, answers = asyncio.run(case())
    assert [one["ok"] for one in answers] == [False] * 2 and app.claude.whose("--bg") == []


def test_a_deleted_session_leaves_the_other_accounts_of_that_id(tmp_path):
    """The same short id in both: only the one named goes, in the list and in its account's folder."""
    async def case():
        async with Both(tmp_path) as app:
            await app.does("delete", session=full_key(WORK, A))
            return app, app.drawn()
    app, drawn = asyncio.run(case())
    assert drawn == [A] and [len(app.claude.state(one)["entries"]) for one in app.folders.values()] == [1, 0]


def test_what_a_session_did_is_read_in_its_own_accounts_folder(tmp_path):
    """One conversation id in both folders, two histories: the pages, the changes and the first words of each."""
    async def case():
        async with Both(tmp_path) as app:
            read = []
            for id in (HOME, WORK):
                key, whose = full_key(id, A), {"source": "work"} if id else {}
                pages, changes = await app.does("artifacts", session=key), await app.does("diff", session=key)
                past = await app.does("resumable", folder=str(app.repo), **whose)
                read.append(([page["title"] for page in pages], [file["path"] for file in changes["first"]],
                             [(row["session_id"], row["prompt"]) for row in past["rows"]]))
            return read
    assert asyncio.run(case()) == [(["page of home"], ["home.txt"], [(PAST, "asked at home")]),
                                   (["page of work"], ["work.txt"], [(full_key(WORK, PAST), "asked at work")])]


def test_a_list_that_fails_costs_its_own_account_alone(tmp_path):
    """`work` cannot be listed any more: the bar says so by its name, and what starts on the default one still shows."""
    async def case():
        async with Both(tmp_path) as app:
            app.claude.account(app.folders[WORK], code=1)
            app.claude.account(app.folders[HOME], entries=[session(id, str(app.repo)) for id in (A, "0000000b")])
            await app.until(lambda: "0000000b" in app.drawn() and app.bar(), "both read again")
            return app.bar(), app.drawn()
    bar, drawn = asyncio.run(case())
    assert bar.startswith("Claude Code (work): ") and "the made-up list failed" in bar
    assert sorted(drawn) == [A, "0000000b"]                                  # none of `work`'s, as if it were known


def test_a_login_signs_in_the_account_it_names(tmp_path):
    """Nobody is signed in to `work`: the bar says so, with the line for a terminal. The login opened in the pane runs
    in its folder; at its end the bar has nothing more to say. The default account goes on with the credential that the
    app was started with, which `work` never gets."""
    async def case():
        async with Both(tmp_path) as app:
            app.claude.account(app.folders[WORK], signed_in=False)
            await app.does("account-forget", source="work")
            await app.does("account-add", name="work", folder=str(app.folders[WORK]))
            await app.until(app.bar, "said that nobody is signed in")
            said = app.bar()
            await app.does("account-login", source="work")
            await app.until(lambda: not app.bar(), "signed in")
            return app, said, [(await app.does("account", **whose))["who"] for whose in ({}, {"source": "work"})]
    app, said, who = asyncio.run(case())
    assert said.startswith("Claude Code (work) is not signed in")
    assert said.endswith(f"CLAUDE_CONFIG_DIR={app.folders[WORK]} claude auth login")
    assert app.claude.whose("auth", "login") == [str(app.folders[WORK])]
    assert who == ["the credential's account", "work@example.invalid"]


def test_a_sign_out_reaches_the_account_it_names_and_no_other(tmp_path):
    """`work` signed out by its own folder's line: it stays in the list with its session, and says that nobody is signed
    in; the usual account's login is as it was. A script cannot ask for it."""
    async def case():
        async with Both(tmp_path) as app:
            refused = await app.backend.table.call("account-logout", {"source": "work"}, SCRIPT)
            answer = await app.does("account-logout", source="work")
            await app.until(app.bar, "said that nobody is signed in")
            return app, refused, answer, len(app.drawn()), (await app.does("account", source="work"))["state"]
    app, refused, answer, rows, state = asyncio.run(case())
    assert refused["ok"] is False and answer == {"pane": False, "state": "out"} and (rows, state) == (2, "out")
    assert app.claude.whose("auth", "logout") == [str(app.folders[WORK])]    # one run, in its own folder
    assert [app.claude.state(app.folders[id])["signed_in"] for id in (HOME, WORK)] == [True, False]
