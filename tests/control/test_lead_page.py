"""which sessions the page of `haides lead` names, against the list a person sees."""
import asyncio

from tests.control.test_wakes import ID, LEAD, OTHER, THIRD, case, leads


def test_the_page_names_the_sessions_of_the_list(tmp_path):
    async def body(rig):
        await leads(rig)
        rig.a.cli.entries.append({"id": "0000000e", "sessionId": "00000000-0000-4000-8000-00000000000e", "cwd": "/home/user/private",
                                  "kind": "background", "startedAt": 1, "state": "done", "status": "idle", "pid": 77, "name": "started elsewhere"})
        rig.a.cli.entries.append({"sessionId": "00000000-0000-4000-8000-00000000000f", "cwd": "/home/user/private", "kind": "interactive",
                                  "startedAt": 1, "status": "idle", "pid": 78, "name": "in another terminal"})
        await rig.b.sessions.poll_once()
        assert (await rig.person("rename", session=OTHER, label="the tester"))["ok"]
        assert (await rig.person("hide", session=THIRD))["ok"]
        await rig.b.sessions.poll_once()
        drawn = [(row["key"], row["name"]) for row in rig.b.hub.state()["rows"]]
        page = (await rig.session(LEAD, "lead"))["result"]["text"]
        named = [line.strip()[:110] for line in page.splitlines() if line.startswith("  ") and "·" in line and "«" in line]
        answers = {}
        for name in ("the tester", OTHER, THIRD, "0000000e"):
            said = await rig.session(LEAD, "tell", session=name, text="a task")
            answers[name] = str(said.get("error") or said.get("result"))[:150]
        return drawn, named, answers
    drawn, named, answers = case(tmp_path, body)
    print("\nthe person's list:", drawn, "\nthe leading one's page:", *named, "\ntell:", *(f"{k!r} → {v}" for k, v in answers.items()), sep="\n   ")
    assert [line.split(" ")[0] for line in named] == [key for key, _ in drawn if key != LEAD]
