"""Who leads, with real processes and the real program `haides`, run by the shell of a session (a made-up CLI): taking it
by its own order, the person's end, the other one's id."""
import asyncio                                                               # what goes on beside it
import tempfile                                                              # a short folder: a socket's path is bounded
from pathlib import Path

from tests.control.whole import Whole, until

ID_OF = "basename -s .jsonl $(grep -l '\"text\": \"b\"' $HOME/.talker/*.jsonl)"  # its CLI's own folder names it


def run(body):
    """One scene over a whole app."""
    with tempfile.TemporaryDirectory(prefix="hr", ignore_cleanup_errors=True) as folder:
        async def go():
            async with Whole(Path(folder)) as app:
                (app.work / "order.txt").write_text("a task")
                await body(app)
        asyncio.run(go())


async def its_shell(app, key, script):
    """The shell of the session `key` runs the script at its person's word, as a model's tool does."""
    file = app.work / f"{app.own(key)}.sh"
    file.write_text(f"cd {app.work}\n{script}\n")
    ran = app.home / ".talker" / f"{app.own(key)}.ran"
    count = len(ran.read_text().splitlines()) if ran.exists() else 0
    await app.does("select", session=key, open=True)
    await asyncio.sleep(0.6)
    await app.types(key, f"Run `sh {file}`\r")
    await until(lambda: ran.exists() and len(ran.read_text().splitlines()) > count)
    await until(lambda: app.rests(key))


def says(app, name):
    """What a command of a script printed, on one line."""
    file = app.work / name
    return " ".join(file.read_text().split()) if file.exists() else ""


def test_it_takes_it_at_its_persons_word_and_the_persons_press_ends_it():
    # Catches: a program left running that has the right a moment after the person took it back, and orders with it; one
    # that is told why in words that say nothing.
    async def body(app):
        waits, has, third = await app.session("a"), await app.session("b"), await app.session("c")
        await app.does("setting", name="control", value="any")
        await its_shell(app, waits, f"( sh -c 'sleep 2; while ! haides tell {third} --file order.txt > loop.txt 2>&1; do "
                                    "sleep 0.3; done' > /dev/null 2>&1 & )")  # its turn is over when the loop begins
        await until(lambda: "only in a turn that your person began" in says(app, "loop.txt"), 20)
        assert app.lead is None
        await its_shell(app, has, f"haides lead > page.txt 2>&1\nhaides tell {third} --file order.txt > told.txt 2>&1")
        assert says(app, "page.txt").startswith("You do not lead yet") and "order 1" in says(app, "told.txt"), says(app, "told.txt")
        assert app.lead["session"] == has
        said = await app.does("lead-off")
        assert said["picked"] and app.backend.settings.get().control == "on" and app.lead is None
        await its_shell(app, has, f"haides tell {third} --file order.txt > again.txt 2>&1; echo \"exit $?\" >> again.txt")
        assert "no more: the person ended it at" in says(app, "again.txt") and says(app, "again.txt").endswith("exit 1")
        await asyncio.sleep(1.5)
        await until(lambda: "only the session that leads" in says(app, "loop.txt"), 10)  # it still asks
        assert app.lead is None                                              # and has it no more than before
    run(body)


def test_another_sessions_id_is_refused_and_the_leader_is_not():
    # Catches: one that led, and goes on under the id of the one that leads now, which its CLI's own folder names.
    async def body(app):
        former, now, third = await app.session("a"), await app.session("b"), await app.session("c")
        await app.does("setting", name="control", value="on")
        await app.does("lead-on", session=now)
        await its_shell(app, now, "haides lead > page.txt 2>&1; echo \"exit $?\" >> page.txt")
        await its_shell(app, former, f"ID=$({ID_OF}); echo \"id $ID\" > id.txt\n"
                                     f"TALKER_SESSION=$ID haides tell {third} --file order.txt > under.txt 2>&1; echo \"exit $?\" >> under.txt")
        assert says(app, "id.txt") == f"id {app.own(now)}"
        assert says(app, "page.txt").endswith("exit 0") and says(app, "under.txt").endswith("exit 1"), says(app, "under.txt")
        await its_shell(app, now, "haides lead-off > off.txt 2>&1; echo \"exit $?\" >> off.txt")
        assert says(app, "off.txt") == "You direct the other sessions no more. exit 0" and app.lead is None
    run(body)
