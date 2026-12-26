"""What New session begins with in a folder (`usecases/last_starts`, the command `start-choice`), and what a start is
given where a word is left out: on the rig, over accounts of Claude Code and a CLI that a file describes. Would catch: a
folder that asks again though it was answered, one account's model given to another's session, a script that changes
what a person chose, an app with one account that reads or writes a file more than before.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # one case a word

from ade.model.cli_models import Model                                       # one an account offers
from ade.model.model_list import ModelList                                   # what is known of them
from ade.model.source import Check, Start, source_of                         # nothing wrong; what a start is given
from ade.model.source_list import AddedSource                                # an account, as it is kept
from ade.model.starts import LastChoice, Starts                              # what is kept of the starts
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a page; a script
from tests.usecases.accounts_rig import (ID, KEPT, NAME, OUT, denied, done, it, lists, logged, mine, rig_of, signed_out,
                                         started)                            # an account beside the default one
from tests.usecases.clis_rig import USUAL, Clis, app_of, asked, until        # a CLI that a file describes
from tests.usecases.rig import FOLDERS                                       # folders that are there
from tests.usecases.test_model_lists import MODELS, ONE, heard, number       # it says which models it has
from tests.usecases.two_rig import A, entry, there                           # a listed session; one of the account's

SCRIPT = Caller(Via.CONTROL, label="made-up caller")                         # a script, or another session
HERE, SIDE, THERE, NOTES = FOLDERS[:4]                                       # two of one repository; another; none
OFFERS = ModelList(tuple(Model(word, word, ("low", "high")) for word in ("haiku", "opus")))  # what the account has
AUTO = {"model": "auto", "effort": "auto", "dropped": {}, "repository": True}  # nothing kept, in a repository
PLAIN = {"dropped": {}, "repository": False}                                 # all of it stands, and none holds it
STORED = Starts(((HERE, ID),), ((ID, LastChoice("opus", "high")),))          # one start on the account


async def two(tmp_path, script=lambda source: None, stored=Starts(), **disk):
    """A running backend with the account `work` beside the default one, a page at the pane, and `stored` in
    `starts.json`. `HERE` is a repository, `SIDE` a worktree of it, `THERE` another repository. `disk`: what is wrong with
    the file from the first read on, which is at the start: the default account is told with the others."""
    def its(source):
        source.listed = OFFERS                                               # closed, as Claude Code's
        script(source)
    rig = rig_of(tmp_path, A, sources=(KEPT,), work=its)
    rig.adapters.starts.starts = stored
    for wrong, how in disk.items(): setattr(rig.adapters.starts, wrong, how)
    rig.fs.add_worktree(SIDE, rig.fs.add_checkout(HERE)), rig.fs.add_checkout(THERE), rig.fs.add_dir(f"{HERE}/sub")
    await started(rig)
    rig.join()
    return rig


async def begun(rig, folder, name=None, code=0, **choice) -> dict:
    """A person's start in `folder`, on the account `name` or the default one, that ends with `code`: 0 lists one new
    session there. What it was answered."""
    named = {} if name is None else {"source": name}
    asks = asyncio.ensure_future(rig.table.call("start", {"folder": folder, **named, **choice}, PAGE_CALLER))
    await rig.settle()
    id = f"{0xa00 + len(rig.ptys):08x}"                                      # one that nothing has yet
    if code == 0 and name == NAME: it(rig).rows = (*it(rig).rows, there(id, cwd=folder))
    if code == 0 and name is None: rig.cli.entries = [*rig.cli.entries, entry(id, cwd=folder)]
    rig.pty.end(code)
    answer = await asks
    await rig.settle()
    return answer


async def choice(rig, **more) -> dict:
    """What `start-choice` answers, but for the models that were named last, which have a test of their own."""
    said = await done(rig, "start-choice", **more)
    assert isinstance(said.pop("recent"), list)
    return said


async def says(rig, folder, **more) -> tuple:
    """The account New session begins with in `folder`, and whether the person is asked."""
    said = await choice(rig, folder=folder, **more)
    return said["source"], said["ask"]


def file(rig) -> Starts:
    """What `starts.json` holds."""
    return rig.adapters.starts.starts


def test_with_one_account_nothing_is_read_nor_written(tmp_path):
    """The pair is the settings', as it always was. The folder is looked at for one thing: whether a session there could
    have a worktree of its own."""
    async def case():
        rig, looked = rig_of(tmp_path, A), []
        await started(rig)
        rig.join()
        read = rig.fs.read_bytes
        rig.fs.read_bytes = lambda path, most: (looked.append(path), read(path, most))[1]
        first = await choice(rig, folder=HERE)
        await begun(rig, HERE, model="opus", effort="high")
        return rig, first, await choice(rig, folder=HERE), looked
    rig, first, then, looked = asyncio.run(case())
    assert first == {"source": "", "ask": False, "model": "auto", "effort": "auto", **PLAIN}
    assert then == {"source": "", "ask": False, "model": "opus", "effort": "high", **PLAIN}
    assert (rig.adapters.starts.reads, rig.adapters.starts.writes, looked) == (0, [], [])
    assert (rig.store.settings["last_model"], rig.store.settings["last_effort"]) == ("opus", "high")
    assert [one["id"] for one in rig.hub.state()["sources"]] == [""]         # and a page is told of that one alone


def test_a_repository_is_asked_once_and_its_last_account_is_the_next_one(tmp_path):
    """Two accounts of one CLI: the person says which, once for all its worktrees and folders; then the last start there
    says it. In another repository they are asked again, with the account they used last chosen before they do."""
    async def case():
        rig = await two(tmp_path)
        rig.fs.add_link("/home/user/link", f"{HERE}/sub")
        seen = [await says(rig, HERE)]
        assert (await begun(rig, SIDE, NAME))["ok"]
        seen += [await says(rig, folder) for folder in (HERE, "/home/user/link", SIDE, THERE, NOTES)]
        assert (await begun(rig, f"{HERE}/sub"))["ok"]                       # the default one, in the same repository
        seen += [await says(rig, folder) for folder in (SIDE, THERE)]
        return rig, seen
    rig, seen = asyncio.run(case())
    assert seen == [("", True), (ID, False), (ID, False), (ID, False), (ID, True), (ID, True), ("", False), ("", True)]
    assert file(rig).folders == ((HERE, ""),) and len(rig.adapters.starts.writes) == 2  # one folder for all of them


def test_each_account_has_its_own_last_model_and_effort(tmp_path):
    """What New session begins with, and what a start with neither word runs with: the account's own last ones, `auto`
    when there are none, never the other's. The default one's stay in the settings, and only they do."""
    async def case():
        rig = await two(tmp_path)
        await begun(rig, THERE, model="fable", effort="max")                 # the default one's
        asks, write = [], it(rig).start_line
        it(rig).start_line = lambda start: (asks.append(start), write(start))[1]
        await begun(rig, HERE, NAME)                                         # none kept yet: left to its CLI
        await begun(rig, HERE, NAME, model="haiku", effort="low")
        await begun(rig, HERE, NAME)
        await begun(rig, HERE, NAME, model="auto")                           # the word is a choice as well
        await begun(rig, HERE, NAME, effort="high")
        told = [await choice(rig, folder=folder) for folder in (HERE, THERE)]
        return rig, asks, told, rig.settings.get()
    rig, asks, told, settings = asyncio.run(case())
    ran = ((None, None), ("haiku", "low"), ("haiku", "low"), (None, "low"), (None, "high"))
    assert asks == [Start(HERE, "dark", None, *pair) for pair in ran]
    assert told == [{**AUTO, "source": ID, "ask": False, "effort": "high"},
                    {**AUTO, "source": "", "ask": False, "model": "fable", "effort": "max"}]
    assert (settings.last_model, settings.last_effort) == ("fable", "max")
    assert file(rig).accounts == ((ID, LastChoice(None, "high")),)


def test_a_script_changes_nothing_and_borrows_the_accounts_last_words(tmp_path):
    """It works in a folder no person has used: the next New session there still asks."""
    async def case():
        rig = await two(tmp_path, stored=STORED)
        run, given, write = it(rig).run, [], it(rig).start_line
        it(rig).start_line = lambda start: (given.append((start.model, start.effort)), write(start))[1]

        async def ran(line):
            it(rig).rows = (*it(rig).rows, there("0000000b", cwd=THERE))
            return await run(line)
        it(rig).run = ran
        answer = await rig.table.call("start", {"folder": THERE, "source": NAME, "effort": "low"}, SCRIPT)
        asked = await rig.table.call("start-choice", {"folder": THERE}, SCRIPT)  # whoever asks
        return rig, answer, given, asked["result"], await says(rig, HERE)
    rig, answer, given, there_now, here = asyncio.run(case())
    assert answer["ok"] and given == [("opus", "low")]
    assert (there_now["source"], there_now["ask"], here) == (ID, True, (ID, False))
    assert file(rig) == STORED and rig.adapters.starts.writes == [] and rig.settings.get().last_model is None


@pytest.mark.parametrize("ends", [1, None, "none listed"])
def test_a_start_that_did_not_work_is_not_kept(tmp_path, ends):
    """It ended with an error, was closed, or listed no session."""
    async def case():
        rig = await two(tmp_path)
        asks = asyncio.ensure_future(begun(rig, HERE, NAME, code=9 if ends == "none listed" else ends, model="opus"))
        await rig.settle()
        for _ in range(8): await rig.clock.advance(1)                        # the list is read a few times
        return rig, await asks
    rig, answer = asyncio.run(case())
    assert not answer["ok"] and rig.adapters.starts.writes == [] and file(rig) == Starts()


def test_an_account_that_is_signed_out_or_forgotten_counts_for_nothing_until_it_is_back(tmp_path):
    """Then the last one that works is likely, and nothing that was kept is lost."""
    async def case():
        rig = await two(tmp_path, script=signed_out, stored=STORED.after(THERE, "", None))
        seen = [await says(rig, HERE)]                                       # nobody is signed in to it
        it(rig).checked = Check()
        await rig.clock.advance(30), await rig.settle()                      # the next check finds nothing wrong
        seen.append(await says(rig, HERE))
        await done(rig, "account-forget", source=NAME)
        seen.append(await says(rig, HERE))                                   # one account: nothing to choose between
        rig.adapters.accounts.scripts[NAME] = lambda source: setattr(source, "listed", OFFERS)  # signed in
        await done(rig, "account-add", name=NAME, folder=KEPT.home)
        await rig.settle()
        return rig, seen, await choice(rig, folder=HERE)
    rig, seen, back = asyncio.run(case())
    assert seen == [("", True), (ID, False), ("", False)]
    assert back == {**AUTO, "source": ID, "ask": False, "model": "opus", "effort": "high"}


def test_a_word_the_account_no_longer_offers_is_auto_and_is_said(tmp_path):
    """A model with the effort it was chosen with, or the effort alone. A start that names neither is not given them,
    and what is kept stays until a person's start puts another in its place."""
    async def case():
        rig = await two(tmp_path, stored=STORED)
        seen, asks, write = [], [], it(rig).start_line
        it(rig).start_line = lambda start: (asks.append((start.model, start.effort)), write(start))[1]
        for models in ((Model("haiku", "haiku", ("low", "high")),), (Model("opus", "opus", ("low",)),), ()):
            it(rig).listed = ModelList(models)
            seen.append(await choice(rig, folder=HERE))
            asked = asyncio.ensure_future(rig.table.call("start", {"folder": NOTES, "source": NAME}, SCRIPT))
            for _ in range(8): await rig.settle(), await rig.clock.advance(1)  # it lists no session: no matter
            await asked
        return rig, seen, asks
    rig, seen, asks = asyncio.run(case())
    assert [(one["model"], one["effort"], one["dropped"]) for one in seen] == [
        ("auto", "high", {"model": "opus"}), ("opus", "auto", {"effort": "high"}),
        ("auto", "auto", {"model": "opus", "effort": "high"})]
    assert asks == [(None, "high"), ("opus", None), (None, None)] and file(rig) == STORED


