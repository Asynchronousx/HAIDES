"""A session of a described CLI that has not begun (`model/held/first`): its CLI asks whether the folder is trusted, or
who signs in, and has told no id yet. Would catch: a first prompt that is gone with the window, one that is sent twice,
one that is sent without its person, and a key pressed at such a question.
"""
import asyncio                                                               # the app is one loop
import re                                                                    # a file's first lines
from pathlib import Path                                                     # the shipped files

import pytest                                                                # one case a CLI

from ade.model.held.first import NOT_BEGUN, NOT_BEGUN_ENDED, NOT_SAID        # what its row says
from ade.model.session import drawn_words, hint_of, state_words, to_stop     # what the list makes of it
from ade.model.source import Start                                           # what a person starts
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.fakes.groups_file import FakeGroupsFile                           # where the groups are kept
from tests.usecases.held_app_rig import HeldApp                              # the whole backend
from tests.usecases.held_source_rig import FULL, LEAST, Rig                  # a source with everything made up

PROMPT = "mend the bill"                                                     # the person's own words
ASKS = "state=blocked:kind=permission"                                       # «do you trust this folder?»
SHIPPED = Path(__file__).resolve().parents[2] / "ade" / "clis"               # those that come with the app
FILES = {path.stem: path.read_text(encoding="utf-8") for path in sorted(SHIPPED.glob("*.toml"))} | {"made up": FULL}
REPORTS = FULL.replace("versions = []", "versions = []\nhistory = true")     # one that tells its id late, for the app


def rig_of(root, text: str, before: "Rig | None" = None) -> Rig:
    """The CLI of this file, its server running; `before`: the run of the app that left its file."""
    for word in ("name", "program"):                                         # the first of each: the CLI's own
        text = re.sub(rf"(?m)^{word} = .*$", f'{word} = "madeup"', text, count=1)
    rig = Rig(root, text)
    if (server := rig.source._described.server) is not None:
        rig.lines.prints[server.check] = (0, server.running)
    rig.store = before.store if before else rig.store
    rig.source._kept._store = rig.store
    return rig


async def asked(rig: Rig, word: "str | None" = ASKS, prompt: "str | None" = PROMPT):
    """A session was started, and its CLI asks something before it begins; None: it says nothing of it. Its row."""
    ran = asyncio.ensure_future(rig.source.run(rig.source.start_line(Start("/work", "dark", prompt))))
    await rig.until(lambda: rig.ptys and rig.ptys[-1].opened, 0.05)
    if word:
        rig.says(word)
    await rig.until(ran.done, 0.5)
    assert ran.result().code == 0
    row, = await rig.rows()
    return row


async def opened(rig: Rig, row):
    """A person's press on the row: its terminal."""
    count = len(rig.ptys)
    view = asyncio.ensure_future(rig.source.view(row))
    await rig.until(lambda: len(rig.ptys) > count and rig.ptys[-1].opened, 0.05)
    return await view


def prompts(rig: Rig) -> int:
    """How many programs of this run were given the first prompt."""
    return sum(any(PROMPT in one for one in pty.opened.argv) for pty in rig.ptys if pty.opened)


