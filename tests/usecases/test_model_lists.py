"""The models of an account, for who starts a session there (`usecases/model_lists`, the command `models`), on the rig:
a described CLI that is asked for them, and Claude Code, which is not. Would catch: a panel that waits for a program, a
list that changed and nobody was told of, a CLI asked by the clock or while nobody is signed in to it, an app with one
account that says or runs anything more than before.
"""
import asyncio                                                               # a CLI that takes its time

import pytest                                                                # one case a word

from ade.model.cli_models import Model                                       # one of them
from ade.model.model_list import ModelList                                   # what is known of them
from ade.model.source import full_key                                        # a row's key, here
from ade.model.source_list import AddedSource                                # an account, as it is kept
from ade.usecases.commands.table import Caller, Via                          # a script
from ade.usecases.held_models import AGAIN_S, OLD_S                          # when a CLI is asked again
from tests.usecases.accounts_rig import KEPT, NAME, denied, done, it, rig_of, signed_out, started  # accounts
from tests.usecases.clis_rig import HERE, ONE, USUAL, Clis, app_of, asked, until  # a CLI that a file describes
from tests.usecases.two_rig import A                                         # a listed session

SCRIPT = Caller(Via.CONTROL, label="made-up caller")                         # a script, or another session
MODELS = """[models]
list = ["models"]
read = "json"
id = "id"
name = "called"
efforts = "levels"
model = ["--model", "{model}"]
effort = ["--effort", "{effort}"]
"""
FIRST = '[{"id": "a-1", "called": "The first", "levels": ["low", "high"]}, {"id": "b-2"}]'  # what its line prints
READ = [{"id": "a-1", "name": "The first", "efforts": ["low", "high"], "group": ""},
        {"id": "b-2", "name": "b-2", "efforts": [], "group": ""}]
LISTED = ModelList((Model("c-3", "c-3"),))                                   # what an account of a test has
CLOSED = ["haiku", "sonnet", "opus", "fable"]                                # Claude Code's, in its own order
EFFORTS = ["low", "medium", "high", "xhigh", "max"]                          # the same for each of them


def asked_for(clis: Clis) -> int:
    """How often the CLI was asked for its models."""
    return sum(line.argv[1:] == ("models",) for line in clis.lines.ran)


def number(rig, id: str = "one") -> int | None:
    """The number of an account's models, as a page has it."""
    return next(one for one in rig.hub.state()["sources"] if one["id"] == id).get("models")


async def with_one(tmp_path, says: object = (0, FIRST), sign_in: int = 0):
    """An app with an account of `One`, whose list of models is `says` and whose sign-in line ends with `sign_in`."""
    clis = Clis(tmp_path)
    clis.file("one").write_text(ONE.replace("[server]", MODELS + "[server]"), encoding="utf-8")
    clis.lines.prints.update({("models",): says, ("login", "status"): (sign_in, "")})
    return clis, await started(app_of(clis, A, sources=(USUAL,)))


async def heard(rig, count: int) -> None:
    """The state has come to this number, with the list read by the clock and nobody asking for the models."""
    for _ in range(400):
        if number(rig) == count:
            return
        await rig.clock.advance(0.1)
        await asyncio.sleep(0.001)
    raise AssertionError(f"never {count}: {number(rig)}")


def test_claude_code_has_its_closed_list_and_is_asked_nothing(tmp_path):
    """Each with every effort, for a page and for a script; what a page was told of the account stays as it was."""
    async def case():
        rig = await started(rig_of(tmp_path, A))
        trees, ran = [], len(rig.cli.calls)
        rig.hub.subscribe(trees.append)                                      # the first one: as it is before
        said = [await rig.table.call("models", {}, SCRIPT), {"ok": True, "result": await done(rig, "models")}]
        await rig.clock.advance(OLD_S)
        asked = [call for call in rig.cli.calls[ran:] if call[0] != "list_raw"]
        return said, asked, [tree["sources"] for tree in trees]
    said, ran, told = asyncio.run(case())
    assert said == [{"ok": True, "result": {
        "source": "", "takes": "list", "set": None, "waiting": False, "why": None, "number": 0, "models": [
        {"id": name, "name": name, "efforts": EFFORTS, "group": ""} for name in CLOSED]}}] * 2
    assert ran == [] and told == [told[0]] * len(told) and "models" not in told[0][0]