def test_while_the_models_are_not_known_the_kept_one_stays_and_then_it_is_told(tmp_path):
    """A described CLI is asked when somebody looks. Its answer has another list: the number of its account grows, and
    who asks again hears that the model is gone."""
    async def case():
        clis = Clis(tmp_path)
        clis.file("one").write_text(ONE.replace("[server]", MODELS + "[server]"), encoding="utf-8")
        clis.lines.prints[("models",)] = (0, '[{"id": "b-2"}]')
        rig = app_of(clis, A, sources=(USUAL,))
        rig.adapters.starts.starts = Starts(((HERE, "one"),), (("one", LastChoice("a-1", "high")),))
        await started(rig)
        first, before = await choice(rig, folder=HERE), number(rig)
        await heard(rig, 1)
        return first, before, await choice(rig, folder=HERE)
    first, before, then = asyncio.run(case())
    assert first == {"source": "one", "ask": False, "model": "a-1", "effort": "high", **PLAIN} and before is None
    assert then == {"source": "one", "ask": False, "model": "auto", "effort": "auto", **PLAIN,
                    "dropped": {"model": "a-1", "effort": "high"}}


def test_a_start_on_a_cli_whose_terminals_the_app_keeps_is_kept_as_well(tmp_path):
    """A person's, with the CLI's own words, once its program has shown that it runs; not a script's, nor one that
    failed. The next with neither word is given them."""
    async def case():
        clis = Clis(tmp_path)
        clis.file("one").write_text(ONE.replace("[server]", MODELS + "[server]"), encoding="utf-8")
        rig = await started(app_of(clis, A, sources=(USUAL,)))
        seen = [await says(rig, HERE)]                                       # two CLIs, one account each: no doubt
        failed = asyncio.ensure_future(rig.table.call("start", {"folder": HERE, "source": "One"}, PAGE_CALLER))
        await until(lambda: rig.ptys and rig.ptys[0].opened, "a terminal")
        rig.ptys[0].end(1)
        seen.append(((await failed)["ok"], file(rig).folders))
        assert (await asked(rig, SCRIPT, source="One", model="b-2"))["ok"]
        seen.append(file(rig).folders)
        assert (await asked(rig, source="One", model="a-1", effort="high"))["ok"]
        await asked(rig, source="One")
        return rig, seen, [pty.opened.argv for pty in rig.ptys], await says(rig, THERE)
    rig, seen, lines, elsewhere = asyncio.run(case())
    assert seen == [("", False), (False, ()), ()]
    assert "--model" not in lines[0] and "b-2" in lines[1] and lines[2][1:5] == ("--model", "a-1", "--effort", "high")
    assert lines[3][1:5] == lines[2][1:5]
    assert file(rig) == Starts(((HERE, "one"),), (("one", LastChoice("a-1", "high")),)) and elsewhere == ("one", False)
    assert rig.settings.get().last_model is None


