"""A coding CLI that lists its sessions itself, added by a person, in the whole backend (`test_added_cli.App`): what a
page and a script do to Claude Code's sessions they do to its own, by the same commands, and the pane shows them by its
own line.

Would catch: a CLI with a list taken for one whose terminals the app keeps, a session that cannot be stopped or read
because another CLI's words were expected, one from another terminal that is in the list without being asked for, or
work that ends with the app.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # the app's log

import pytest                                                                # both CLIs

from tests.contract.test_added_cli import SCRIPT, App                        # the backend; a script
from tests.usecases.check_rig import PROGRAMS                                # where the description lies
from tests.usecases.held_rig import MadeUp, until                            # the program, and what a test starts
from tests.usecases.source_rig import until_true                             # a command asked again and again
from tests.usecases.test_check_listed import started                         # as a person does, in another terminal

NAME, LISTS = "madeup-lists", "Lists"                                        # its description; an account of it
FILE = (PROGRAMS / f"{NAME}.toml").read_text(encoding="utf-8")
SECRET = "work 4711.5"                                                       # a person's first words, for no log
QUICK = {"MADEUP_WAIT_S": "0.05"}                                            # nobody answers it in this pane: a page's
                                                                             # own terminal would


def run(test) -> None:
    """`test(app)`, a coroutine, over the backend with an account of that CLI. All that was started ends."""
    async def case():
        made = MadeUp()
        try:
            app = await App(made, FILE, **QUICK).begin()
            try:
                await app.does("account-add", name=LISTS, cli=NAME)
                await test(app)
            finally:
                await app.end()
        finally:
            await made.end()
    asyncio.run(case())


@pytest.mark.parametrize("source, shown, said, after", [
    ("", "attached to 000000a1", "logs 000000a1", "done"), (LISTS, "# work 4711.5", SECRET, "stopped"),
], ids=["claude", "with a list"])
def test_each_command_does_to_its_sessions_what_it_does_to_the_apps_own(source, shown, said, after):
    """Started by a person, so it is in the pane; read, stopped, opened again by a click, and deleted. One that a script
    starts is listed as well. What differs is the CLI's own word for a session that was stopped."""
    async def test(app):
        named = {"source": source} if source else {}
        key = (await app.does("start", folder=str(app.made.work), prompt=SECRET, **named))["key"]
        await until(lambda: app.rows().get(key) == "working" and app.shows(shown))
        other = (await app.does("start", SCRIPT, folder=str(app.made.work), prompt="hello", **named))["key"]
        assert other != key and set(app.rows()) == {key, other}
        assert (await app.does("logs", session=key))["stdout"].strip() == said
        await app.does("stop", session=key)
        await until(lambda: app.rows()[key] == after)
        app.sink.out.clear()                                                 # what its first window had shown
        await app.does("select", session=key, now=True)
        await until(lambda: app.shows(shown))                                # by its id, though it did not run
        await app.does("delete", session=key)
        await until(lambda: set(app.rows()) == {other})
        assert "4711" not in app.log.read_text(encoding="utf-8")             # its prompt, in whichever line it stood
    run(test)


def test_one_from_another_terminal_is_found_and_taken_in():
    """It is not in the list by itself; a person takes it in, and it is there as any other, with what it waits for. The
    account forgotten, it goes on; the account added again, it is there, though the app keeps nothing of its own."""
    async def test(app):
        id = started(app.made, "permission")                                 # as in a terminal beside the app
        await until_true(lambda: app.does("elsewhere"))                      # found by the next look at the list
        there, = await app.does("elsewhere")
        assert app.rows() == {} and there["key"].endswith(f"/{id}")
        await app.does("adopt", session=there["key"])
        row, = app.backend.hub.state()["rows"]
        assert (row["key"], row["state"], row["name"]) == (there["key"], "blocked", "permission")
        await until(lambda: app.shows("state blocked"))                      # selected, it opens as one of the app's
        await app.does("account-forget", source=LISTS)
        assert app.rows() == {} and [state for _, state, _ in app.made.listed()] == ["blocked"]
        await app.does("account-add", name=LISTS, cli=NAME)
        await until(lambda: app.rows() == {there["key"]: "blocked"})
    run(test)


