"""The model of a session that a line gives it before its terminal opens (`[models] before`), with a program that runs
in real terminals and draws the model its session has (`tests/programs/made_up_opener.py`): what a person named, or
what is set there, and no terminal and no row when it cannot be given.
"""
from __future__ import annotations

import asyncio
import json
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

from ade.adapters.cli_lines import CliLines
from ade.adapters.clock import Clock
from ade.adapters.outlive import Outlive
from ade.adapters.pty_bridge import Pty
from ade.model.cli_description import parse
from ade.model.palette import BUILTIN, from_file
from ade.model.source import Start
from ade.usecases import held_models
from ade.usecases.held_source import HeldSource, Parts
from ade.usecases.held_views import HeldViews
from tests.fakes.env import FakeEnv
from tests.fakes.held_store import FakeHeldStore
from tests.fakes.log import FakeLog

PROGRAMS = Path(__file__).parents[1] / "programs"
FILE = (PROGRAMS / "opener.toml").read_text(encoding="utf-8")
ODD = 'a "folder" \\ with, blanks & 100%'                                    # signs that JSON or an address changes
SET = {"provider": "two", "model": "own/tuned", "effort": "high"}            # one that its list does not name


class Env(FakeEnv):
    """The environment the program is found in."""

    def __init__(self, folder: Path):
        """A folder of the test's own."""
        super().__init__(folder / "app", home=folder)
        self._folder = folder

    def pty_environment(self) -> "dict[str, str]":
        """Its PATH."""
        return {"PATH": f"{self._folder / 'bin'}:/usr/bin:/bin", "TERM": "xterm-256color", "LANG": "C.UTF-8"}


class Real:
    """The source of the made-up CLI over real terminals and real lines, with an account of its own."""

    def __init__(self, folder: Path, file: str = FILE):
        """The program on a PATH of its own; nothing runs."""
        self.home, self.work, self.log = folder / "home", folder / "work", FakeLog()
        for one in (folder / "bin", self.home, self.work):
            one.mkdir()
        program = folder / "bin" / "opener"
        text = (PROGRAMS / "made_up_opener.py").read_text(encoding="utf-8")
        program.write_text(f"#!{sys.executable} -I\n{text}", encoding="utf-8")
        program.chmod(0o755)
        clock, lines = Clock(), CliLines()
        self.views = HeldViews(Pty, clock, self.log, lambda: from_file(BUILTIN["haides"]), lambda: (100, 30))
        self.source = HeldSource(parse(file, "opener"), Parts(Env(folder), clock, self.log, FakeHeldStore(), lines,
                                                              Outlive(lines), self.views), "one", str(self.home))

    def sets(self, what: dict, at: "Path | None" = None) -> None:
        """What a person has set, for every folder or in the file `at`."""
        file = at or self.home / "settings.json"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(what), encoding="utf-8")

    async def start(self, prompt: "str | None" = "mend the bill", model: "str | None" = None, folder: str = "a"):
        """How a start in a new folder ended."""
        where = self.work / folder
        where.mkdir(exist_ok=True)
        return await self.source.run(self.source.start_line(Start(str(where), "dark", prompt, model)))

    def made(self) -> "list[dict]":
        """The sessions that were made before a terminal opened."""
        return [json.loads(one.read_text(encoding="utf-8")) for one in sorted((self.home / "made").glob("*.json"))]

    async def asked(self, count: int) -> "list[dict]":
        """The prompts that were sent, once there are as many."""
        file = self.home / "asked.jsonl"
        for _ in range(1000):
            if file.exists() and len(lines := file.read_text(encoding="utf-8").splitlines()) >= count:
                return [json.loads(line) for line in lines]
            await asyncio.sleep(0.01)
        raise AssertionError("it was not asked")

    async def refused(self, *words: str, **asks) -> None:
        """A start that is refused with each of these words, with no terminal, no row and no session made."""
        before, ended = len(self.made()), await self.start(**asks)
        assert ended.code != 0 and all(word in ended.stderr for word in words), ended.stderr
        assert self.views.count == 0 and (await self.source.read_rows()).rows == () and len(self.made()) == before


