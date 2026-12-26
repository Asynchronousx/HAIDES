"""What is read and written under a folder that may be too long for the system: every call to the disk is made with the
path `Env.extended` gives, on any host. Here that is another folder's, so that a call made without it finds nothing."""
import asyncio                                                               # the reader is a coroutine
from pathlib import Path                                                     # the two folders

import pytest                                                                # a missing folder

from ade.adapters.claude.transcript_reader import TranscriptReader           # under test
from ade.adapters.env import AppDirs, Env                                    # the contract; the app's folders
from ade.adapters.settings_store import SettingsStore, StoreError            # under test
from ade.model.path_form import MOST                                         # that system's limit


class Elsewhere(Env):
    """Folders under `<root>/said`, where nothing is; what `extended` gives is under `<root>/there`. Each room asked."""

    def __init__(self, root: Path):
        """Nothing is made here."""
        super().__init__({})                                                 # nobody's variables
        self.root, self.rooms = root, []                                     # the test's own folder; each call's room

    def config_dir(self) -> Path:
        """As a person's variable says it."""
        return self.root / "said" / ".claude"                                # never there

    def app_dirs(self) -> AppDirs:
        """The settings alone are asked for."""
        return AppDirs(*[self.root / "said" / "app"] * 4)                    # never there

    def extended(self, path: Path, room: int = 0) -> Path:
        """The same path in the other folder."""
        self.rooms.append(room)                                              # how much may still come after it
        return self.root / "there" / path.relative_to(self.root / "said")    # where everything is


def test_every_read_of_a_transcript_goes_by_the_long_form(tmp_path):
    # Catches: a session in a deep checkout with no subagents, no Diff group and no cover, because its files are past
    # the system's limit and were asked for without the mark.
    env, name = Elsewhere(tmp_path), "0b0b0b0b-made-up"                      # a session's id
    project = tmp_path / "there" / ".claude" / "projects" / "C--Users-M-app"  # its folder's
    (project / name / "subagents").mkdir(parents=True)                       # one subagent ran
    (project / f"{name}.jsonl").write_text("one\n"), (project / "CON.jsonl").write_text("two\n")  # two conversations
    (project / name / "subagents" / "agent-a1.jsonl").write_text("three\n")  # its transcript
    (project / name / "subagents" / "agent-a1.meta.json").write_text('{"agentType": "Explore"}')  # what it was
    reader = TranscriptReader(env)                                           # under test

    async def body():
        path = await reader.find_transcript(name)                            # by its id
        device = await reader.find_transcript("CON")                         # a file's name like any other
        listed = await reader.newest_transcripts(9)                          # both
        return path, device, listed, await reader.subagent_files(path), await reader.read_from(path, 0), \
            await reader.read_end(path), await reader.read_start(device)     # each read there is
    path, device, listed, helpers, data, end, start = asyncio.run(body())
    assert path == project / f"{name}.jsonl" and device == project / "CON.jsonl"  # where the long form leads
    assert {found.session_id for found in listed.files} == {name, "CON"} and listed.unreadable == 0  # both
    assert [(helper.agent, helper.meta) for helper in helpers] == [("a1", {"agentType": "Explore"})]  # with its words
    assert (data, end, start) == ((b"one\n", 4), (b"one\n", 0), b"two\n")    # and each file's own
    assert min(env.rooms) > MOST                                             # always marked there: `CON` is no device
    (tmp_path / "said").mkdir()                                              # the variable's folder is still not there
    with pytest.raises(FileNotFoundError) as said:                           # a wrong variable
        asyncio.run(TranscriptReader(Elsewhere(tmp_path / "none")).find_transcript(name))
    assert said.value.filename == str(tmp_path / "none" / "said" / ".claude")  # in words a person can use


def test_every_palette_goes_by_the_long_form(tmp_path):
    # Catches: a palette with a long name that is imported, and is then not in the list; or one read from a deep folder
    # said to be «no such file».
    env, name = Elsewhere(tmp_path), "n" * 200                               # as long as a name can be
    store = SettingsStore(env)                                               # under test
    assert store.list_themes() == []                                         # none yet
    store.write_theme(name, {"name": name})                                  # one
    assert store.list_themes() == [name] and store.read_theme(name) == {"name": name}  # listed, read
    assert not (tmp_path / "said").exists() and min(env.rooms) >= 14         # with the temporary name's own characters
    (tmp_path / "there" / "mine.json").write_text("{}")                      # a person's file
    assert store.read_import_file(str(tmp_path / "said" / "mine.json"), 99) == "{}"  # read
    with pytest.raises(StoreError, match="said/none.json: no such file"):    # named as the person wrote it
        store.read_import_file(str(tmp_path / "said" / "none.json"), 99)
