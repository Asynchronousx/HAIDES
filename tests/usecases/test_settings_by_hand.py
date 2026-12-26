"""`settings.json` changed by hand while the app runs: what a person wrote counts from the next change in the window on,
as it would from the next start on; a file with something in it that cannot be used is kept beside the new one, whole, and
that is said. Two settings can only be changed there: the cap on live sessions and the quiet period."""
import json                                                                  # the file, by hand

import pytest                                                                # good text, half of it, a refused line

from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.settings_store import SettingsStore, StoreError            # the real one, in the test's folder
from tests.contract.test_settings_store import environ                       # its folders
from tests.usecases.settings_rig import MADE_UP, Settled                     # a palette; the service over the store


def running(tmp_path):
    """The service once a size was chosen in the window, and its file."""
    rig = Settled(SettingsStore(Env(environ(tmp_path))))
    rig.service.load()
    rig.service.set_size(14)                                                 # the file is there
    return rig, tmp_path / "config" / "haides" / "settings.json"


def by_hand(file, **lines) -> str:
    """An editor's save of the file with these lines; its text."""
    text = json.dumps({**json.loads(file.read_text(encoding="utf-8")), **lines}, indent=2)
    file.write_text(text, encoding="utf-8")
    return text


def test_a_line_written_by_hand_counts_from_the_next_change_on(tmp_path):
    """Beside the change itself, which is the later one of the two; so does a palette, with its colours."""
    # Catches: a cap written there and lost at the next press in the window, with no word; a palette's name over the
    # colours of another one.
    rig, file = running(tmp_path)
    by_hand(file, cap=3, size=11)
    rig.service.set_size(15)
    kept = json.loads(file.read_text(encoding="utf-8"))
    assert (kept["cap"], kept["size"], rig.service.get().cap) == (3, 15, 3)
    by_hand(file, palette="light")
    rig.service.set_zoom(110)
    now = rig.service.get()
    assert (now.palette, now.zoom, now.cap, rig.service.palette().kind) == ("light", 110, 3, "light")
    assert rig.hub.state()["settings"]["problems"] == [] and list(file.parent.glob("*.refused-*")) == []


@pytest.mark.parametrize("lines, cut, why", [
    ({"cap": 3}, True, "not JSON"), ({"cap": 0, "quiet_seconds": 9}, False, "cap"), ({"palette": "gone"}, False, "gone"),
], ids=["cut in the middle", "a value that is refused", "a palette that is not there"])
def test_a_file_that_cannot_be_used_is_kept_beside_the_new_one_and_said(tmp_path, lines, cut, why):
    """The change is made, and what the person wrote stands in a copy, as after a start that refuses the file."""
    # Catches: a person's lines written over because one of them is wrong.
    rig, file = running(tmp_path)
    text = by_hand(file, **lines)
    if cut:
        text = text[:-9]
        file.write_text(text, encoding="utf-8")
    rig.service.set_zoom(120)
    copy, = file.parent.glob("settings.json.refused-*")
    said, = [one["message"] for one in rig.hub.state()["settings"]["problems"]]
    assert copy.read_text(encoding="utf-8") == text and copy.name in said and why in said
    kept = json.loads(file.read_text(encoding="utf-8"))
    assert (kept["zoom"], kept["size"], kept["cap"], kept["palette"]) == (120, 14, None, "haides")


def test_a_file_that_was_taken_away_takes_no_setting_away(tmp_path):
    """The next change writes it again, whole."""
    # Catches: every setting back at its default because the file was moved for a moment.
    rig, file = running(tmp_path)
    file.unlink()
    rig.service.set_zoom(120)
    assert json.loads(file.read_text(encoding="utf-8"))["size"] == 14 and rig.service.get().size == 14


def test_no_change_is_made_where_the_person_s_file_cannot_be_kept(tmp_path, monkeypatch):
    """Refused in words, and the file is as they left it."""
    rig, file = running(tmp_path)
    text = by_hand(file, cap=0)

    def full():
        raise StoreError("no space left")
    monkeypatch.setattr(rig.store, "set_aside_settings", full)
    with pytest.raises(StoreError, match="the change is not saved.*no space left"):
        rig.service.set_zoom(120)
    assert file.read_text(encoding="utf-8") == text and rig.service.get().zoom == 100


def test_what_the_window_brought_in_is_used_by_hand_as_well(tmp_path):
    """A palette of `themes/`, by its name."""
    rig, file = running(tmp_path)
    rig.store.write_theme("made-up night", MADE_UP)
    by_hand(file, palette="made-up night")
    rig.service.set_size(16)
    assert rig.service.palette().ground == MADE_UP["ground"]
