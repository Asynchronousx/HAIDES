"""The checks of the third host's halves (`ade/adapters/windows/`).

`test_*.py` run on every system, with stand-ins that refuse what the real calls refuse. `real_*.py` ask the real system
and run on that host alone: no other host collects them, and `python -m tests.windows` runs them there.
"""
