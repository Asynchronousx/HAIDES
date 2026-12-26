"""Coding CLIs that a file describes, each in the app only once a person has added it (`usecases/accounts`,
`usecases/held`). On the rig: the real wiring over the fakes, the files really read. Would catch: a CLI that is in the
app because it is on the computer, a line run or a file read for one that nobody has added, two accounts that share a
folder or an id, a session lost with its description, or work that ends because its account leaves the list.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # an account with no name

import pytest                                                                # one case a refusal

from ade import launcher                                                     # the start and the end
from ade.model.cli_cells import cells_of                                     # a drawing as it is pushed
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the systems' names
from ade.model.settings import Settings                                      # a cap a person set
from ade.model.source_list import AddedSource                                # an account, as it is kept
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a page's command; an outside caller's
from tests.usecases.accounts_rig import PLACE, accounts_of, denied, done, logged, rig_of, started  # the commands
from tests.usecases.clis_rig import HERE, ONE, USUAL, WORK, Clis, app_of, asked, says, until  # the computer
from tests.usecases.rig import FOLDERS                                       # folders that are there
from tests.usecases.two_rig import A, drawn                                  # a listed session; a page's rows

SCRIPT = Caller(Via.CONTROL, label="made-up caller")                         # a script, or another session
THE_APPS = {"cli": "claude", "label": "Claude Code", "program": "claude", "found": True, "added": True, "several": True,
            "called": "Claude Code 2"}
OF_ONE = {"cli": "one", "label": "One", "program": "one", "found": True, "added": False, "several": True,
          "called": "One", "letter": "O"}
OF_TWO = {"cli": "two", "label": "Two", "program": "two-cli", "found": True, "added": False, "several": False,
          "letter": "T"}
ONE_IS = {"source": "one", "name": "One", "cli": "one", "folder": None, "problem": None}  # as `accounts` has it


def add_one(rig, **more): return done(rig, "account-add", **{"name": "One", "cli": "one", **more})  # as it is


def test_with_none_added_nothing_is_different(tmp_path):
    """The same tree for a page as in an app that knows of no such CLI, through a start, a read and an end; no file is
    read for them, nothing kept, no program looked for or run."""
    async def case():
        clis, seen = Clis(tmp_path), []
        for rig in (app_of(clis, A), rig_of(tmp_path / "app-1", A)):
            trees = []
            rig.hub.subscribe(lambda tree, trees=trees: trees.append(repr(tree)))
            await started(rig)
            await done(rig, "select", session=A, now=True)
            await rig.settle()
            await launcher.stop(rig.backend)
            seen.append((trees, rig.log.events, [pty.opened.argv for pty in rig.ptys]))
        return clis, seen
    clis, (with_them, without) = asyncio.run(case())
    assert repr(with_them).replace("/app-0/", "/app-1/") == repr(without) and len(with_them[0]) > 3  # every push of it
    assert (clis.reads, clis.lines.ran, clis.outlive.started, clis.store.writes) == (0, [], [], [])


@pytest.mark.parametrize("host, line", [(LINUX, "get one | sh"), (MACOS, "get one | sh"), (WINDOWS, None)])
def test_how_its_maker_says_to_get_it_is_told_and_never_run(tmp_path, host, line):
    """The line for this system beside the page and the drawing, whether the program is there or not."""
    # Catches: a line of another system, a system with none given another's, a line that is run.
    async def case():
        clis = Clis(tmp_path)
        clis.file("one").write_text('sign = "M3 3h8"\n' + ONE + '\n[install]\npage = "https://one.example/get"\nunix = "get one | sh"\n')
        rig = await started(app_of(clis, A)); held = rig.backend.held
        held._parts = replace(held._parts, host=host)                        # another system's app
        (clis.bin / "one").unlink()
        return (await done(rig, "accounts"))["addable"], clis.lines.ran
    (_, one, two), ran = asyncio.run(case())
    assert (one["found"], one["page"], one.get("install")) == (False, "https://one.example/get", line)
    assert (one["sign"], one["line"]) == (cells_of("M3 3h8"), "M3 3h8")      # its drawing, in cells and as the line
    assert "page" not in two and "install" not in two and "letter" not in one and ran == []


@pytest.mark.parametrize("host, there", [(LINUX, ["one", "two"]), (WINDOWS, ["two"])])
def test_a_cli_is_offered_only_where_it_runs(tmp_path, host, there):
    """By `systems` of its file: on another system it is neither in the box nor added by its name."""
    # Catches: a CLI offered where its makers do not support it.
    async def case():
        clis = Clis(tmp_path)
        clis.file("one").write_text('systems = ["linux", "macos"]\n' + ONE)
        rig = await started(app_of(clis, A)); held = rig.backend.held
        held._parts = replace(held._parts, host=host)                        # another system's app
        offered = [one["cli"] for one in (await done(rig, "accounts"))["addable"] if one["cli"] != "claude"]
        return offered, await rig.table.call("account-add", {"cli": "one", "name": "One"}, PAGE_CALLER)
    offered, added = asyncio.run(case())
    assert offered == there and added["ok"] == ("one" in there), added


def test_what_can_be_added_is_told_to_whoever_asks(tmp_path):
    """Each file's name and label, whether its program is there and its usual account here, whether it takes more; a
    file that cannot be used, with the reason. The files are read then, and nothing is run."""
    async def case():
        clis = Clis(tmp_path)
        rig = await started(app_of(clis, A))
        first = await rig.table.call("accounts", {}, SCRIPT)                 # anybody may ask
        await add_one(rig, name="work", folder=WORK.home)
        in_a_folder = (await done(rig, "accounts"))["addable"]
        await add_one(rig)
        (clis.bin / "two-cli").unlink()                                      # taken off the computer
        reads, ran = clis.reads, len(clis.lines.ran)
        then = await done(rig, "accounts")
        return clis, first["result"], in_a_folder, then, clis.reads - reads, len(clis.lines.ran) - ran
    clis, first, in_a_folder, then, reads, ran = asyncio.run(case())
    assert first["addable"] == [THE_APPS, OF_ONE, OF_TWO]
    second = {**OF_ONE, "called": "One 2"}                                   # one in a folder is not its usual account,
    assert in_a_folder == [THE_APPS, second, OF_TWO]                         # and has the first number
    assert [one["name"] for one in first["accounts"]] == ["Claude Code"]
    bad, = first["unusable"]
    assert bad["file"] == str(clis.file("bad")) and "label" in bad["why"]    # the key it lacks
    assert then["addable"] == [THE_APPS, {**OF_ONE, "added": True, "called": "One 3"}, {**OF_TWO, "found": False}]
    told = {**ONE_IS, "name": "One 2", "unnamed": "One 2"}                   # the second of its CLI, with no name
    assert (then["accounts"][2], reads, ran) == (told, 1, 0)


def test_a_cli_is_added_as_it_is_and_then_in_a_folder(tmp_path):
    """Its usual account with no folder and nothing set, one more with the folder in its variable; each is in the file,
    in the tree a page is told, and starts a session of its own."""
    async def case():
        rig = await started(app_of(Clis(tmp_path), A))
        answers = [await add_one(rig), await add_one(rig, name="work", folder=WORK.home)]
        began = [await asked(rig, source=name) for name in ("One", "one@work")]  # by its name, by its id
        return rig, answers, began
    rig, answers, began = asyncio.run(case())
    its = {"source": WORK.id, "name": "work", "cli": "one", "folder": WORK.home, "problem": None, "unnamed": "One 2"}
    assert answers == [{**ONE_IS, "made": False, "signed_in": True}, {**its, "made": True, "signed_in": True}]
    assert rig.adapters.added.sources == (replace(USUAL, label=""), WORK) and rig.adapters.added.made == [WORK.home]
    assert [(one["id"], one["label"]) for one in rig.hub.state()["sources"]] == [
        ("", "Claude Code"), ("one", "One"), ("one@work", "One (work)")]
    assert [(one["cli"], one["account"], one.get("name"), one.get("letter")) for one in rig.hub.state()["sources"]] == [
        ("claude", "", "Claude Code", None), ("one", "", "One", "O"), ("one", "work", None, None)]  # told apart
    assert [one["ok"] for one in began] == [True, True] and [pty.opened.cwd for pty in rig.ptys] == [HERE, HERE]
    assert [pty.opened.env.get("ONE_HOME") for pty in rig.ptys] == [None, WORK.home]
    assert [one["result"]["key"].rpartition("/")[0] for one in began] == ["one", "one@work"]
    assert drawn(rig) == [one["result"]["key"] for one in reversed(began)] + [A]  # the newest first


def test_a_cli_added_first_under_a_name_keeps_its_own(tmp_path):
    """The account is «home» and the CLI is One: a page is told the two apart."""
    # Catches: a CLI drawn everywhere under the name of its first account.
    async def case():
        rig = await started(app_of(Clis(tmp_path), A))
        await add_one(rig, name="home")
        return rig.hub.state()["sources"][1]
    one = asyncio.run(case())
    assert (one["label"], one["name"], one["account"]) == ("One (home)", "One", "home")


@pytest.mark.parametrize("args, says", [
    ({"cli": "three"}, "no file describes a coding CLI called three; those described: one, two"),
    ({"cli": "bad"}, "the file that describes bad cannot be used: "),
    ({"cli": "two", "folder": "/home/user/two"}, "Two has one account on a computer: nothing tells it to read another"),
    ({"cli": "two", "name": "one"}, "there is an account called one already"),
    ({"cli": "one", "folder": WORK.home}, f"that folder is the account work already: {WORK.home}"),
    ({"cli": "one", "folder": PLACE + "/x"}, f"that folder is inside the folder of the account Claude Code: {PLACE}"),
    ({"cli": "one", "folder": "/set/by/hand"}, "that folder is the account One already: /set/by/hand"),
    ({"cli": "one", "folder": "work"}, "the folder of an account is a whole path (~ is not read here): 'work'"),
    ({"cli": "two"}, "Two is not found: its program is called two-cli, looked for on the PATH this app sees")])
def test_what_cannot_be_added_is_refused_in_words_and_changes_nothing(tmp_path, args, says):
    """No such CLI, a file that cannot be used, a folder that its CLI cannot be told or that is another account's, an
    account that is here, a program that is not there. No folder is made, and the file is not written."""
    async def case():
        clis = Clis(tmp_path)
        clis.variables["ONE_HOME"] = "/set/by/hand"                          # its usual account's, at the app's start
        rig = app_of(clis, A, sources=(USUAL, WORK))
        rig.adapters.accounts.current = PLACE                                # the default account's
        await started(rig)
        (clis.bin / "two-cli").unlink()
        before = await accounts_of(rig)
        said = await denied(rig, "account-add", **{"name": "new", **args})
        return rig, said, before == await accounts_of(rig)
    rig, said, same = asyncio.run(case())
    assert said.startswith(says) and same and logged(rig, "command.error") == []  # a refusal, no fault
    assert rig.adapters.added.made == rig.adapters.added.writes == []


def test_a_second_account_goes_beside_the_usual_one_where_its_cli_can_be_told(tmp_path):
    """With no folder named the first is the CLI's usual account; the next has a folder below the home, called as the
    one its file names, or as the CLI is. A CLI that takes no folder has one account, and says so."""
    # Catches: a person asked for a path; a folder made for a CLI that never reads it.
    async def case():
        clis = Clis(tmp_path)
        rig = await started(app_of(clis, A))
        home = str(rig.adapters.env.app_dirs().home)
        said = [(await add_one(rig, name=name))["folder"] for name in ("One", "work")]
        clis.file("one").write_text(ONE.replace("[account]\n", '[account]\nfolder = ".its/own"\n'), encoding="utf-8")
        said.append((await add_one(rig, name="third"))["folder"])            # as its file has it from now on
        await add_one(rig, name="Two", cli="two")
        return home, said, await denied(rig, "account-add", name="new", cli="two"), rig.adapters.added.made
    home, said, refused, made = asyncio.run(case())
    assert said == [None, f"{home}/.one-work", f"{home}/.its/own-third"] and made == said[1:]
    assert refused == "the usual account of Two is here already: it is called Two"


def test_the_usual_folder_of_a_cli_is_no_second_account(tmp_path):
    """The one its file names, when no variable names another: its sessions are in the app once."""
    # Catches: one conversation in two rows, under two accounts that are one.
    async def case():
        clis = Clis(tmp_path)
        clis.file("one").write_text(ONE.replace("[account]\n", '[account]\nfolder = ".one"\n'), encoding="utf-8")
        rig = await started(app_of(clis, A))
        usual = str(rig.adapters.env.app_dirs().home / ".one")
        said = [await denied(rig, "account-add", name="new", cli="one", folder=usual)]
        clis.variables["ONE_HOME"] = "/set/by/hand"                          # then it is another
        return usual, said, await add_one(rig, name="new", folder=usual)
    usual, said, added = asyncio.run(case())
    assert said == [f"that folder is the account One already: {usual}"] and added["folder"] == usual


def test_an_id_is_never_what_another_account_is_called(tmp_path):
    """An account of Claude Code is called `one`, as the CLI added after it: a start that names it still goes there."""
    async def case():
        rig = await started(app_of(Clis(tmp_path), A))
        await done(rig, "account-add", name="one", folder=PLACE)
        added = await add_one(rig, name="Uno")
        return added["source"], rig.backend.sources.named("one"), rig.backend.sources.named("uno")
    assert asyncio.run(case()) == ("one@uno", "claude@one/", "one@uno/")


def test_an_account_nobody_is_signed_in_to(tmp_path):
    """The answer says so, and the account's own words, with what signs in to it and not to the usual one, while the bar
    is quiet: the list holds no session of it. Its own line in the pane, with its folder, at whose end nothing more is
    said."""
    async def case():
        clis = Clis(tmp_path)
        clis.lines.prints[("login", "status")] = (1, "")                     # nobody is
        rig = await started(app_of(clis, A))
        rig.join()                                                           # the pane
        answer = await add_one(rig, name="work", folder=WORK.home)
        bar, said = rig.hub.state()["rows_problem"], await wrong(rig)
        await done(rig, "account-login", source="work")
        login = rig.pty.opened
        clis.lines.prints[("login", "status")] = (0, "")
        rig.pty.end(0)
        for _ in range(50): await asyncio.sleep(0.001)                       # its program is looked for once more
        return answer, bar, said, login, await wrong(rig)
    async def wrong(rig):
        return (await done(rig, "accounts"))["accounts"][1]["problem"]       # beside its name
    answer, bar, said, login, after = asyncio.run(case())
    assert answer["signed_in"] is False and answer["problem"] == said and bar is None
    assert said == "One (work) is not signed in. To sign in: ONE_HOME=/home/user/one-work one login"
    assert (login.argv, login.env["ONE_HOME"]) == (("one", "login"), WORK.home) and after is None


def test_one_that_does_not_answer_is_added_in_words_and_asked_on(tmp_path):
    """The form is answered after four seconds; its CLI is asked on, and what it says then stands beside its name."""
    # Catches: «adding…» for 22 s; an account that is told as fine for ever because its first answer was late.
    async def case():
        clis = Clis(tmp_path)
        rig = await started(app_of(clis, A))
        clis.lines.prints[("login", "status")] = (1, "")                     # nobody is signed in, but it is slow to say
        clis.lines.gate = asyncio.Event()
        adding = asyncio.ensure_future(add_one(rig))
        await until(lambda: clis.lines.ran, "its first question")
        await rig.clock.advance(3.9)
        early = adding.done()
        await rig.clock.advance(0.2)
        answer = await asyncio.wait_for(adding, 1)
        clis.lines.gate.set()
        for _ in range(50): await asyncio.sleep(0.001)
        return early, answer, (await accounts_of(rig))[1]["problem"]
    early, answer, then = asyncio.run(case())
    assert not early and (answer["signed_in"], answer["source"]) == (None, "one")
    assert answer["problem"] == "no answer from One within 4 s. It is added, and it is asked again by itself"
    assert then.startswith("One is not signed in")


def test_the_next_start_has_each_account_with_its_sessions(tmp_path):
    """Kept and read before the list; the one that was at work gets its terminal back by itself, that of the row at rest
    waits for a click. What was hidden stays so."""
    async def case():
        clis = Clis(tmp_path)
        first = await started(app_of(clis, A, sources=(USUAL, WORK)))
        works, rests, hidden = [(await asked(first, source=name, word=f"state={word}"))["result"]["key"]
                                for name, word in (("work", "working"), ("One", "idle"), ("One", "idle"))]
        await done(first, "hide", session=hidden)
        await launcher.stop(first.backend)
        ended, line = [pty.hung_up for pty in first.ptys], first.ptys[0].opened.argv
        again = app_of(clis, A, sources=first.adapters.added.sources, record=first.adapters.record)
        await started(again)
        for _ in range(50): await asyncio.sleep(0.001)                       # a terminal is opened beside the start
        return again, (works, rests), ended, line, drawn(again), [pty.opened for pty in again.ptys]
    again, (works, rests), ended, line, rows, (opened,) = asyncio.run(case())
    assert ended == [True, True, True] and rows == [rests, works, A]
    assert opened.argv[1:] == line[1:] and opened.env["ONE_HOME"] == WORK.home  # on the id it was started with
    assert again.adapters.added.writes == []                                 # nothing was added, and nothing written


def test_a_description_that_is_gone_takes_no_account_with_it(tmp_path):
    """Its file deleted, then broken: the account stays in the list with the reason, and none of its sessions is shown;
    with the file there again they are back. Of a file that names no variable any more, only the account in a folder of
    its own is not used. The other CLIs go on."""
    async def case():
        clis, seen = Clis(tmp_path), []
        rig = await started(app_of(clis, A, sources=(USUAL, AddedSource("two", "two", "Two", None), WORK)))
        kept = (await asked(rig, source="one", word="state=idle"))["result"]["key"]
        for text in (None, ONE.replace('"One"', "3"), ONE.replace('variable = "ONE_HOME"', ""), ONE):
            await launcher.stop(rig.backend)
            clis.file("one").unlink(missing_ok=True)
            if text is not None: clis.file("one").write_text(text, encoding="utf-8")
            rig = await started(app_of(clis, A, sources=rig.adapters.added.sources, record=rig.adapters.record))
            seen.append(([one["problem"] for one in await accounts_of(rig)], drawn(rig)))
        return clis, kept, seen
    clis, kept, ((gone, no_rows), (broken, still_none), (plain, there), (mended, back)) = asyncio.run(case())
    why = "no file describes a coding CLI called one; those described: two"
    assert gone == [None, why, None, why] and no_rows == [A]
    assert broken[1].startswith(f"the file that describes one cannot be used: {clis.file('one')}: ")
    assert broken[2] is None and still_none == [A] and there == [kept, A]
    assert plain == [None, None, None, "One has one account on a computer: nothing tells it to read another folder"]
    assert mended == [None] * 4 and back == [kept, A]


def test_a_script_starts_one_under_the_one_cap(tmp_path):
    """The cap counts the live sessions of every CLI. The new row says who started it; it is selected when that was
    asked for, and not while the person types."""
    async def case():
        rig = await started(app_of(Clis(tmp_path), A, sources=(USUAL,)))
        rig.settings.get = lambda: Settings(cap=1)
        full = await asked(rig, SCRIPT, source="One")
        nothing, rig.settings.get = len(rig.ptys), lambda: Settings(cap=3)
        plain = await asked(rig, SCRIPT, source="One", model="auto", effort="auto")  # as the client sends them
        first = rig.hub.view.selected
        shown = await asked(rig, SCRIPT, source="One", select=True, prompt="made-up words")
        full_again = await asked(rig, SCRIPT, source="One")                  # `A`, and the two that run now
        rig.settings.get = lambda: Settings(cap=4)
        page, _ = rig.join()
        while_typing = asyncio.ensure_future(rig.table.call("start", {"folder": HERE, "source": "One", "select": True},
                                                            SCRIPT))
        await until(lambda: len(rig.ptys) > 2 and rig.ptys[-1].opened, "its terminal")  # it is under way
        rig.terminal.report(page, "input", True)                             # the person types, before it has said a word
        rig.ptys[-1].pid = 7003                                              # as a real one has
        says(rig.ptys[-1], "state=working")
        return rig, full, nothing, (plain, first), shown, full_again, (await while_typing)["result"]
    rig, full, nothing, (plain, first), shown, full_again, typing = asyncio.run(case())
    assert "the cap of 1 live background sessions is reached: nothing was started" in full["error"] and nothing == 0
    assert plain["ok"] and plain["result"]["selected"] is False and first is None
    assert shown["result"]["selected"] is True and rig.hub.view.selected == shown["result"]["key"]
    assert "the cap of 3 live" in full_again["error"] and len(rig.ptys) == 3
    assert (typing["selected"], typing["note"]) == (False, "not selected: the person is typing (the quiet period)")
    callers = {row["key"]: row["caller"] for row in rig.hub.state()["rows"]}
    assert [callers[one["result"]["key"]] for one in (plain, shown)] == ["made-up caller"] * 2
    assert [(one["name"], one["caller"], one["argv"]) for one in logged(rig, "launch")] == [
        ("One", "made-up caller", ["one"])] * 3                              # never a prompt


def test_two_scripts_at_once_are_counted_one_after_the_other(tmp_path):
    """With room for one more, the second waits until the first is in the list, whichever accounts they name."""
    async def case():
        rig = await started(app_of(Clis(tmp_path), A, sources=(USUAL, WORK)))
        rig.settings.get = lambda: Settings(cap=2)                           # `A`, and one more
        both = [asyncio.ensure_future(rig.table.call("start", {"folder": HERE, "source": name}, SCRIPT))
                for name in ("One", "work")]
        await until(lambda: rig.ptys and rig.ptys[0].opened, "the first one's terminal")
        await rig.settle()
        rig.ptys[0].pid = 7001                                               # as a real one has
        says(rig.ptys[0], "state=working")
        return rig, [await one for one in both]
    rig, (first, second) = asyncio.run(case())
    assert first["ok"] and first["result"]["key"].startswith("one/") and len(rig.ptys) == 1
    assert "the cap of 2 live background sessions is reached: nothing was started" in second["error"]


def test_forgetting_one_ends_no_work(tmp_path):
    """Its terminals are hung up and its rows leave the list, the one the pane shows too; its server runs on, and added
    again it has them back."""
    async def case():
        clis = Clis(tmp_path)
        rig = await started(app_of(clis, A, sources=(USUAL, WORK)))
        rig.join()
        key = (await asked(rig, source="One"))["result"]["key"]              # at work, and in the pane
        other = (await asked(rig, SCRIPT, source="work"))["result"]["key"]
        left = await done(rig, "account-forget", source="One")
        after = drawn(rig), rig.hub.view.selected, [pty.hung_up for pty in rig.ptys], list(clis.lines.ran)
        await add_one(rig)
        await rig.settle()
        return clis, rig, (key, other), left, after, drawn(rig)
    clis, rig, (key, other), left, (rows, selected, hung, ran), back = asyncio.run(case())
    assert [one["name"] for one in left] == ["Claude Code", "work"] and rows == [other, A] and selected is None
    assert hung == [True, False] and not any(pty.signalled for pty in rig.ptys)
    assert not [line for line in ran if "stop" in line.argv] and back == [other, key, A]


def test_one_whose_sessions_live_in_their_terminals_is_not_forgotten_while_they_work(tmp_path):
    """Closing its terminals would stop them: refused by the name of each, nothing changed. At rest it goes."""
    async def case():
        clis = Clis(tmp_path)
        rig = await started(app_of(clis, A, sources=(AddedSource("two", "two", "Two", None),)))
        for prompt in ("working", "blocked", "silent", "idle"):              # each says its prompt, but for one
            await asked(rig, source="Two", prompt=prompt, word="" if prompt == "silent" else f"state={prompt}")
        said = await denied(rig, "account-forget", source="Two")
        before = len(drawn(rig)), [pty.hung_up for pty in rig.ptys], list(rig.adapters.added.writes)
        for pty in rig.ptys[:3]: says(pty, "state=done")
        await rig.clock.advance(5)                                           # a rest is believed after a moment
        await done(rig, "account-forget", source="Two")
        return said, before, drawn(rig), [pty.hung_up for pty in rig.ptys]
    said, before, rows, hung = asyncio.run(case())
    named = said.removeprefix("Two has sessions that would end with it, at work now or not known to be at rest: ")
    assert sorted(named.removesuffix("; stop them first").split(", ")) == ["blocked", "silent", "working"]
    assert before == (5, [False] * 4, []) and rows == [A] and hung == [True] * 4


def test_a_session_of_another_cli_is_no_claude_attach(tmp_path):
    """It is called as a session of Claude Code that another terminal shows as well: what is said of that one stays. In
    the pane itself nobody is asked who else shows it: no attach line opens it."""
    async def case():
        rig, clients = await started(app_of(Clis(tmp_path), A, sources=(USUAL,))), None
        rig.join()                                                           # the pane
        clients = rig.adapters.clients
        clients.clients[A] = [9001]                                          # another terminal shows it
        key = (await asked(rig, SCRIPT, source="One", prompt=rig.row(A).name))["result"]["key"]
        same = rig.row(key).name == rig.row(A).name
        other = (await asked(rig, SCRIPT, source="One", prompt="of no other name"))["result"]["key"]
        await done(rig, "select", session=A, now=True)
        await rig.settle()
        said, before = rig.hub.state()["terminal"]["note"], len(clients.asked)
        clients.clients[rig.row(other).id] = [9001]                          # a program named so, wherever it is
        await done(rig, "select", session=other, now=True)
        await rig.settle()
        await rig.clock.advance(30)
        shown = rig.hub.state()["terminal"]
        return same, said, before, len(clients.asked), (shown["session"], shown["kind"], shown["note"]), other
    same, said, before, after, shown, other = asyncio.run(case())
    assert same and said.startswith("also attached in another terminal") and before == after == 1
    assert shown == (other, "attach", None)


def test_an_account_forgotten_while_a_session_of_it_starts_opens_nothing(tmp_path):
    """Its CLI's server takes its time. The start ends in words, a person's and a script's, and no terminal is there."""
    async def case():
        clis = Clis(tmp_path)
        rig = await started(app_of(clis, A, sources=(USUAL,)))
        ran, clis.lines.gate = len(clis.lines.ran), asyncio.Event()          # the next line of it waits
        starts = [asyncio.ensure_future(rig.table.call("start", {"folder": HERE, "source": "One"}, caller))
                  for caller in (PAGE_CALLER, SCRIPT)]
        await until(lambda: len(clis.lines.ran) > ran, "whether its server runs")
        await done(rig, "account-forget", source="One")
        clis.lines.gate.set()                                                # it runs, and nobody is there to use it
        said = [await start for start in starts]
        await rig.settle()
        return said, rig.ptys, drawn(rig), clis.store.files.get("one", ())
    said, terminals, rows, kept = asyncio.run(case())
    assert [one["ok"] for one in said] == [False, False] and (terminals, rows, kept) == ([], [A], ())
    assert [one["error"] for one in said] == ["its terminal was closed before it was open"] * 2