def test_nobody_waits_for_a_cli_and_the_page_hears_when_it_has_answered(tmp_path):
    """The answer is there while the CLI is still at it. The number in the state grows when the list has come, with
    nobody asking, and it is the one the next answer bears."""
    async def case():
        clis, rig = await with_one(tmp_path)
        before = asked_for(clis), number(rig)
        clis.lines.gate = asyncio.Event()                                    # its line hangs
        first = await done(rig, "models", source="One")
        await until(lambda: asked_for(clis) == 1, "it is asked")
        again, waits = await done(rig, "models", source="one"), number(rig)
        clis.lines.gate.set()
        await until(lambda: rig.backend.sources.of(full_key("one", "")).models(False).known, "its list")
        await rig.clock.advance(0.1)                                         # who reads its rows hears of it
        await rig.settle()
        return before, first, again, waits, number(rig), await done(rig, "models", source="One"), asked_for(clis)
    before, first, again, waits, told, then, count = asyncio.run(case())
    assert before == (0, None) and waits is None                             # nobody holds an older answer
    assert first == again == {
        "source": "one", "takes": "list", "set": None, "models": [], "waiting": True, "why": None, "number": 0}
    assert then == {
        "source": "one", "takes": "list", "set": None, "models": READ, "waiting": False, "why": None, "number": 1}
    assert told == 1 and count == 1


def test_an_answer_that_holds_has_the_same_number_for_everybody(tmp_path):
    """Asked again it is the same, and nothing is pushed. A CLI that is asked anew after an hour, by who opens the
    panel then, tells the others once it has answered, whether its list is another one or not."""
    async def case():
        clis, rig = await with_one(tmp_path, [(0, FIRST), (0, '[{"id": "c-3"}]')])
        await done(rig, "models", source="One")
        await heard(rig, 1)
        trees, seen = [], []
        rig.hub.subscribe(trees.append)                                      # it has the tree at once
        for _ in range(3): seen.append((await done(rig, "models", source="One"))["number"])
        pushed = len(trees) - 1
        await rig.clock.advance(OLD_S)                                       # nobody looks: nobody is asked
        held = asked_for(clis), number(rig)
        waiting = await done(rig, "models", source="One")
        await heard(rig, 2)
        return seen, pushed, held, waiting, await done(rig, "models", source="One")
    seen, pushed, held, waiting, then = asyncio.run(case())
    assert seen == [1, 1, 1] and pushed == 0 and held == (1, 1)
    assert (waiting["models"], waiting["waiting"], waiting["number"]) == (READ, True, 1)  # what is known stays
    assert ([one["id"] for one in then["models"]], then["waiting"], then["number"]) == (["c-3"], False, 2)


@pytest.mark.parametrize("whose", ["", "one", KEPT.id])
def test_an_account_nobody_is_signed_in_to_offers_none_and_says_why(tmp_path, whose):
    """The default one, a described CLI's, one more of Claude Code: an empty list with the words beside its name, no error; its
    CLI is not asked. Once somebody has signed in the number grows, and the list is there."""
    async def case():
        clis, rig = await with_one(tmp_path, sign_in=1) if whose == "one" else (None, rig_of(
            tmp_path, A, sources=(KEPT,), **{NAME: signed_out if whose else lambda source: None}))
        rig.cli.outcomes["login"] = whose != ""                              # the default one's answer
        if clis is None: await started(rig)
        await until(lambda: rig.backend.sessions.lacking().get(whose) == "login", "it is known")
        said = await done(rig, "models", source=whose)
        bar = next(one["problem"] for one in (await done(rig, "accounts"))["accounts"] if one["source"] == whose)
        ran, before = asked_for(clis) if clis else None, number(rig, whose)
        if clis: clis.lines.prints[("login", "status")] = (0, "")            # somebody signs in
        elif whose: it(rig).checked, it(rig).listed = type(it(rig).checked)(), LISTED
        rig.cli.outcomes["login"] = True
        for _ in range(3): await rig.clock.advance(30), await rig.settle()   # the next check
        await until(lambda: number(rig, whose) == 1, "it is told")
        then = await done(rig, "models", source=whose)
        return said, bar, ran, before, then
    said, bar, ran, before, then = asyncio.run(case())
    assert said == {
        "source": whose, "takes": "list", "set": None, "models": [],
        "waiting": False, "why": bar, "number": 0} and before is None
    assert ran in (None, 0) and then["why"] is None and then["number"] == 1
    assert (then["waiting"], len(then["models"])) == {"one": (True, 0), "": (False, 4), KEPT.id: (False, 1)}[whose]


def test_a_cli_that_does_not_say_them_is_said_not_to(tmp_path):
    """Its line fails, or prints what nobody can read: in words, with its name, and nobody is left waiting. It is asked
    again a minute later when somebody looks, and one more failure takes no list away."""
    async def case():
        clis, rig = await with_one(tmp_path, [(1, "no network"), (0, FIRST), (0, "?"), (0, "?")])
        seen = [await done(rig, "models", source="One")]
        for wait, count in ((AGAIN_S, 1), (OLD_S, 2), (0, 3)):               # each look, once its CLI has ended
            await heard(rig, count)
            seen.append(await done(rig, "models", source="One"))
            await rig.clock.advance(wait)
            if wait: seen.append(await done(rig, "models", source="One"))
        return seen, asked_for(clis)
    seen, count = asyncio.run(case())
    failed = "One could not be asked for its models: no network"
    assert [(len(one["models"]), one["waiting"], one["why"], one["number"]) for one in seen] == [
        (0, True, None, 0), (0, False, failed, 1), (0, True, None, 1), (2, False, None, 2), (2, True, None, 2),
        (2, False, None, 3)]
    assert count == 3


