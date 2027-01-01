"""The published state of every scene of the fake app, as one JSON value: what the frozen-state check compares, and
what writes it.

    .venv/bin/python -m tests.usecases.frozen_rig        # write tests/fixtures/frozen-states.json again

A scene is prepared, started and read in process (no server, no `claude`): the state once started, then with each of
its first rows selected, each read when it has stopped changing. In the file, `values` holds every distinct part once
(a row, a panel, a section) under its digest, and `scenes` the parts of each scene's first state, then what each later
step changed of it (null: a part gone), so that a difference names the scene, the step and the part. It is written
again only in a change that means to change what a person sees.
"""
from __future__ import annotations

import asyncio                                                               # the use cases are async
import hashlib                                                               # a part's name
import json                                                                  # the state as pushed
import pkgutil                                                               # the scenes, as the folder lists them
import sys                                                                   # the scenes' modules
import tempfile                                                              # each scene's folder
from pathlib import Path                                                     # folders
from types import SimpleNamespace                                            # a clock that stands still

from ade import launcher                                                     # the real composition
from ade.model.view import select                                            # the shared selection
from ade.usecases import wake                                                # a scene shortens a wait of it
from tests.fakes import scenes                                               # the package of scenes
from tests.fakes.app import FIXTURE_HOME, fake_adapters, load_scene          # the fake app's adapters

FROZEN = Path(__file__).resolve().parents[1] / "fixtures" / "frozen-states.json"  # committed
NEEDS = {"bar_pass_one_tree": ("worktrees",), "worktree_fails": ("worktrees",)}  # scenes that change another's fakes
NO_STATE = {"parent"}                                                        # it only reads this process's own standard
                                                                             # input, for the desktop window's link
ROWS_READ = 3                                                                # the rows selected in turn, from the top
SAME, TURNS = 3, 200                                                         # reads alike before a state counts; at most
STILL = SimpleNamespace(time=lambda: 1_800_000_000.0, monotonic=lambda: 1_000.0)  # the fake clock's two readings
BUILD, START, STOP = launcher.build, launcher.start, launcher.stop           # as shipped: two scenes replace them


def scene_names() -> list[str]:
    """Every scene of the folder that has a state of its own, by name."""
    return sorted({m.name for m in pkgutil.iter_modules(scenes.__path__)} - NO_STATE)  # a new one joins by itself


def _prepare(name: str, adapters, root: Path) -> None:
    """The scene's fakes, its module's own clock standing still: some scenes write «an hour ago» from the real one."""
    prepare = load_scene(name)                                               # its one function
    module = sys.modules[prepare.__module__]                                 # where it reads `time`
    if hasattr(module, "time"):                                              # one of those
        module.time = STILL                                                  # until `published` gives it back
    prepare(adapters, root)                                                  # in place


async def _settled(backend) -> dict:
    """The state once it has read alike `SAME` times running, the list polled between two reads (the counts of a
    row join at the poll after its transcript was read in a worker thread)."""
    last, alike = None, 0                                                    # nothing read yet
    for _ in range(TURNS):                                                   # bounded
        await backend.sessions.poll_once()                                   # the follow rule, the counts
        await asyncio.sleep(0.005)                                           # a worker thread's turn
        state = json.dumps(backend.hub.state(), sort_keys=True)              # as pushed
        alike = alike + 1 if state == last else 0                            # once more alike, or from the start
        last = state                                                         # to compare the next with
        if alike == SAME:                                                    # it stands
            return json.loads(state)                                         # plain JSON
    raise AssertionError("the state never stood still")                      # a failure, not a hang


async def _states(backend) -> dict[str, dict]:
    """The state once started, then with each of the first rows selected: step → state."""
    await START(backend)                                                     # settings, the first read
    try:
        out = {"start": await _settled(backend)}                             # nothing selected
        for key in [row.key for row in backend.sessions.rows()][:ROWS_READ]:  # from the top
            backend.hub.apply(lambda view, key=key: select(view, key))       # as an arrow does
            out[f"select {key}"] = await _settled(backend)                   # its panels read
        return out                                                           # every step
    finally:
        await STOP(backend)                                                  # the poll ends


