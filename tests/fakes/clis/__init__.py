"""Scenes about the coding CLIs the app runs over, given to the fake app by their dotted names beside the scene that gives
the rows (`python -m tests.fakes.app --scene bring --scene tests.fakes.clis.two_sources`).

They stand apart from `tests/fakes/scenes/`, whose states are frozen with Claude Code alone and are captured one after
the other in one process: each of these changes what a source declares, or which sources are built, for the whole
process, so it runs in the fake app's own and nowhere else.
"""