def on(case, file: str = FILE):
    """Run `case(real)`; every terminal is closed at its end, and its folder goes."""
    folder = Path(tempfile.mkdtemp(prefix="opener"))

    async def run():
        real = Real(folder, file)
        try:
            return await case(real)
        finally:
            await real.source.close()
    try:
        return asyncio.run(run())
    finally:
        shutil.rmtree(folder)


@pytest.mark.parametrize("prompt", [None, "mend the bill"])
@pytest.mark.parametrize("model, provider", [("one/small", "one"), ("two/small", "two"), ("one/deep/one", "one")])
def test_a_session_has_the_model_that_was_named(prompt, model, provider):
    """Before its first turn, under one of two providers that have a model of the same name, in a folder whose name has
    every sign that would have to be written another way."""
    # Catches: the id taken apart at its last stroke; a folder that breaks the JSON it stands in.
    async def case(real):
        assert (await real.start(prompt, model, ODD)).code == 0
        made, = real.made()
        return made, prompt and (await real.asked(1))[0], str(real.work / ODD)
    made, asked, folder = on(case)
    assert (made["provider"], made["model"], made["folder"]) == (provider, model.partition("/")[2], folder)
    assert "effort" not in made and (asked is None or asked == {**made, "prompt": prompt})


def test_two_starts_at_once_have_each_its_own():
    """Neither has the other's model, nor its folder."""
    # Catches: one place for what is under way, which the second start writes over.
    async def case(real):
        ends = await asyncio.gather(real.start(model="one/small", folder="a"),
                                    real.start(model="two/small", folder="b"))
        return [one.code for one in ends], await real.asked(2)
    codes, asked = on(case)
    assert codes == [0, 0]
    assert sorted((one["provider"], Path(one["folder"]).name) for one in asked) == [("one", "a"), ("two", "b")]


def test_a_first_prompt_goes_to_the_model_that_is_set():
    """By its name, with the effort that is set with it, though the CLI's list does not name it. Without a prompt nobody
    is asked, and the CLI does as ever."""
    # Catches: the first words of a person sent to a model that the CLI took by itself.
    async def case(real):
        real.sets(SET)
        assert (await real.start()).code == 0
        asked = await real.asked(1)
        assert (await real.start(None, folder="b")).code == 0
        return asked, real.made()
    (asked,), made = on(case)
    assert (asked["provider"], asked["model"], asked["effort"]) == ("two", "own/tuned", "high") and len(made) == 1


def test_a_first_prompt_waits_until_its_model_is_there():
    """The CLI has a person's own models a moment after its maker's; one that never comes refuses the start in words."""
    # Catches: a prompt that a CLI drops, or gives to another model, for it has not read its settings yet.
    async def case(real):
        assert (await real.start(model="two/small", prompt=None)).code == 0
        looked = (real.home / "seen.txt").exists()                           # with no prompt nothing can be lost
        assert (await real.start(model="two/small", folder="b")).code == 0
        return looked, (real.home / "seen.txt").read_text(encoding="utf-8").splitlines(), await real.asked(1)
    looked, seen, (asked,) = on(case)
    assert not looked and len(seen) == 3 and asked["provider"] == "two"


def test_a_model_that_never_comes_refuses_the_start(monkeypatch):
    """After the time it is given, with its name; nothing was made."""
    monkeypatch.setattr(held_models, "READY_S", 0.5)

    async def case(real):
        real.sets({**SET, "model": "never"})
        await real.refused("Opener does not have the model two/never in this folder")
    on(case)


