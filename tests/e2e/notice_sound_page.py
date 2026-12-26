"""What the notice sound's browser checks share (`test_notice_sound`, `test_notice_sound_gate`, `test_pop_fidelity`):
the pops the page recorded, read through the harness (`window.__ade.noticeSounds`, null where the page has none); the
person's gesture, a real press on the terminal, after which the page counts as activated; the scene `notice_chord`'s
start; and, for the sound itself, the tap rendered in the page on an `OfflineAudioContext` by the page's own graph,
then measured here as the sound's figures were measured: sample peak, the share of energy from 2 kHz up (a Hann window
and a radix-2 FFT written out below, no array library), the audible length, the largest sample after its length,
and the knock's share of the first 40 ms. The expected figures are `tests/fixtures/pop_figures.json`'s, never the code's.

A count of pops is awaited with no record still `suspended` (the context settling); «no pop» is the records unchanged,
read after a line was drawn and a pause.
"""
from __future__ import annotations

import cmath                                                                 # the FFT's twiddles
import json                                                                  # the figures; values into page scripts
import math                                                                  # cos, log10
from pathlib import Path                                                     # the figures' file

from tests.e2e.notice_page import WATCH, attach                              # the frame stamps; a row attached by key
from tests.e2e.pair_rig import unfolded                                      # the manager, at 1440x900
from tests.e2e.test_notify_page import install                               # the stand-in, a reload
from tests.e2e.test_window import until                                      # a page condition

FIGURES = Path(__file__).resolve().parents[1] / "fixtures" / "pop_figures.json"  # the sound's measured figures
PLAYS = "(f => f ? f() : null)(window.__ade && window.__ade.noticeSounds)"   # the page's records, or null
ACTIVE = "navigator.userActivation.hasBeenActive"                            # a key or a press in this document
RENDER = """(async (rate, seconds) => {
  const { POP } = await import('./js/pop_recipe.js'); const { graph } = await import('./js/notice_sound.js');
  const render = async (shape) => { const ctx = new OfflineAudioContext(1, Math.round(seconds * rate), rate);
    graph(ctx, shape, 0); return Array.from((await ctx.startRendering()).getChannelData(0)); };
  return [await render(POP), await render({ ...POP, tones: [] })]; })"""  # whole; knock alone


async def gesture(person) -> None:
    """A real press on the terminal's cell (2, 2); back once the page counts as activated."""
    await person.click_cell(2, 2)                                            # pressed and released
    await until(person.page, ACTIVE)                                         # the browser's own record of it


async def pops(page) -> "list | None":
    """The pops the page recorded, `{state}` each, oldest first; None where the page has no such hook."""
    return await page.eval(PLAYS)                                            # plain values


async def pops_until(page, n: int, timeout: float = 10.0) -> list:
    """Wait until the page has recorded `n` pops or more (n ≥ 1), none of them still settling; them all (a check
    then compares them whole, so that one too many is said with every record)."""
    return await until(page, f"(p => p && p.length >= {n} && !p.some((x) => x.state === 'suspended') && p)"
                             f"({PLAYS})", timeout)                          # as recorded


async def chord_ready(person, calm: str) -> None:
    """The stand-in, the page reloaded, the manager unfolded at 1440x900, the row `calm` attached, the watcher on."""
    await install(person, "granted")                                         # no desktop notification ever made
    await unfolded(person)                                                   # the manager, the focus in the list
    await attach(person.page, calm)                                          # the calm row in the pane
    await person.page.eval(WATCH)                                            # the frame stamps from now


async def lines_with(page, keys: "list[str]", timeout: float = 10.0) -> list:
    """Wait until the notice draws a line of each of `keys`, in any order, others beside them; the keys drawn then."""
    return await until(page, f"(k => {json.dumps(keys)}.every((x) => k.includes(x)) && k)([...document."
                             f"querySelectorAll('#notice .notice-line')].map((l) => l.dataset.key))", timeout)