def test_the_list_that_shows_one_account_alone_is_heard(tmp_path):
    """By its name or its id. A folder that was used keeps its account; an account nobody added, and a folder that is no
    whole path, are refused in words."""
    async def case():
        rig = await two(tmp_path, stored=Starts(((HERE, ""),)))
        seen = [await says(rig, folder, narrowed=name)
                for folder, name in ((THERE, NAME), (THERE, ID), (THERE, "Claude Code"), (HERE, NAME))]
        return seen, [await denied(rig, "start-choice", **asks) for asks in (
            {"folder": HERE, "narrowed": "nobody"}, {"folder": "project-1"}, {"folder": "~/x"})]
    seen, refused = asyncio.run(case())
    assert seen == [(ID, True), (ID, True), ("", True), ("", False)]
    assert "nobody" in refused[0] and all("must be an absolute path" in said for said in refused[1:])


def test_an_account_said_already_is_answered_about(tmp_path):
    """Whatever the folder's last one is, and never asked for: with its own last model and effort. The default one has
    an empty id, which is a name as the others are; one nobody added is refused in words."""
    # Catches: a person's pick that gives way to the folder's account, one account's words told for another's, the
    # default one read as none.
    async def case():
        rig = await two(tmp_path, stored=STORED)                             # `HERE` was last used on the account
        await begun(rig, THERE, model="fable", effort="max")                 # and `THERE` on the default one
        told = [await choice(rig, folder=folder, source=name)
                for folder, name in ((HERE, ""), (THERE, NAME), (THERE, ID))]
        return told, await says(rig, NOTES, narrowed=""), await denied(rig, "start-choice", folder=HERE, source="nobody")
    told, alone, refused = asyncio.run(case())
    default = {**AUTO, "source": "", "ask": False, "model": "fable", "effort": "max"}
    its = {**AUTO, "source": ID, "ask": False, "model": "opus", "effort": "high"}
    assert told == [default, its, its]
    assert alone == ("", True) and "nobody" in refused