def test_two_accounts_of_it_have_a_list_each():
    """The second in a folder of its own, which every line on it is given: a session is listed, shown and stopped where
    it was started, and the other account's is left as it is."""
    async def test(app):
        made, homes = app.made, (app.made.home, app.made.folder / "w")
        try:
            await app.does("account-add", name="work", cli=NAME, folder=str(homes[1]))
            keys = [(await app.does("start", SCRIPT, folder=str(made.work), prompt="permission", source=name))["key"]
                    for name in (LISTS, "work")]
            assert [key.rpartition("/")[0] for key in keys] == [NAME, f"{NAME}@work"]
            await until(lambda: app.rows() == dict.fromkeys(keys, "blocked"))
            await app.does("select", session=keys[1], now=True)
            await until(lambda: app.shows("state blocked"))
            await app.does("stop", session=keys[1])
            await until(lambda: app.rows() == {keys[0]: "blocked", keys[1]: "stopped"})
            for made.home, key, state in zip(homes, keys, ("blocked", "stopped")):  # by the CLI's own word
                assert [(id, now) for id, now, _ in made.listed()] == [(key.rpartition("/")[2], state)]
        finally:
            made.home = homes[1]                                             # the server of the second account
            made.server("stop")
            made.home = homes[0]
    run(test)


def test_the_app_started_again_has_them_by_the_list_alone():
    """Nothing of a session is kept but that it is the app's own: its state is the one of this moment."""
    async def test(app):
        key = (await app.does("start", SCRIPT, folder=str(app.made.work), prompt="permission", source=LISTS))["key"]
        await app.end()
        again = await App(app.made, FILE, **QUICK).begin()
        try:
            await until(lambda: again.rows() == {key: "blocked"})
            await again.does("stop", session=key)
            await until(lambda: again.rows() == {key: "stopped"})
        finally:
            await again.end()
    run(test)


def test_its_models_are_judged_by_nobody_before_it_has_listed_them():
    """A page shows the model of the last start at once, and a start that names none runs with it: neither waits for the
    CLI, nor is refused because it has not answered yet. Once it has, a model that is not in its list is refused."""
    async def test(app):
        async def began(app, *caller, **named) -> list[str]:
            """The line of a start that worked, as the log has it."""
            await app.does("start", *caller, folder=str(app.made.work), prompt="hello", source=LISTS, **named)
            said = [json.loads(line) for line in app.log.read_text(encoding="utf-8").splitlines()]
            return [event["argv"] for event in said if event["kind"] == "launch"][-1][1:-2]
        assert await began(app, SCRIPT, model="auto", effort="auto") == ["start"]  # left to the CLI
        first = await began(app, model="b-2")                                # a person's
        (app.made.home / "signed-in").touch()                                # its CLI is asked for no list before
        await app.end()
        again = await App(app.made, FILE, **QUICK).begin()
        try:
            assert first == await began(again, SCRIPT) == ["start", "--model", "b-2"]
            await until_true(lambda: known(again))
            wrong = await again.backend.table.call("start", {"folder": "/", "source": LISTS, "model": "c-3"}, SCRIPT)
            assert wrong["ok"] is False and "c-3" in wrong["error"]
        finally:
            await again.end()

    async def known(app) -> bool:
        """Whether its CLI has answered."""
        return bool((await app.does("models", source=LISTS))["models"])
    run(test)


def test_one_that_its_list_has_no_more_comes_back_with_it():
    """Asleep after the computer was off, where that CLI's server does not run yet: the row keeps its place, says that
    it sleeps and promises nothing. Gone while the app runs, it goes from there as well. Listed again, it is there."""
    async def test(app):
        key = (await app.does("start", SCRIPT, folder=str(app.made.work), prompt="permission", source=LISTS))["key"]

        async def there_again() -> None:
            """Its server runs, and has it: opened by the CLI's own way, beside the app."""
            app.made.server("start")
            await app.made.view("--session", key.rpartition("/")[2])
            await until(lambda: again.rows() == {key: "idle"})
        await app.end()
        app.made.server("stop")                                              # and all it had with it
        again = await App(app.made, FILE, **QUICK).begin()
        try:
            await until(lambda: key in again.rows())
            row, = again.backend.hub.state()["rows"]
            assert (row["words"], row["actions"]) == ("asleep", ["select", "hide", "rename"])
            assert row["hint"].endswith(f"({LISTS}) does not list it now")   # the account by its name
            await again.does("select", session=key, now=True)
            assert again.backend.hub.state()["terminal"]["card"]["opens"] is False  # as the row has it
            await there_again()
            app.made.server("stop")
            await until(lambda: again.rows() == {})
            await there_again()
        finally:
            await again.end()
    run(test)