@pytest.mark.parametrize("killed", [False, True])
@pytest.mark.parametrize("cli", FILES)
def test_it_is_there_again_and_its_prompt_is_sent_once(tmp_path, cli, killed):
    """The app is closed, or killed, while the CLI asks: at the next start the row stands there asleep, with its name
    and its folder, and nothing is run. A press starts it with the same line; once it works the prompt is in no file,
    and no later start of the app sends it again."""
    # Catches: finding A4, for each CLI that ships and for a made-up one.
    async def test():
        first = rig_of(tmp_path, FILES[cli])
        row = await asked(first)
        line = first.ptys[-1].opened.argv
        await first.passes(1)
        if not killed:
            await first.source.close()
            await first.views.end_all()
        second = rig_of(tmp_path, FILES[cli], first)
        await second.source.load()
        there, = await second.rows()
        assert (there.key, there.name, there.cwd, there.started_at) == (row.key, PROMPT, "/work", row.started_at)
        assert drawn_words(there) == NOT_BEGUN and not state_words(there).orange and there.pid is None
        assert hint_of(there).endswith("starts it again with the same first prompt")
        assert second.source.last() == () and second.ptys == [] and not to_stop(there)
        view = await opened(second, there)
        assert second.ptys[-1].opened.argv == line and prompts(second) == 1
        second.says(ASKS)
        assert await second.source.view(there) is view and len(second.ptys) == 1  # a second press: the same one
        second.says("state=working")
        await second.passes(1)
        kept, = second.store.files["madeup"]
        assert kept.first is None and kept.begun
        second.says("state=done")
        await second.passes(4)
        await second.source.close()
        third = rig_of(tmp_path, FILES[cli], second)
        await third.source.load()
        for one in await third.rows():
            try:
                await opened(third, one)
            except (OSError, AssertionError):                                # no id was told: no way back to that one
                pass
        assert prompts(third) == 0
    asyncio.run(test())


@pytest.mark.parametrize("cli, given", [("pi", {"model": "made/up", "effort": "high"}),
                                        ("codex", {"model": "made-up", "worktree": True})])
def test_it_starts_again_with_the_model_the_effort_and_the_worktree_it_was_given(tmp_path, cli, given):
    """What a person chose in New session is on the second line as on the first."""
    # Catches: a session that comes back with the account's usual model, or that edits the folder in place.
    async def test():
        first = rig_of(tmp_path, FILES[cli])
        ran = asyncio.ensure_future(first.source.run(first.source.start_line(Start("/work", "dark", PROMPT, **given))))
        await first.until(lambda: first.ptys and first.ptys[-1].opened, 0.05)
        first.says(ASKS)
        await first.until(ran.done, 0.5)
        await first.passes(1)
        second = rig_of(tmp_path, FILES[cli], first)
        await second.source.load()
        there, = await second.rows()
        await opened(second, there)
        line = second.ptys[-1].opened.argv
        assert line == first.ptys[-1].opened.argv
        assert [given[one] for one in ("model", "effort") if one in given] == [
            line[line.index(flag) + 1] for flag in ("--model", "--thinking") if flag in line]
        assert ("--worktree" in line) == ("worktree" in given)
    asyncio.run(test())


@pytest.mark.parametrize("prompt", [PROMPT, None])
def test_a_program_that_ended_at_its_question(tmp_path, prompt):
    """By itself, or by Ctrl+C: the row says so and does not start by itself; a press starts it. At the app's next start
    it is there with its prompt; one that was opened with none is not."""
    # Catches: a prompt lost with a «no»; a list that fills with sessions that somebody opened and closed.
    async def test():
        rig = rig_of(tmp_path, FULL)
        await asked(rig, prompt=prompt)
        rig.ptys[-1].end(130)
        await rig.passes(1)
        row, = await rig.rows()
        assert drawn_words(row) == NOT_BEGUN_ENDED and len(rig.ptys) == 1
        assert ("same first prompt" in hint_of(row)) == (prompt is not None)
        await rig.source.close()
        second = rig_of(tmp_path, FULL, rig)
        await second.source.load()
        assert len(await second.rows()) == (prompt is not None)
        await opened(rig, row)
        assert rig.ptys[-1].opened.argv == rig.ptys[0].opened.argv
    asyncio.run(test())


def test_one_that_was_only_opened_comes_back_empty(tmp_path):
    """As a session of Claude Code that waits for its first prompt does."""
    # Catches: a session prepared in a folder, gone overnight.
    async def test():
        rig = rig_of(tmp_path, FULL)
        await asked(rig, "state=idle", None)
        await rig.source.close()
        second = rig_of(tmp_path, FULL, rig)
        await second.source.load()
        row, = await second.rows()
        assert drawn_words(row) == NOT_BEGUN and hint_of(row).endswith("starts it again")
        await opened(second, row)
        assert second.ptys[-1].opened.argv[1:] == ()
    asyncio.run(test())