def test_with_no_folder_yet_the_likely_account_is_answered(tmp_path):
    """New session that opens with nothing listed: what it would begin with, and nobody is asked for anything."""
    # Catches: a line «With» that says nobody until a folder was typed; a worktree offered in no folder; an account asked
    # for before there is a folder it could be another one in.
    async def case():
        rig = await two(tmp_path, stored=STORED)                             # one start, on the account
        told = [await choice(rig, **asks) for asks in ({}, {"narrowed": ""}, {"source": ""})]
        return told, await says(rig, NOTES), rig.adapters.starts.writes
    told, named, written = asyncio.run(case())
    default = {**PLAIN, "source": "", "ask": False, "model": "auto", "effort": "auto"}
    assert told == [{**default, "source": ID, "model": "opus", "effort": "high"}, default, default]
    assert named == (ID, True) and written == []                             # a folder that was never used: asked


def test_a_repository_closed_to_git_counts_as_plain_folders(tmp_path):
    """Its settings could start a program, so nobody takes it for a repository: each folder of it stands for itself, and
    no word is said about it."""
    async def case():
        rig = await two(tmp_path)
        rig.fs.add_checkout(NOTES, '[filter "made-up"]\n\tclean = made-up\n'), rig.fs.add_dir(f"{NOTES}/sub")
        assert (await begun(rig, NOTES, NAME))["ok"]
        return [await choice(rig, folder=folder) for folder in (NOTES, f"{NOTES}/sub")]
    top, below = asyncio.run(case())
    assert top == {"source": ID, "ask": False, **AUTO} and below == {**top, "ask": True}