def test_a_name_used_again_for_another_folder_is_another_account(tmp_path):
    """Its id is another one, so that what is kept of the first one's sessions is never read as its own; the first
    folder under that name has them back."""
    async def case():
        rig, seen = await started(app_of(Clis(tmp_path), A)), []
        for folder in (WORK.home, WORK.home + "-2", WORK.home):
            its = (await add_one(rig, name="work", folder=folder))["source"]
            await rig.settle()
            seen.append((its, len(drawn(rig)) - 1))                          # and how many sessions it comes with
            if len(seen) == 1: await asked(rig, source="work", word="state=idle")
            await done(rig, "account-forget", source="work")
        return seen
    assert asyncio.run(case()) == [("one@work", 0), ("one@work-2", 0), ("one@work", 1)]


def test_an_account_forgotten_while_the_start_opens_its_terminals_again(tmp_path):
    """Two are opened at a time. The third, of the account that has gone meanwhile, is not opened, and nothing is said
    to be wrong."""
    async def case():
        clis = Clis(tmp_path)
        first = await started(app_of(clis, A, sources=(USUAL, WORK)))
        for name, folder in zip(("One", "One", "work"), FOLDERS): await asked(first, source=name, folder=folder)
        await launcher.stop(first.backend)
        again = await started(app_of(clis, A, sources=first.adapters.added.sources, record=first.adapters.record))
        await until(lambda: len(again.ptys) == 2 and all(pty.opened for pty in again.ptys), "the first two")
        homes = [pty.opened.env.get("ONE_HOME") for pty in again.ptys]
        await done(again, "account-forget", source="work")
        for pty in again.ptys: says(pty, "state=working")
        await until(lambda: again.backend.held._reopening.done(), "the opening over")  # not a look at it on its way
        return homes, len(again.ptys), again.backend.held._reopening
    homes, count, opening = asyncio.run(case())
    assert homes == [None, None] and count == 2 and opening.done() and opening.exception() is None
