"""A damaged or refused settings file is said on the page: the pushed
`settings` part carries `problems`, one `Problem` per part `load` could not use (the settings, the palette, the key
map), each with its raw text; they last until a change writes the settings whole again (the key map's stays: the app
never writes `keys.json`). A clean start pushes none.
"""
from tests.usecases.settings_rig import DamagedStore, Settled                # the service over the fakes


def test_each_part_that_could_not_be_used_is_pushed_with_its_raw_text():
    # Catches: a damaged file that only the log knows of (the person sees defaults and cannot tell why).
    store = DamagedStore(keys=True)                                          # keys.json is not JSON
    store.settings = {"size": 99}                                            # a refused value
    rig = Settled(store)
    rig.service.load()                                                       # a start
    assert rig.settings["problems"] == [
        {"kind": "settings", "message": "settings.json: 1 setting was left out, every other one is as you set it: size: "
                                        "must be from 9 to 24, not 99. A change keeps the file as found beside it, as "
                                        "settings.json.refused-<time>", "raw": '{"size": 99}'},  # the file as read
        {"kind": "settings", "message": "keys.json cannot be read, the default key map applies: "
                                        "/made-up/config/ade/keys.json: not a JSON object",
         "raw": "/made-up/config/ade/keys.json: not a JSON object"}]         # the store's words


def test_a_palette_that_cannot_be_used_is_said():
    # Catches: a kept palette that is gone, drawn as the default palette in silence.
    store = DamagedStore()                                                   # nothing damaged but the palette
    store.settings = {"palette": "made-up-gone"}                             # no such palette
    rig = Settled(store)
    rig.service.load()                                                       # a start
    said = rig.settings["problems"]                                          # as pushed
    assert len(said) == 1 and said[0]["message"].startswith("the palette «made-up-gone» cannot be used")


def test_a_change_that_writes_the_settings_whole_ends_their_problems_not_the_key_maps():
    # Catches: a problem drawn on forever after the person fixed it, or a key map's problem dropped while the
    # damaged file is still there.
    rig = Settled(DamagedStore(settings=True, keys=True))                    # both files damaged
    rig.service.load()                                                       # a start
    assert len(rig.settings["problems"]) == 2                                # both said
    rig.service.set_size(14)                                                 # settings.json written whole
    assert [p["message"].split(" ")[0] for p in rig.settings["problems"]] == ["keys.json"]  # the map's stays


def test_a_clean_start_pushes_no_problem():
    # Catches: a page that says a problem where there is none.
    rig = Settled()                                                          # nothing stored
    rig.service.load()                                                       # a first start
    assert rig.settings["problems"] == []                                    # nothing to say
