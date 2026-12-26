"""What a screen reader is given of the page: the browser's own accessibility tree, asked for one element at a time
(`Accessibility.getPartialAXTree`), and the place in a list, which the protocol does not carry (read where the page
writes it). No reader runs and none is started: which words one makes of a role, a name and a state is its own affair,
and is not checked here.
"""
from __future__ import annotations

import json                                                                  # a selector into a page expression

WHEN = ("selected", "disabled", "modal", "focused", "invalid")                # told when they hold
EITHER = ("expanded", "checked", "pressed")                                  # told on and off: both mean something
PLACE = """function () { const n = this.getAttribute('aria-posinset');
  return n && `${n} of ${this.getAttribute('aria-setsize')}`; }"""           # as a reader counts it
WRITES = """(() => { window.__told = []; const own = (n) => n === 'role' || n.startsWith('aria-');
  new MutationObserver((all) => { for (const m of all) if (own(m.attributeName)) window.__told.push([m.attributeName,
    m.target.className]); }).observe(document.body, {subtree: true, attributes: true}); return 1; })()"""  # each write
WRITTEN = "window.__told.splice(0)"                                          # those since the last read


async def heard(page, selector: str) -> "list[dict]":
    """Each element of `selector`, in the page's order, as the tree gives it: its `role` (None for one that the tree
    leaves out), its `name`, `more` (read after the name), its `value`, its `place` in its list, its `level`, `on` (the
    id of the entry its keys are on), each of `WHEN` that holds, each of `EITHER` it has. What is empty is left out."""
    return await given(page, f"[...document.querySelectorAll({json.dumps(selector)})]")  # as they stand


async def given(page, elements: str) -> "list[dict]":
    """As `heard`, for the elements that the page's own expression `elements` gives as an array."""
    found = (await page.send("Runtime.evaluate", {"expression": elements}))["result"]["objectId"]  # held there
    held = await page.send("Runtime.getProperties", {"objectId": found, "ownProperties": True})  # one property each
    return [await _node(page, i["value"]["objectId"]) for i in held["result"] if i["name"].isdigit()]  # in order


async def _node(page, item: str) -> dict:
    """One element, by the browser's name for it, as the tree gives it."""
    alone = {"objectId": item, "fetchRelatives": False}                      # it, not what is around it
    node = (await page.send("Accessibility.getPartialAXTree", alone))["nodes"][0]  # the element's
    ask = {"objectId": item, "functionDeclaration": PLACE, "returnByValue": True}  # where the page writes it
    place = (await page.send("Runtime.callFunctionOn", ask))["result"].get("value")  # `3 of 12`, or null
    has = {p["name"]: p["value"] for p in node.get("properties", [])}        # its states, by name
    on = (has.get("activedescendant", {}).get("relatedNodes") or [{}])[0].get("idref")  # the entry named, if any
    said = {"name": _word(node, "name"), "more": _word(node, "description"), "value": _word(node, "value"),
            "place": place, "on": on, "level": has.get("level", {}).get("value")}  # its words, where it stands
    said = {k: v for k, v in said.items() if v not in (None, "")}            # nothing empty
    states = {s: str(has[s].get("value")).lower() == "true" for s in (*WHEN, *EITHER) if s in has}  # of itself
    said.update({s: held for s, held in states.items() if held or s in EITHER})  # those that say something
    return {"role": None if node.get("ignored") else node["role"]["value"], **said}  # left out, or what it is


def _word(node: dict, field: str) -> str:
    """A word of a node, "" when it has none."""
    return (node.get(field) or {}).get("value", "")                          # as the browser computes it


async def pointed(page, selector: str) -> "str | None":
    """The name of the entry that the element `selector` says its keys are on; None when it names none."""
    entry = (await heard(page, selector))[0].get("on")                       # by id
    return (await heard(page, f"#{entry}"))[0].get("name") if entry else None  # as it says itself
