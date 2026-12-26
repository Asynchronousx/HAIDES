"""The person's commands («Person only»): `setting` hands the text to `SettingsService.set_person_only` (stood
in for here); like `delete` in the person's terminal and in a session, it is refused at the control endpoint by the
table, before any handler runs, so that a caller can neither delete nor loosen a setting that bounds it.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # a setting as kept

from ade.model.settings import SettingError, Settings                        # a refusal; the defaults
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the two ways in
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

CALLER = Caller(Via.CONTROL, "00000000-0000-4000-8000-00000000000a", "made-up caller")  # a calling session


class PersonOnly:
    """Stands in for the settings' `set_person_only`: records each call and keeps the value as they read `"3"` for the cap,
    or refuses as the model refuses."""

    def __init__(self, rig: Rig):
        """Nothing set yet; the rig's settings answer from here on."""
        self.calls: list[tuple[str, object]] = []                            # (name, value) as the handler passed them
        self.held = Settings()                                               # the defaults
        rig.settings.set_person_only, rig.settings.get = self.set_person_only, lambda: self.held  # in place of the settings'

    def set_person_only(self, name: str, value: object) -> None:
        """`cap` "3" is kept as 3; "-1" is refused as the model refuses a cap below 1."""
        self.calls.append((name, value))                                     # what came in, unchanged
        if value == "-1":                                                    # below its floor
            raise SettingError(name, "must be at least 1, not -1")           # the model's kind of refusal
        self.held = replace(self.held, **{name: int(value) if name == "cap" else value})  # kept


def test_setting_hands_the_text_to_the_settings_and_answers_what_is_kept(tmp_path):
    # Catches: a value changed on its way (the settings read the text by the setting's type), a refusal answered as success,
    # or an answer that is not the value now kept.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # the backend
        person = PersonOnly(rig)                                             # the settings' part, stood in for
        assert await rig.table.call("setting", {"name": "cap", "value": "3"}, PAGE_CALLER) == {
            "ok": True, "result": {"name": "cap", "value": 3}}               # as kept
        assert await rig.table.call("setting", {"name": "cap", "value": "-1"}, PAGE_CALLER) == {
            "ok": False, "error": "cap: must be at least 1, not -1"}         # the refusal's own words
        assert person.calls == [("cap", "3"), ("cap", "-1")]                 # the text, unchanged, each once
        assert person.held.cap == 3                                          # the refused value changed nothing
    asyncio.run(body())


def test_setting_is_read_by_its_type_kept_and_answered(tmp_path):
    # Catches: the two halves not meeting (the command's handler, the settings' `set_person_only`): a text left as text, a value
    # answered but not kept, a refused value answered as kept.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # the real settings
        answer = await rig.table.call("setting", {"name": "cap", "value": "2"}, PAGE_CALLER)
        assert answer == {"ok": True, "result": {"name": "cap", "value": 2}}  # the text read as a whole number
        assert rig.settings.get().cap == 2                          # and kept
        refused = await rig.table.call("setting", {"name": "cap", "value": "soon"}, PAGE_CALLER)
        assert refused["ok"] is False and rig.settings.get().cap == 2  # no number: said, nothing changed
    asyncio.run(body())


def test_both_are_refused_at_the_control_endpoint_before_any_handler(tmp_path):
    # Catches: a caller deleting a session, or changing the cap or the quiet period, through the control endpoint.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # the backend
        await rig.sessions.poll_once()                                       # listed
        person = PersonOnly(rig)                                             # would record a call
        for name, args in (("delete", {"session": "0000000a"}), ("setting", {"name": "quiet_seconds", "value": "0"}),
                           ("setting", {"name": "cap", "value": ""})):
            assert await rig.table.call(name, args, CALLER) == {
                "ok": False, "error": f"{name}: only the person does this, in HAIDES's window: tell them what you need, and why"}, args
        assert person.calls == [] and [one.key for one in rig.sessions.rows()] == ["0000000a"]  # nothing ran
        assert rig.hub.state()["driving"]["outside"] is None                 # no notice: nothing reached a handler
    asyncio.run(body())