def test_one_that_says_nothing_is_not_called_unbegun(tmp_path):
    """Codex says nothing while it asks for a sign-in; another CLI never says anything. The row says that nobody knows.
    One that goes by an id of the app's own is opened by it, and gets no second prompt."""
    # Catches: a whole turn done twice because the row said that there was none.
    async def test():
        rig = rig_of(tmp_path, FULL)
        await asked(rig, None)
        await rig.passes(1)
        assert [one.first.prompt for one in rig.store.files["madeup"]] == [PROMPT]  # the app may be killed from here on
        await rig.source.close()
        second = rig_of(tmp_path, FULL, rig)
        await second.source.load()
        assert [drawn_words(row) for row in await second.rows()] == [NOT_SAID]
        own = LEAST.replace("start = []", 'start = ["--id", "{id}"]\nprompt = ["--id", "{id}", "{prompt}"]').replace(
            '"report"', '"ours"')
        rig = rig_of(tmp_path, own)
        row = await asked(rig, None)
        await rig.source.close()
        second = rig_of(tmp_path, own, rig)
        await second.source.load()
        await opened(second, row)
        second.says("state=idle")                                            # it speaks now: still not unbegun
        await second.passes(4)
        assert prompts(second) == 0 and second.store.files["madeup"][0].first is None
    asyncio.run(test())


def test_a_whole_turn_in_one_read_is_a_turn(tmp_path):
    """On a busy computer the work and the rest after it come together."""
    # Catches: a prompt kept, and sent again, because nobody saw the program work.
    async def test():
        rig = rig_of(tmp_path, FULL)
        await asked(rig)
        rig.ptys[-1].emit(b"\x1b]7501;state=idle\x07\x1b]7501;state=working\x07\x1b]7501;state=idle\x07")
        await rig.passes(4)
        kept, = rig.store.files["madeup"]
        assert (kept.state, kept.begun, kept.first) == ("idle", True, None)
    asyncio.run(test())


def test_the_app_ends_before_its_first_word(tmp_path):
    """The program runs and has said nothing yet: its session is kept all the same."""
    # Catches: a prompt lost in the two seconds after «Start».
    async def test():
        rig = rig_of(tmp_path, FULL)
        ran = asyncio.ensure_future(rig.source.run(rig.source.start_line(Start("/work", "dark", PROMPT))))
        await rig.until(lambda: rig.ptys and rig.ptys[-1].opened)
        await rig.source.close()
        assert [one.first.prompt for one in rig.store.files["madeup"]] == [PROMPT]
        ran.cancel()
    asyncio.run(test())


@pytest.mark.parametrize("verb", ["stop", "delete"])
@pytest.mark.parametrize("open_now", [True, False])
def test_no_key_is_pressed_at_its_question(tmp_path, verb, open_now):
    """A stop closes its terminal and types nothing: Pi 1.11.0 takes Escape there for «go on without trust» and sends
    the prompt. One that is closed is not opened for it. A delete takes the prompt out of the file."""
    # Catches: a turn begun by the very act that was to end it.
    async def test():
        rig = rig_of(tmp_path, FULL)
        row = await asked(rig)
        if not open_now:
            await rig.views.close(f"madeup/{row.key}")
        count = len(rig.ptys)
        assert (await rig.act(verb, row)).code == 0
        await rig.passes(1)
        assert [one.fed for one in rig.ptys] == [[]] and len(rig.ptys) == count
        left = await rig.rows()
        assert [drawn_words(one) for one in left] == ([NOT_BEGUN] if verb == "stop" else [])
        assert [one.first.prompt for one in rig.store.files["madeup"]] == ([PROMPT] if verb == "stop" else [])
    asyncio.run(test())


async def waits(app: HeldApp, word: str = ASKS) -> str:
    """A session of the whole app whose CLI asks before it begins: its key."""
    count, ran = len(app.terminals), app.starts(PROMPT)
    await app.until(lambda: len(app.terminals) > count and app.terminals[-1].opened)
    app.says(word)
    row = (await ran).row
    await app.passes(1)
    return row.key


