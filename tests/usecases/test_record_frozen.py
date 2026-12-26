"""The default source's record, byte for byte, through a whole made-up day (`frozen_record_rig`): as the code before any
other source could have a record wrote it, alone and with another source's record kept beside it. Would catch: a file
the version installed before could not read as its own, or a session of one account hidden, pinned, renamed or dropped
because of what was done to its copy in another.
"""
import asyncio                                                               # the day is async
import json                                                                  # the frozen texts
from dataclasses import replace                                              # one ability more

from tests.usecases.frozen_record_rig import A, B, E, FROZEN, PAGE_CALLER, day, sid  # the day, and its ids
from tests.usecases.two_rig import ALL, beside, its, there                   # the second source

DONE = (("adopt", {"session": its(A)}), ("adopt", {"session": its(B)}), ("pin", {"session": its(B)}),  # what is done to
        ("hide", {"session": its(A)}), ("restore", {"session_id": its(sid(A))}),  # the copies of A and B in another
        ("rename", {"session": its(A), "label": "another name"}), ("hide", {"session": its(B)}),  # account
        ("forget", {"session_id": its(sid(B))}), ("hide", {"session": its(A)}))


def texts() -> "list[list[str]]":
    """Each step and the file it left, as frozen."""
    return json.loads(FROZEN.read_text(encoding="utf-8"))                    # written by the code of before


def test_the_file_is_written_as_the_code_before_wrote_it(tmp_path):
    """One source: every step of the day leaves the bytes it always left."""
    assert [list(step) for step in asyncio.run(day(tmp_path))] == texts()


def test_another_source_never_changes_a_byte_of_it(tmp_path):
    """The other holds the same conversations under the same short ids, and has one thing done to it after each step."""
    acts, others = iter(DONE), []                                            # in order; the source of each start

    def join(rig) -> None:
        """Another account whose folder is a copy of the first one's."""
        others.append(beside(rig, there(A), there(B), there(E), can=replace(ALL, elsewhere=True)))

    async def one(rig, step: str) -> None:
        """Its list read, then the next act."""
        if step.startswith("as the run before"):                             # the start has read no record yet
            return
        await rig.sessions.poll_once(its(A))                                 # beside the default one's
        name, args = next(acts, (None, None))                                # none left: only the read
        if name is None:
            return
        if name == "forget":                                                 # its CLI deletes it first
            others[-1].rows = (there(A), there(E))                           # gone from its list
        answer = await rig.table.call(name, args, PAGE_CALLER)               # as the page sends it
        assert answer["ok"] is True, (name, args, answer)                    # done
    assert [list(step) for step in asyncio.run(day(tmp_path, join, one))] == texts()
    assert next(acts, None) is None                                          # every act was done
    other = json.loads((tmp_path / "data" / "haides" / "record-made-up.json").read_text(encoding="utf-8"))
    assert {k: (e["id"], e["state"], e["label"]) for k, e in other["entries"].items()} == {
        sid(A): (A, "hidden", "another name")}                               # its own: hidden there, open here