def test_an_account_forgotten_while_the_disk_is_asked_is_not_proposed(tmp_path):
    """The accounts are looked up after the disk has answered: a start on one that is gone would only be refused."""
    async def case():
        rig, gate = await two(tmp_path, stored=STORED), asyncio.Event()
        look = rig.fs.kind_of

        async def slow(path):
            await gate.wait()                                                # a disk that takes its time
            return await look(path)
        rig.fs.kind_of = slow
        asks = asyncio.ensure_future(says(rig, HERE))
        await rig.settle()
        waiting = not asks.done()
        await done(rig, "account-forget", source=NAME)
        gate.set()
        return waiting, await asks
    assert asyncio.run(case()) == (True, ("", False))


def test_asking_changes_nothing(tmp_path):
    """No row is selected, nothing is pushed or written, and a folder that is not there is one never used."""
    async def case():
        rig = await two(tmp_path, stored=STORED)
        await says(rig, HERE)
        trees = []
        rig.hub.subscribe(trees.append)
        seen = [await says(rig, folder) for folder in (HERE, "/home/user/gone")]
        return rig, seen, len(trees) - 1
    rig, seen, pushed = asyncio.run(case())
    assert seen == [(ID, False), (ID, True)]
    assert pushed == 0 and rig.hub.view.selected is None and rig.adapters.starts.writes == []
    assert rig.adapters.starts.reads == 1                                    # read once


def test_a_damaged_file_costs_what_it_held_and_nothing_more(tmp_path):
    """It was put aside: said once in the log, and the next start is kept in a new one."""
    async def case():
        rig = await two(tmp_path, unreadable="made up")
        seen = [await says(rig, HERE), await says(rig, HERE)]
        assert (await begun(rig, HERE, NAME))["ok"]
        return rig, seen, await says(rig, HERE)
    rig, seen, then = asyncio.run(case())
    assert seen == [("", True)] * 2 and then == (ID, False) and file(rig).folders == ((HERE, ID),)
    (said,) = logged(rig, "starts.unreadable")
    assert said["error"].startswith("starts.json.unreadable-") and said["error"].endswith(": made up")


@pytest.mark.parametrize("wrong, how, kind", [
    ("stuck", "made up", "starts.unreadable"), ("unwritable", OSError(28, "made up"), "starts.unwritable"),
    ("unwritable", ValueError("made up"), "starts.unwritable")])
