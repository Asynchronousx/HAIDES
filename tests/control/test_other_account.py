"""the leading one and a session of another account: `read` asks the person first; do the commands that every
session may call show the same words unasked? Real wiring over real adapters, a made-up `claude` with two accounts."""
import asyncio

from ade.model.source import full_key
from ade.usecases.commands.table import Caller, Via
from tests.contract.test_two_accounts import A, HOME, TALK, WORK, Both

IDS = {"CLAUDE_CODE_SESSION_ID": TALK}


def test_what_the_lead_reads_of_another_account_unasked(tmp_path):
    async def body():
        async with Both(tmp_path) as app:
            await app.does("setting", name="control", value="on")
            await app.does("lead-on", session=full_key(HOME, A))
            lead, there = Caller(Via.CONTROL, TALK, "the lead", IDS), full_key(WORK, A)
            table, said = app.backend.table, {}
            for name, args in (("read", {"what": there}), ("logs", {"session": there}), ("subagents", {"session": there}),
                               ("file", {"session": there, "path": "work.txt"}), ("diff", {"session": there}),
                               ("artifacts", {"session": there}), ("select", {"session": there}), ("start", {"folder": str(app.repo),
                                "prompt": "x", "source": "work"}), ("stop", {"session": there}), ("restart", {"session": there})):
                said[name] = await table.call(name, args, lead)
            return said, app.backend.hub.state()["lead"], [(" ".join(run["argv"]), (run["env"]["CLAUDE_CONFIG_DIR"] or "")[-12:])
                                                          for run in app.claude.runs()] if hasattr(app.claude, "runs") else None
    said, lead, runs = asyncio.run(body())
    for name, answer in said.items():
        print(f"\n{name} of the other account's session → ok={answer['ok']} {str(answer.get('error') or answer.get('result'))[:230]}")
    assert not [name for name, answer in said.items() if answer["ok"] and name != "select"], said
    assert lead["needs"]["kind"] == "account"
    print("\nasked in the window:", lead and lead["needs"])
    acts = [one for one in runs or [] if one[0].split()[0] in ("stop", "respawn", "rm", "logs", "attach")]
    print("run in the other account's folder:", acts)
