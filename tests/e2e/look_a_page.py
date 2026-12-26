"""What direction A's checks share (the frame, where the keys are, the icons, the empty pane): the manager with the
guide attached and the keys in the list, where the keys are and what is lit, an icon's name, the accent counted: on
the whole document (the top bar stands outside `#app`), each element and its `::before` and `::after`, the accent read
from the page (every palette works), an element counted only when the accent is its own (not its parent's), each by a
short name.
"""
from __future__ import annotations

from tests.e2e.pair_rig import unfolded                                      # the manager, a row clicked
from tests.e2e.test_window import until                                      # a page condition

GUIDE = "0000000d"                                                           # «write the api guide» (scene `whole`)
SHADOW = ("rgb(16, 184, 184) 2px 0px 0px 0px inset, "                        # the selected row's marker in `haides`'
          "color(srgb 0.0627451 0.721569 0.721569 / 0.6) 3px 0px 4px -1px inset")  # accent, then its aura (K0's reading)
TO_LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)"  # the list takes the keys
TO_TERM = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'terminal'})), 1)"  # the pane takes them
IN = "(s => !!document.activeElement && !!document.activeElement.closest(s))"  # the keys inside a region
LIT = """(() => { const tabs = getComputedStyle(document.getElementById('tabs')), row = document.querySelector('#sessions .row.selected');
  return {keys: document.getElementById('app').dataset.keys || null, line: tabs.borderBottomColor,
    row: row ? getComputedStyle(row).boxShadow : null}; })()"""             # where the keys are, what is lit
ICON = """((sel) => { const e = document.querySelector(sel); if (!e) return null; const s = e.querySelector('svg');
  return s ? (s.dataset.icon || 'unnamed') : 'text:' + e.textContent.trim(); })"""  # the drawing in an element
ACCENT = r"""(() => { const probe = document.createElement('i'); probe.style.color = 'var(--accent)';
  document.body.append(probe); const A = getComputedStyle(probe).color; probe.remove();
  const rgb = A.slice(A.indexOf('(') + 1, A.indexOf(')'));
  const NAMES = [['#topbar .mark-lit', 'bar-mark'], ['.card-mark-box .mark-lit', 'card-mark'], ['.mark-lit', 'mark'],
    ['#sessions .row.selected', 'row-marker'], ['.open-row', 'open-row-marker'], ['#tabs', 'tabs-line'],
    ['#shell', 'shell-line'], ['.other-box', 'folder-box-line'], ['.prompt-box', 'prompt-box-line'],
    ['.rename-field', 'rename-line'], ['.diff-head', 'diff-head-line'], ['#sessions .row .dot', 'row-dot'],
    ['#sessions .row .pin-mark', 'pin-mark'], ['#sessions .row .lead-mark', 'lead-mark'], ['.notice-line .dot', 'notice-dot'], ['#panel .dot', 'legend-dot'], ['#strip .strip-row .mark', 'strip-list-mark'],
    ['#strip .mark', 'strip-mark'], ['.pane-card-title', 'spinner'], ['#files .branch-icon', 'branch-icon'],
    ['#files .folder-icon', 'folder-icon'], ['.bar-divider .grip', 'divider-grip'],
    ['.bar-divider', 'divider-line'], ['.handle-line', 'handle-line'], ['#filepane', 'file-edge'],
    ['.shell-grip', 'shell-grip'], ['.switcher', 'switcher-line'], ['.switcher .dot', 'row-dot'],
    ['.tab', 'word:tab'], ['.tab .cli-sign svg', 'tab-sign'], ['.section-head .label', 'word:section'], ['#files .branch > span', 'word:branch'],
    ['#strip .entry', 'word:subagent'], ['#keymenu .key', 'word:key']];
  const name = (e) => { const ctl = e.closest('.ctl'), hit = NAMES.find(([sel]) => e.matches(sel));
    if (ctl && !e.matches('.ctl, .mark-lit')) return 'control:' + ctl.getAttribute('aria-label');  // a control's glyph
    return hit ? hit[1] : e.tagName.toLowerCase() + '.' + [...e.classList].join('.'); };
  const LINES = [['borderTopColor', 'borderTopStyle', 'borderTopWidth'], ['borderBottomColor', 'borderBottomStyle',
    'borderBottomWidth'], ['borderLeftColor', 'borderLeftStyle', 'borderLeftWidth'], ['borderRightColor',
    'borderRightStyle', 'borderRightWidth']];
  const own = (s, up) => { const has = (v) => !!v && v.includes(rgb); const differ = (k) => has(s[k]) && (!up || s[k] !== up[k]);
    return differ('color') || differ('fill') || differ('stroke') || has(s.backgroundColor) || has(s.boxShadow)
      || LINES.some(([c, st, w]) => has(s[c]) && s[st] !== 'none' && parseFloat(s[w]) > 0); };
  const out = [];
  for (const e of document.querySelectorAll('body *')) { if (!e.getClientRects().length) continue;
    if (e.matches('.ctl') && [...e.children].some((c) => c.matches('.icon'))) continue;  // counted by its drawing
    const s = getComputedStyle(e), up = e.parentElement ? getComputedStyle(e.parentElement) : null;
    if (own(s, up)) out.push(name(e));
    for (const pseudo of ['::before', '::after']) { const p = getComputedStyle(e, pseudo);
      if (p.content === 'none' || p.content === 'normal') continue; if (own(p, s)) out.push(name(e)); } }
  return out; })()"""                                                        # every element and pseudo-element lit
                                                                             # by the accent, by a short name


async def guide_in_list(person) -> None:
    """1440×900, the manager, the guide attached and drawn, its strip drawn, the keys in the list."""
    page = person.page                                                       # page 1
    await unfolded(person, GUIDE)                                            # the guide clicked
    await until(page, f"(t => t.kind === 'attach' && t.alive && t.session === {GUIDE!r} && !t.card)"
                      "(window.__ade.state().terminal)", 20)                 # attached
    await until(page, "!!document.querySelector('#strip .entry:not([hidden])')", 15)  # the strip drawn
    await page.eval(TO_LIST)                                                 # the keys in the list
    await until(page, f"{IN}('#sessions')")                                  # there


async def icon(page, selector: str):
    """The name of the drawing in the first element matching `selector` (`text:…` when it holds none)."""
    return await page.eval(f"{ICON}({selector!r})")                          # plain value