def test_a_disk_that_refuses_fails_no_start(tmp_path, wrong, how, kind):
    """The file is damaged and cannot be put aside: it is never written over. Or a write is refused. The start works, it
    is said in the log, and as long as the app runs the folder has its account."""
    async def case():
        rig = await two(tmp_path, **{wrong: how})
        answer = await begun(rig, HERE, NAME, model="opus")
        return rig, answer, await choice(rig, folder=HERE)
    rig, answer, then = asyncio.run(case())
    assert answer["ok"] and answer["result"]["selected"] and source_of(answer["result"]["key"]) == ID
    assert then == {**AUTO, "source": ID, "ask": False, "model": "opus"}
    assert rig.adapters.starts.writes == [] and len(logged(rig, kind)) == 1


def test_two_starts_at_one_moment_are_both_kept(tmp_path):
    """Each on its own account, while the disk is still at the first one's: the file ends with both."""
    async def case():
        rig, store, gate = await two(tmp_path, stored=STORED), None, asyncio.Event()
        store, write = rig.adapters.starts, rig.adapters.starts.write

        async def slow(starts):
            if len(starts.folders) == 2: await gate.wait()                   # the first one's write takes its time
            await write(starts)
        store.write, last = slow, rig.backend.last_starts
        both = [asyncio.ensure_future(last.worked("", THERE, None, None)),
                asyncio.ensure_future(last.worked(ID, NOTES, "haiku", None))]
        await rig.settle()
        gate.set()
        await asyncio.gather(*both)
        return rig
    rig = asyncio.run(case())
    assert file(rig) == Starts(((HERE, ID), (THERE, ""), (NOTES, ID)), ((ID, LastChoice("haiku", None)),))
    assert len(rig.adapters.starts.writes) == 2


def test_a_session_that_goes_on_with_an_account_takes_its_folder_along(tmp_path):
    """The folder's next start is on that account; its last model and effort, and a default account, stay."""
    # Catches: a switch after which New session is back on the account that was left, or that forgets a choice.
    async def case():
        rig = await two(tmp_path, stored=STORED)
        await rig.backend.last_starts.went_on(ID, THERE)
        moved = await says(rig, THERE)
        await rig.backend.last_starts.choose("", True)
        return rig, moved, await says(rig, THERE)
    rig, moved, chosen = asyncio.run(case())
    assert moved == (ID, False) and chosen[0] == "" and file(rig).folders == ((HERE, ID), (THERE, ID))
    assert file(rig).accounts == STORED.accounts


def test_the_same_start_again_writes_nothing(tmp_path):
    """The folder and the account are the last ones already, with the same words."""
    async def case():
        rig = await two(tmp_path, stored=STORED)
        await begun(rig, SIDE, NAME, model="opus", effort="high")
        return rig
    assert asyncio.run(case()).adapters.starts.writes == []


def test_the_models_that_were_named_last_come_with_the_answer(tmp_path):
    """Those of that account alone, the last one first, each once; a start that named none leaves them as they were."""
    # Catches: a list whose first lines are another account's, or that forgets them after one start with `auto`.
    async def case():
        rig = await two(tmp_path)
        for model in ("haiku", "opus", "haiku", "auto"):
            await begun(rig, HERE, NAME, model=model)
        return [(await done(rig, "start-choice", folder=HERE, source=name))["recent"] for name in (NAME, "")]
    assert asyncio.run(case()) == [["haiku", "opus"], []]


def test_a_caller_hears_that_the_last_model_is_gone(tmp_path):
    """Its start left the model out: it runs on `auto`, and the answer says so. Nothing is said while it is offered."""
    # Catches: a session that a script started on another model than the person chose, with no word of it.
    async def case():
        rig = await two(tmp_path, stored=Starts((), (("one", LastChoice("a-1", None)),)))
        last = rig.backend.lifecycle.last
        return [await last.gone(ID, None)] + [await gone_of(last, word) for word in ("opus", "gone-1", "auto")]

    async def gone_of(last, word) -> str:
        """With `word` kept as the last one of the account."""
        last._starts = Starts((), ((ID, LastChoice(word if word != "auto" else None, None)),))
        return await last.gone(ID, None)
    assert asyncio.run(case()) == [
        "", "", "gone-1, the model chosen here last, is no longer offered: started with auto", ""]