@pytest.mark.parametrize("grouped", [False, True])
def test_in_the_whole_app_with_its_name_its_pin_and_its_group(tmp_path, grouped):
    """Closed and opened: the row is in the list with the name the person gave it, pinned, selected, its card says how
    it goes on, and nothing runs before a press."""
    # Catches: a record that lets go of what no CLI knows; a selected row that sends its prompt by itself.
    async def test():
        kept, app = FakeGroupsFile(), HeldApp(tmp_path, text=REPORTS)        # the groups' file, over both starts
        app.sessions.groups.use_file(kept)
        (await app.begin()).join()
        key = await waits(app)
        await app.do("rename", session=key, label="the bill")
        if grouped:                                                          # one that joins a group leaves its pin
            assert (await app.table.call("group", {"session": key, "name": "Shop"}, PAGE_CALLER))["ok"]
        else:
            await app.do("pin", session=key)
        await app.passes(1)
        assert app.hub.state().get("closing", []) == []
        await app.end()
        again = HeldApp(tmp_path, app, REPORTS)
        again.sessions.groups.use_file(kept)
        again.hub.apply(lambda view: app.hub.view)                           # the row they had selected
        await again.begin()
        page, _sink = again.join()
        await again.passes(2)
        row, = again.rows()
        assert (row["key"], row["name"], row["pinned"], row["words"]) == (key, "the bill", not grouped, NOT_BEGUN)
        groups = {group["id"]: group["name"] for group in again.hub.state().get("groups", [])}
        assert groups.get(row.get("in_group")) == ("Shop" if grouped else None)
        assert again.terminals == [] and "stop" not in row["actions"]
        await again.do("select", session=key, open=True)
        await again.until(lambda: again.terminals and again.terminals[-1].opened, 0.05)
        assert PROMPT in again.terminals[0].opened.argv
        await again.end()
    asyncio.run(test())


def test_hidden_it_is_in_the_history_and_forgotten_its_prompt_is_gone(tmp_path):
    """Hidden while it asks and at the next start: in the History, not in the list; brought back it is started anew;
    forgotten there, no file has the prompt."""
    # Catches: somebody's words that stay on the disk after they took the session away.
    async def test():
        app = await HeldApp(tmp_path, text=REPORTS).begin()
        app.join()
        key = await waits(app)
        hidden = (await app.ends("hide", session=key))["session_id"]
        assert app.rows() == [] and app.terminals[0].fed == []
        await app.end()
        again = await HeldApp(tmp_path, app, REPORTS).begin()
        again.join()
        assert again.rows() == [] and again.terminals == []
        await again.do("restore", session_id=hidden)
        await again.until(lambda: again.terminals and again.terminals[-1].opened, 0.05)
        assert PROMPT in again.terminals[0].opened.argv
        again.says(ASKS)
        await again.passes(1)
        await again.ends("hide", session=key)
        await again.do("forget", session_id=hidden)
        await again.passes(1)
        assert again.held_store.files["madeup"] == () and len(again.terminals) == 1
        await again.end()
    asyncio.run(test())


def test_closing_asks_only_for_what_is_lost(tmp_path):
    """One that asks before its first turn is not named, whether a server keeps its CLI's sessions or not; a text typed
    there and not sent is."""
    # Catches: a question before closing where nothing is lost; none where a text is.
    async def test():
        alone = REPORTS[:REPORTS.index("[server]")] + REPORTS[REPORTS.index("[account]"):]
        app = await HeldApp(tmp_path, text=alone).begin()
        page, _sink = app.join()
        await waits(app)
        assert app.hub.state().get("closing", []) == [] and app.parent.lines == []
        app.says("state=idle")
        await app.passes(4)
        app.terminal.report(page, "input", True)
        app.terminal.send_input(page, b"and the")
        await app.passes(1)
        assert [one["words"] for one in app.hub.state()["closing"]] == ["has unsent text"]
        await app.end()
    asyncio.run(test())
