"""The third host's `haides` in a session (`ade/adapters/windows/client_launcher.py`): the packaged program's own folder, on
made-up paths; nothing is written and nothing is run. That a session there finds it is seen on the real system
(`tests/native/lab_packaged.py`)."""
import json                                                                  # the product's file
from pathlib import Path                                                     # the folder for the PATH

import pytest                                                                # one case a program

from ade.adapters.client_launcher import FAILED, NONE, OWN, Outcome          # how it went
from ade.adapters.windows import client_launcher                             # under test
from tests.unit.native_scripts import REPO, VALUES, native_config, systems   # how the packaging names the program

PLACE = "C:\\Users\\Made Up\\AppData\\Local\\Programs\\haides\\resources\\backend"  # one person's installed app


def test_the_folder_of_the_packaged_program_is_named_and_nothing_is_written(tmp_path):
    # Catches: a launcher written that no program there can start by its name, or the folder it would have been in put
    # on the PATH.
    for name in ("haides.exe", "HAIDES.EXE"):                                # names have no case there
        made = client_launcher.write(tmp_path / "bin", [f"{PLACE}\\{name}"])  # packaged
        assert made == Outcome(OWN, folder=Path(PLACE)), name                # its own folder
    assert not list(tmp_path.iterdir())                                      # nothing was written
    assert made.fields() == {"state": "own"}                                 # what the log says: no path


@pytest.mark.parametrize("argv, wanted", [(None, Outcome(NONE)), ([], Outcome(FAILED, "no absolute program")),
    ([""], Outcome(FAILED, "no absolute program")), (["haides.exe"], Outcome(FAILED, "no absolute program")),
    (["\\apps\\haides.exe"], Outcome(FAILED, "no absolute program")), ([f"{PLACE}\\ade.exe"], Outcome(FAILED, "another name")),
    (["C:\\a;b\\haides.exe"], Outcome(FAILED, "separator in folder"))])
def test_what_gives_no_haides_is_said_and_never_put_on_the_path(argv, wanted):
    # Catches: the current folder, or half of another one, put first where every session looks for its programs.
    assert client_launcher.write(Path("C:\\data\\bin"), argv) == wanted      # by its kind, never the path


def test_the_packaging_gives_the_program_that_name():
    # Catches: the packaged backend called otherwise, so that no session finds the client.
    row = systems.WINDOWS                                                    # that system's
    slug = json.loads((REPO / "product.json").read_text(encoding="utf-8"))["slug"]  # the product's own
    assert native_config.filled(row.backend, {**VALUES, "slug": slug}) + row.ending == client_launcher.PROGRAM  # one name
