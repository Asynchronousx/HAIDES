"""`settings.json` kept as a link into another folder, one repository for the settings of all programs say: it stays a
link, and the file it leads to is the one that is written."""
import json                                                                  # what the file holds

import pytest                                                                # a refusal

from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.settings_store import SettingsStore, StoreError            # under test
from tests.contract.test_settings_store import environ                       # its folders


def linked(tmp_path, kept):
    """The store, and the app's file as a link to `kept`."""
    link = tmp_path / "config" / "haides" / "settings.json"
    link.parent.mkdir(parents=True)
    link.symlink_to(kept)
    return SettingsStore(Env(environ(tmp_path))), link


def test_the_file_behind_the_link_is_written(tmp_path):
    """And read again from there; so is one that is not there yet."""
    # Catches: a plain file in the link's place, and the person's own one with yesterday's settings for good.
    kept = tmp_path / "dotfiles" / "settings.json"
    kept.parent.mkdir()
    store, link = linked(tmp_path, kept)
    for size in (13, 15):                                                    # a new file, then over it
        store.save_settings({"size": size})
        assert link.is_symlink() and not kept.is_symlink()
        assert json.loads(kept.read_text(encoding="utf-8")) == {"size": size} == store.load_settings()
    assert [one.name for one in (*link.parent.iterdir(), *kept.parent.iterdir())] == ["settings.json"] * 2  # no other


def test_a_link_to_a_disk_that_is_not_there_is_left_alone(tmp_path):
    """Refused, with both names."""
    # Catches: the link gone for a file that nobody looks for once the disk is back.
    store, link = linked(tmp_path, tmp_path / "away" / "settings.json")
    with pytest.raises(StoreError, match="settings.json: a link to .*away.*, whose folder is not there"):
        store.save_settings({"size": 15})
    assert link.is_symlink() and not (tmp_path / "away").exists()