def together(stamps: list, keys: "list[str]") -> bool:
    """Whether the first watched frame that shows a line of any of `keys` shows lines of all of them."""
    for _t, now in stamps:                                                   # each change, in order
        drawn = {k for _n, k in now}                                         # the keys drawn in this frame
        if drawn & set(keys):                                                # the first with any of them
            return set(keys) <= drawn                                        # all of them at once, or not
    return False                                                             # never drawn


def figures() -> dict:
    """The sound's expected figures: the rate, the level played under the levelled tap, its measures."""
    return json.loads(FIGURES.read_text(encoding="utf-8"))                   # as written


async def rendered(page, rate: int, seconds: float) -> "tuple[list, list]":
    """The tap rendered in the page by its own graph, mono at `rate` for `seconds`: the whole, and its knock alone (the
    same graph with no tones)."""
    whole, knock = await page.eval(f"{RENDER}({rate}, {seconds})")  # the samples, as numbers
    return whole, knock                                                      # two lists


def peak_db(x: "list[float]") -> float:
    """Sample peak in dBFS."""
    return 20.0 * math.log10(max(max(abs(v) for v in x), 1e-12))             # the largest sample


def fft(values: "list[float]") -> "list[complex]":
    """The discrete Fourier transform of `values` (its length a power of two): an iterative radix-2 FFT."""
    n, a = len(values), [complex(v) for v in values]                         # the length; a working copy
    j = 0                                                                    # the bit-reversed index
    for i in range(1, n):                                                    # the bit-reversal permutation
        bit = n >> 1                                                         # the highest bit
        while j & bit:                                                       # carried down
            j ^= bit                                                         # cleared
            bit >>= 1                                                        # the next lower one
        j |= bit                                                             # set
        if i < j:                                                            # each pair once
            a[i], a[j] = a[j], a[i]                                          # swapped
    size = 2                                                                 # the butterflies' span
    while size <= n:                                                         # log2(n) passes
        half = size // 2                                                     # the span's half
        turns = [cmath.exp(-2j * math.pi * k / size) for k in range(half)]   # the twiddles of this pass
        for start in range(0, n, size):                                      # each block
            for k in range(half):                                            # each butterfly
                t = turns[k] * a[start + k + half]                           # the odd term, turned
                a[start + k + half] = a[start + k] - t                       # the difference
                a[start + k] = a[start + k] + t                              # the sum
        size *= 2                                                            # the next pass
    return a                                                                 # the spectrum


def share(x: "list[float]", lo: float, hi: float, rate: int) -> float:
    """The share of the signal's energy from `lo` up to `hi` Hz, over the bins above 20 Hz (a Hann window, the FFT at
    the next power of two)."""
    m = len(x)                                                               # the samples
    n = 1 << max(1, (m - 1).bit_length())                                    # the next power of two
    window = [0.5 - 0.5 * math.cos(2 * math.pi * i / (m - 1)) for i in range(m)]  # Hann
    spectrum = fft([v * w for v, w in zip(x, window)] + [0.0] * (n - m))     # zero-padded
    power = [(abs(spectrum[k]) ** 2, k * rate / n) for k in range(n // 2 + 1)]  # (power, frequency) per bin
    total = sum(p for p, f in power if f > 20)                               # the audible energy
    return sum(p for p, f in power if lo <= f < hi) / max(total, 1e-20)      # the band's share


def audible(x: "list[float]", rate: int) -> float:
    """Seconds until the last sample louder than 60 dB under the peak."""
    floor = max(abs(v) for v in x) * 10 ** (-60 / 20)                        # the floor
    last = max((i for i, v in enumerate(x) if abs(v) > floor), default=-1)   # the last sample above it
    return (last + 1) / rate                                                 # its end


def knock_db(knock: "list[float]", whole: "list[float]", rate: int) -> float:
    """The knock's energy against the whole sound's in the first 40 ms, in dB."""
    n = round(0.04 * rate)                                                   # the onset's samples
    part, all_ = (sum(v * v for v in s[:n]) for s in (knock, whole))         # the two energies
    return 10 * math.log10(max(part, 1e-20) / max(all_, 1e-20))              # their ratio
