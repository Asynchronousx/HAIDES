"""The public build's own reader of the record (0.1.0), kept whole in `tests/fixtures/release-0.1.0` and run as it was
published, over this build's `Entry` and `Record`: what going back to it does to the folder.
"""
import importlib.util                                                        # a module, by its path
from pathlib import Path                                                     # where it is kept

from ade.model import row, session                                           # the row's words, now and then

RELEASE = Path(__file__).parents[1] / "fixtures" / "release-0.1.0" / "record_store.py"  # an exact copy, never edited


def record_store(monkeypatch):
    """Its module, loaded for one test. It looks for an entry's kinds in `model.session`, where they were: they are
    there again as long as the test runs."""
    monkeypatch.setattr(session, "KINDS", row.KINDS, raising=False)          # the one name that moved since
    spec = importlib.util.spec_from_file_location("record_store_0_1_0", RELEASE)  # its own code, whole
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)                                          # as it was published
    return module