def published(name: str) -> dict[str, dict]:
    """Every state of the scene `name`, its own temporary folder written `<root>`."""
    chain = (*NEEDS.get(name, ()), name)                                     # the scene it stands on first
    clocks = {m: m.time for m in (sys.modules[load_scene(s).__module__] for s in chain) if hasattr(m, "time")}  # real
    shipped = {module: dict(vars(module)) for module in (launcher, wake)}    # what a scene may replace
    with tempfile.TemporaryDirectory(prefix="ade-frozen-") as folder:        # outside the repository
        root = Path(folder)                                                  # the scene's folder
        try:
            launcher.LAYER_PACKAGE = None                                    # no optional layer, as the fake app
            adapters = fake_adapters(root, home=FIXTURE_HOME)                # the fake app's defaults
            for scene in chain:                                              # in order
                _prepare(scene, adapters, root)                              # its fakes
            states = asyncio.run(_states(BUILD(adapters)))                   # the real wiring
        finally:
            for module, held in shipped.items():                             # each of the two
                vars(module).update(held)                                    # given back
            for module, clock in clocks.items():                             # each scene that reads the time
                module.time = clock                                          # the real one again
        return json.loads(json.dumps(states).replace(str(root), "<root>"))   # the same on every machine


def parts(state: dict) -> dict[str, object]:
    """A state cut in its named parts: each row by its place, each panel, every other section whole."""
    out: dict[str, object] = {}                                              # part → value
    for name, value in state.items():                                        # each section
        if name == "rows":                                                   # the list
            out |= {f"rows.{n}": row for n, row in enumerate(value)}         # row by row, in order
        elif name == "panels":                                               # the panels
            out |= {f"panels.{panel}": held for panel, held in value.items()}  # one by one
        else:                                                                # the view, the settings, the pane, …
            out[name] = value                                                # whole
    return out                                                               # nothing left out


def digest(value: object) -> str:
    """A part's name in the file: the start of its content's sum."""
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:12]  # enough to tell them apart


def frozen(names: "list[str]") -> dict:
    """The whole file's value for the scenes `names`."""
    values, by_scene = {}, {}                                                # digest → part; scene → step → its changes
    for name in names:                                                       # each scene
        before, by_scene[name] = {}, {}                                      # nothing before the first step
        for step, state in published(name).items():                          # in order
            cut = {part: digest(value) for part, value in parts(state).items()}  # what it is made of
            values |= {cut[part]: value for part, value in parts(state).items()}  # each distinct one once
            changed = {part: held for part, held in cut.items() if before.get(part) != held}  # new, or another value
            by_scene[name][step] = changed | {part: None for part in before if part not in cut}  # and what went
            before = cut                                                     # the next step's ground
    return {"scenes": by_scene, "values": values}                            # as committed


def kept(name: str, file: dict) -> "dict[str, dict[str, object]]":
    """The frozen states of the scene `name` read back from the file's value: step → part → value."""
    out, held = {}, {}                                                       # the steps; the parts so far
    for step, changed in file["scenes"][name].items():                       # in order
        held = {part: d for part, d in {**held, **changed}.items() if d is not None}  # what it changed, over the rest
        out[step] = {part: file["values"][d] for part, d in held.items()}    # whole
    return out                                                               # as `parts` cuts a state


def main() -> None:
    """Write the file from the tree as it is, one value a line."""
    now = frozen(scene_names())                                              # every scene
    lines = [",\n".join(f"{json.dumps(k)}: {json.dumps(v, sort_keys=half == 'values', ensure_ascii=False)}"
                        for k, v in sorted(now[half].items())) for half in ("scenes", "values")]  # steps in order
    FROZEN.write_text('{"scenes": {\n%s\n},\n"values": {\n%s\n}}\n' % tuple(lines), encoding="utf-8")  # both halves
    print(f"froze {len(now['scenes'])} scenes, {len(now['values'])} parts into {FROZEN.name}")  # how many


if __name__ == "__main__":                                                   # run as a module
    main()                                                                   # writes the file
