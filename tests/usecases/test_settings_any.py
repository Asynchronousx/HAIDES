"""«Any, one at a time» counts only when a person pressed it in the window (`usecases/settings`, the mark of
`adapters/lead_file`): a line in `settings.json` never raises it, and every other value takes the mark away."""
import json                                                                  # the file as a hand writes it

import pytest                                                                # ways in

from ade.adapters.env import Env
from ade.adapters.lead_file import ANY_FILE, LeadFile
from ade.adapters.settings_store import SettingsStore, StoreError
from ade.usecases.settings import RAISED
from tests.contract.test_settings_store import environ
from tests.usecases.settings_rig import Settled


def begun(root) -> Settled:
    """A start of the app over the files of `root`."""
    env = Env(environ(root))
    rig = Settled(SettingsStore(env))
    rig.service.use_mark(LeadFile(env))
    rig.service.load()
    return rig


def by_hand(root, value: str) -> None:
    """The line in the file, as any program of the person's account can write it."""
    file = root / "config" / "haides" / "settings.json"
    file.write_text(json.dumps({**json.loads(file.read_text()), "control": value}))


def said(rig) -> bool:
    """Whether the window says that the line does not count."""
    return RAISED in [one["message"] for one in rig.settings["problems"]]


def mark(root) -> bool:
    return (root / "data" / "haides" / ANY_FILE).exists()


def test_a_press_is_kept_for_the_next_start_and_every_other_value_takes_it_away(tmp_path):
    begun(tmp_path).service.set_person_only("control", "any")
    again = begun(tmp_path)
    assert again.service.get().control == "any" and mark(tmp_path) and not said(again)
    again.service.set_zoom(110)                                              # another change leaves it
    assert again.service.get().control == "any" and mark(tmp_path)
    again.service.set_person_only("control", "on")
    assert not mark(tmp_path)
    by_hand(tmp_path, "any")                                                 # after it was lowered no line brings it back
    assert begun(tmp_path).service.get().control == "on"


@pytest.mark.parametrize("before", ["off", "on"])
@pytest.mark.parametrize("how", ["before the start", "while it runs"])
def test_a_line_in_the_file_never_raises_it(tmp_path, how, before):
    # Catches: any program of the person's account, a session's shell too, that lets every session lead.
    rig = begun(tmp_path)
    rig.service.set_person_only("control", before), rig.service.set_size(14)
    by_hand(tmp_path, "any")
    if how == "before the start":
        rig = begun(tmp_path)
    else:
        rig.service.set_zoom(110)                                            # any other change in the window
    assert rig.service.get().control == "on" and said(rig) and not mark(tmp_path)
    rig.service.set_zoom(120)
    assert rig.service.get().control == "on" and not said(rig)               # the file says it no more
    assert json.loads((tmp_path / "config" / "haides" / "settings.json").read_text())["control"] == "on"


def test_a_line_that_lowers_it_counts_and_takes_the_mark_away(tmp_path):
    rig = begun(tmp_path)
    rig.service.set_person_only("control", "any")
    by_hand(tmp_path, "off")
    rig.service.set_zoom(110)
    assert rig.service.get().control == "off" and not mark(tmp_path)


def test_a_press_that_cannot_be_saved_leaves_no_mark(tmp_path):
    # Catches: a mark with no press behind it, which a later line in the file would find.
    rig = begun(tmp_path)

    def full(_data):
        raise StoreError("no space left")
    rig.store.save_settings = full
    with pytest.raises(StoreError, match="no space left"):
        rig.service.set_person_only("control", "any")
    assert rig.service.get().control == "off" and not mark(tmp_path)


def test_a_mark_that_cannot_be_written_changes_nothing(tmp_path):
    rig = begun(tmp_path)

    class Full:
        pressed = staticmethod(lambda: False)

        @staticmethod
        def keep_press(_there):
            raise OSError("no space left")
    rig.service.use_mark(Full())
    with pytest.raises(StoreError, match="the change is not saved: no space left"):
        rig.service.set_person_only("control", "any")
    assert rig.service.get().control == "off"
