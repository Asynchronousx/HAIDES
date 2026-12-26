"""`fs_watch` told that it is on the third host: its helper's paths, written as that system writes them, come out in the
app's one form, and are filtered in it."""
import asyncio                                                               # the watcher's stream
import json                                                                  # a helper's line
import ntpath                                                                # that system's absolute path

from ade.adapters import fs_watch                                            # under test
from ade.adapters.fs_watch import FsEvent                                    # what comes out
from ade.model.path_form import WINDOWS                                      # that system, by its name

APP = "C:\\Users\\M\\app"                                                    # a checkout, as that system says it


def test_a_change_is_told_in_the_one_form_of_a_path(monkeypatch):
    # Catches: a file changed on the disk that never shows in the Diff, because its path is written with the other slash
    # or a small drive letter; or the noise of `.git` let through for the same reason.
    monkeypatch.setattr(fs_watch.os.path, "abspath", ntpath.abspath)         # as it is there
    roots, ignored = fs_watch._prepared(["c:\\Users\\M\\app", "C:/Users/M/two"], (".git",), WINDOWS)  # two spellings
    assert roots == ["C:/Users/M/app", "C:/Users/M/two"]                     # what is watched, in the one form
    lines = [[1, f"{APP}\\è a.txt"], [2, "c:/Users/M/app/sub/b.py"], [1, f"{APP}\\.git\\index"]]
    said = fs_watch._batch(json.dumps(lines).encode(), roots, ignored, WINDOWS)  # one line of the helper
    assert said == (FsEvent("modified", "C:/Users/M/app/sub/b.py"), FsEvent("added", "C:/Users/M/app/è a.txt"))


class Helper:
    """A helper that is ready, says one change, then ends."""

    def __init__(self):
        """Its lines, and how often it was ended."""
        change = json.dumps([[1, f"{APP}\\a.txt"]]).encode()                 # as that system writes a path
        self.lines, self.ended = [b'{"ready": true}', change, None], 0       # in order

    async def line(self):
        """The next one; None at its end."""
        return self.lines.pop(0)                                             # as it comes

    async def end(self):
        """Told to end."""
        self.ended += 1                                                      # counted


def test_the_watcher_starts_its_helper_in_the_way_given_and_says_every_change_so():
    # Catches: the helper started in the first host's way (a console window beside the app), or a stream that forgets
    # whose paths it says after its start.
    helper, asked = Helper(), []                                             # the one that runs; each start

    async def start(argv, cwd, env):
        """The host's own start."""
        asked.append(argv)                                                   # its line
        return helper                                                        # running

    async def body():
        stream = await fs_watch.FsWatch(start=start, host=WINDOWS).start(["C:/Users/M/app"], ())  # one folder
        batch = await anext(stream)                                          # its first change
        await stream.aclose()                                                # the app is done with it
        return batch
    assert asyncio.run(body()) == (FsEvent("added", "C:/Users/M/app/a.txt"),)  # in the one form
    assert len(asked) == 1 and helper.ended == 1                             # one helper, not left behind
