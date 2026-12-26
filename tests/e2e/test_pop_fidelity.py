"""The notice's sound is the measured one: the one tap of every notice, rendered in headless Chrome by the page's own
graph (`js/notice_sound`'s `graph` over `js/pop_recipe`'s data) on an `OfflineAudioContext`, mono at the figures' rate,
for its length and half a second more; the same graph with no tones gives its knock alone. Measured here as the sound's
figures were: the sample peak equals the measured peak plus the level the app plays it at; the share of energy from
2 kHz up, the audible length and the knock's share of the first 40 ms equal the figures; after its length the form is
silent. The figures are `tests/fixtures/pop_figures.json`'s. No sound is played.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pop_fidelity.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.notice_sound_page import audible, figures, knock_db, peak_db, rendered, share  # the measures
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome, the page

pytestmark = pytest.mark.browser                                             # collected only with --e2e


async def measured(person, _app) -> dict:
    """Render the tap in the page, measure it here; the measures beside the figures."""
    fig = figures()                                                          # the expected figures
    rate, want = fig["sample_rate_hz"], fig["measures"]                      # the rate; the tap's figures
    whole, knock = await rendered(person.page, rate, want["dur"] + 0.5)      # the samples
    n = round(want["dur"] * rate)                                            # the tap's own samples
    head = whole[:n]                                                         # up to its length
    return {"want": want, "trim": fig["level"]["in_app_default_trim_db"], "samples": len(whole),
            "peak": peak_db(head), "above_2k": share(head, 2000, 24000, rate), "audible": audible(head, rate),
            "after": max(abs(v) for v in whole[n:]), "knock_db": knock_db(knock, whole, rate)}  # measured


def judged(seen: dict) -> None:
    """Every measure against its figure, with the tolerances of the figures' rounding."""
    want, trim = seen["want"], seen["trim"]                                  # the figures; the level played
    # Catches: the tap played at the levelled loudness instead of under it (the trim left out), or another gain.
    assert abs(seen["peak"] - (want["peak"] + trim)) <= 0.1, seen
    # Catches: the muffling low-pass left out (a brighter, harsher tap), or a partial or filter of another value.
    assert abs(seen["above_2k"] - want["above_2k"]) <= 1e-5, seen
    # Catches: a ring of another length (a decay or a fade not as measured).
    assert abs(seen["audible"] - want["audible"]) <= 0.005, seen
    # Catches: a tone that rings on past the tap's length (a stop or a fade missing).
    assert seen["after"] <= 1e-6, seen
    # Catches: the knock left out or changed (the noise bursts missing: the tap loses its wooden character).
    assert abs(seen["knock_db"] - want["knock_db"]) <= 0.2, seen


def test_the_tap_of_every_notice_is_the_measured_one(tmp_path, request):
    """One tap, as measured, whatever the notice says."""
    seen = run_pair(tmp_path, request, ("whole",), measured)                 # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    judged(seen)                                                             # against the figures