def test_a_start_takes_the_words_of_the_list_of_its_account(tmp_path):
    """The CLI's own word and one of that model's efforts reach its line; another word is refused in words and nothing
    runs. Claude Code's list is closed, on each of its accounts, and says so in the table's words."""
    async def case():
        clis, rig = await with_one(tmp_path)
        await done(rig, "models", source="One")
        await heard(rig, 1)
        good = await asked(rig, source="One", model="a-1", effort="high")
        opened = rig.ptys[-1].opened.argv
        refused = [await denied(rig, "start", folder=HERE, source="One", **more) for more in (
            {"model": "opus"}, {"model": "b-2", "effort": "high"}, {"model": "auto", "effort": "none"})]
        await done(rig, "account-add", name=NAME, folder="/home/user/.claude-work")
        for whose in ("", NAME):                                             # the default account, and one more
            refused.append(await denied(rig, "start", folder=HERE, source=whose, model="a-1"))
        return good, opened, refused, len(rig.ptys)
    good, opened, refused, count = asyncio.run(case())
    assert good["ok"] and opened[1:5] == ("--model", "a-1", "--effort", "high") and count == 1
    assert refused[:3] == ["no model of that name: 'opus'", "no effort of that name: 'high'",
                           "no effort of that name: 'none'"]
    assert refused[3:] == [f"start: argument 'model' must be one of the choices {['auto', *CLOSED]}, not 'a-1'"] * 2


def test_two_pages_that_hold_an_answer_both_learn_of_another_one(tmp_path):
    """The second asks after the list has changed and before any list of sessions was read: it is given the new one, and
    the first is told all the same."""
    async def case():
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,)))
        it(rig).listed = LISTED
        first = await done(rig, "models", source=NAME)
        it(rig).listed = ModelList((*LISTED.known, Model("d-4", "d-4")))
        second = await done(rig, "models", source=NAME)
        return first, second, number(rig, KEPT.id), [one.get("models") for one in rig.hub.state()["sources"]]
    first, second, told, all_of_them = asyncio.run(case())
    assert (len(first["models"]), first["number"]) == (1, 0) and (len(second["models"]), second["number"]) == (2, 1)
    assert told == 1 and all_of_them == [None, 1]                            # none for the one nobody asked about


def test_the_number_never_goes_back(tmp_path):
    """The list becomes another one, and what it was again, before anybody has asked: a page that has seen the number
    in between would take the older one for its own."""
    async def case():
        rig, seen = await started(rig_of(tmp_path, A, sources=(KEPT,))), []
        await done(rig, "models", source=NAME)
        for known in (LISTED, ModelList(), LISTED):
            it(rig).listed = known
            await rig.sessions.poll_once()                                   # any list of sessions that is read
            seen.append(number(rig, KEPT.id))
        return seen
    assert asyncio.run(case()) == [1, 2, 3]


def test_an_account_that_left_has_none(tmp_path):
    """Its models are asked of nobody any more, and an account added later under its name starts afresh."""
    async def case():
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,)))
        await done(rig, "models", source=NAME)
        it(rig).listed = LISTED
        await done(rig, "models", source=NAME)
        await done(rig, "account-forget", source=NAME)
        gone, told = await denied(rig, "models", source=NAME), rig.hub.state()["sources"]
        await done(rig, "account-add", name=NAME, folder="/home/user/.claude-work")
        return gone, told, await done(rig, "models", source=NAME), number(rig, KEPT.id)
    gone, told, again, count = asyncio.run(case())
    assert gone == f"no account or CLI is called {NAME}: there are Claude Code" and len(told) == 1
    assert "models" not in told[0] and again["number"] == 0 and count is None


def test_a_cli_whose_file_lists_none_has_none(tmp_path):
    """Neither a list, nor a reason, nor a wait: a start there is given no model. Nothing is run for it."""
    async def case():
        clis = Clis(tmp_path)
        rig = await started(app_of(clis, A, sources=(AddedSource("two", "two", "Two", None),)))
        ran, said = len(clis.lines.ran), await done(rig, "models", source="Two")
        await rig.settle()
        return said, len(clis.lines.ran) - ran
    said, ran = asyncio.run(case())
    assert said == {
        "source": "two", "takes": "nothing", "set": None, "models": [],
        "waiting": False, "why": None, "number": 0} and ran == 0