def test_with_none_set_a_start_is_the_line_it_was():
    """No session is made: the CLI's own choice."""
    async def case(real):
        assert (await real.start()).code == 0
        return await real.asked(1), real.made()
    (asked,), made = on(case)
    assert asked["model"] == "usual" and made == []


def test_what_is_set_is_offered_and_can_be_named():
    """It stands before those of the list, once there is a list; and a start can be given it."""
    async def case(real):
        real.sets(SET)
        real.source.models(True, False, str(real.work))
        while real.source.models(False).waiting:
            await asyncio.sleep(0.01)
        known = real.source.models(False, False, str(real.work))
        assert (await real.start(model="two/own/tuned")).code == 0
        return known, await real.asked(1)
    known, (asked,) = on(case)
    assert known.set.id == "two/own/tuned" and known.set.efforts == () == known.known[0].efforts  # none to choose
    assert [(one.id, one.group) for one in known.known] == [
        ("two/own/tuned", "two"), ("one/small", "one"), ("one/deep/one", "one"), ("two/small", "two")]
    assert asked["model"] == "own/tuned"


def test_a_folder_that_names_another_model_leaves_it_unsaid():
    """Whether the folder's file counts is that CLI's to say: a prompted start names its model, or is refused."""
    # Catches: «Auto · x» over a session that goes to y.
    async def case(real):
        real.sets(SET)
        real.sets({"provider": "one", "model": "small"}, real.work / "a" / ".opener" / "settings.json")
        await real.refused("Opener could not say which model is set", ".opener/settings.json in this folder",
                           "Choose a model by its name")
        assert (await real.start(model="one/small")).code == 0
        return real.source.models(False, False, str(real.work / "a")).set
    assert on(case) is None


@pytest.mark.parametrize("model, words", [
    ("one/gone", ("Opener lists no model one/gone now",)),                   # it was there yesterday
    ("small", ("Opener lists no model small now",)),                         # two have it: none is taken for the other
])
def test_a_model_that_is_not_there_is_never_another(model, words):
    """Refused in words before anything is made."""
    on(lambda real: real.refused(*words, model=model))


def test_a_line_that_fails_refuses_the_start():
    """With the CLI's own words, made safe; and an older list that still stands does not help."""
    # Catches: a terminal opened on a session without its model; a CLI's control characters in a message.
    async def case(real):
        (real.home / "fails").write_text("no \x1b[31mnetwork\nand more", encoding="utf-8")
        await real.refused("could not be asked for its models", "network", model="one/small")
        real.sets({**SET, "provider": "one", "model": "small"})
        await real.refused("did not take the model one/small", "network")
        (real.home / "fails").unlink()
        (real.home / "settings.json").write_text("{ not JSON", encoding="utf-8")
        await real.refused("could not say which model is set")
    on(case)


@pytest.mark.parametrize("printed, ids", [
    ("", []), ("No models available. Use /login\n", []), ("provider  model\n", []),
    ("provider  model  extra\none  a\nonly-one\n\none  b  x\n", ["one/b"]),
    ("provider  model\n" + "\n".join(f"p{n % 7}  m-{n}" for n in range(2500)) + "\n", 2500),
    ("provider  model\none  \x1b[31mred\none  --flag\none  a\\b;rm\nthree  good\n", ["three/good"]),
])
def test_whatever_it_prints_only_what_can_be_named_is_offered(printed, ids):
    """Nothing, a sentence, a head alone, lines of another width, thousands, and text that is no name."""
    # Catches: a word of a sentence offered as a model, an escape sequence in the panel, an option given for a model.
    async def case(real):
        (real.home / "lists.txt").write_text(printed, encoding="utf-8")
        real.source.models()
        while real.source.models(False).waiting:
            await asyncio.sleep(0.01)
        return real.source.models(False)
    known = on(case)
    assert (len(known.known) if isinstance(ids, int) else [one.id for one in known.known]) == ids
    assert known.silent == (ids == []) and known.setup == "opener login"
