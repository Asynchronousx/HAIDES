"""`adapters/lead_file` on the disk and in memory: one contract."""
import asyncio                                                               # its calls are awaited

import pytest                                                                # both kinds

from ade.adapters.env import Env
from ade.adapters.lead_file import LEAD_FILE, LeadFile
from tests.contract.test_groups_file import environ
from tests.fakes.lead_file import FakeLeadFile


@pytest.fixture(params=["real", "fake"])
def file(request, tmp_path):
    """The file on a disk of its own, or the fake."""
    return LeadFile(Env(environ(tmp_path))) if request.param == "real" else FakeLeadFile()


def test_who_led_is_told_once(file):
    # Catches: a start that says for ever that a lead stopped.
    async def body():
        await file.write("a1b2c3d4", 12.5)
        return await file.take(), await file.take()
    assert asyncio.run(body()) == (("a1b2c3d4", 12.5), None)


def test_a_leading_that_ended_leaves_nothing(file):
    # Catches: a leading that the person ended, said at the next start as one that the app stopped.
    async def body():
        await file.forget()                                                  # none is there: no error
        await file.write("a1b2c3d4", 12.5)
        await file.forget()
        return await file.take()
    assert asyncio.run(body()) is None


@pytest.mark.parametrize("text", ["", "no json", "[]", '{"session": 3, "since": 1}', '{"session": "a", "since": true}'])
def test_a_damaged_file_says_nothing_and_goes(tmp_path, text):
    # Catches: a start that ends in a damaged file.
    env = Env(environ(tmp_path))
    path = env.app_dirs().data / LEAD_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    assert asyncio.run(LeadFile(env).take()) is None
