"""What the browser checks read of the box under the person icon (`js/account_box`), and how they press in it: shared by
`test_accounts_menu.py` and `test_account_form.py`. One account's own menu, as it always was: `test_account_menu.py`."""
import json                                                                  # a selector, a text, for the page

from tests.e2e.test_window import until                                      # a page condition

ICON = "#topbar .tb-account"                                                 # the person icon
BOX = """(() => { const b = document.getElementById('tb-menu'), css = (e) => getComputedStyle(e);
  const role = (name) => { const d = document.createElement('div'); d.style.color = `var(--${name})`;
    document.body.append(d); const v = css(d).color; d.remove(); return v; };
  if (!b || b.hidden) return null;
  const at = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); };
  const flat = [...b.children].flatMap((e) => (e.matches('.tb-menu-foot') ? [...e.children] : [e]));
  const all = flat.filter((e) => e.getClientRects().length), dim = role('dim');
  const kind = (e) => (e.matches('.tb-menu-row') ? (e.matches('.still') ? 'cli' : 'row')
    : (e.className.match(/tb-menu-(\\w+)/) || [, e.className])[1]), active = document.activeElement;
  const words = (e) => { if (e.matches('.tb-menu-main')) return e.querySelector('.tb-menu-words').textContent;
    if (e.matches('.tb-menu-part')) return e.textContent || 'dots';
    if (e.matches('.tb-menu-row')) return [...e.querySelectorAll('.tb-menu-words, .tb-menu-end, .tb-menu-part')]
      .map((x) => x.textContent || '…').filter(Boolean).join(' | ');
    const own = e.querySelector('.tb-menu-words'), end = e.querySelector('.tb-menu-end');
    const field = e.querySelector('input'), picks = [...e.querySelectorAll('.choice-btn')];
    return field ? `[${field.value}]` : picks.length ? picks.map((p) => (p.matches('.chosen') ? '*' : '') + p.textContent)
      .join(', ') : [own ? own.textContent : end ? e.firstChild.textContent : e.textContent, ...(end ? [end.textContent] : [])].join(' | '); };
  const pointed = document.getElementById(active.getAttribute('aria-activedescendant') || 'none');
  return { lines: all.map((e) => `${kind(e)} ${words(e)}`.trim()), role: b.getAttribute('role'), name: b.ariaLabel,
    ticked: all.filter((e) => e.querySelector('.tick')).map(words),
    signs: all.filter((e) => e.matches('.account, .tb-menu-row')).map((e) => { const s = e.querySelector('.cli-sign');
      return s && (s.querySelector('svg') ? 'line' : s.textContent); }),
    dim: all.filter((e) => ['line', 'row'].includes(kind(e)) && css(e).color === dim).map(words),
    hint: b.querySelector('.tb-menu-hint')?.textContent, lit: [...b.querySelectorAll('.lit')].map((e) => (e.matches('input') ? 'field' : words(e))),
    raised: all.filter((e) => css(e).backgroundColor === role('raised')).map(words),
    chosen: b.querySelectorAll('.account [aria-checked]').length, box: at(b), focus: b.contains(active),
    pointed: pointed ? pointed.ariaLabel || words(pointed) : null, icon: at(document.querySelector('#topbar .tb-account')),
    accents: [b, ...b.querySelectorAll('*')].filter((e) => css(e).borderTopWidth !== '0px'
      && css(e).borderTopColor === role('accent')).map((e) => e.textContent || 'field'),
    keys: [...document.querySelectorAll('#keymenu .key-word')].map((e) => e.textContent).join(' • ') }; })()"""
SPOT = """((sel, text) => { const e = [...document.querySelectorAll(sel)].find((x) => x.getClientRects().length
  && (text === null || x.textContent.includes(text))); if (!e) return null; const r = e.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })"""                 # the middle of a shown element
DOTS = """((text) => { const l = [...document.querySelectorAll('#tb-menu .tb-menu-row:not(.still)')].find((e) =>
  e.querySelector('.tb-menu-main').textContent.includes(text)); if (!l) return null;
  const r = l.lastElementChild.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })"""
RECORD = """(() => { window.__sent = []; const f = window.fetch;
  window.fetch = (url, opts) => { const b = JSON.parse((opts && opts.body) || 'null');
    if (b && b.name) window.__sent.push([b.name, b.args]); return f(url, opts); }; return 1; })()"""  # every command
SENT = "window.__sent.splice(0).filter(([name]) => name.startsWith('account'))"  # the accounts' own, since the last look
DOT = """(() => { const c = document.querySelector('#topbar .tb-account');
  return [c.querySelector('.tb-dot').getClientRects().length > 0, c.ariaDescription]; })()"""  # drawn, and in words
PLACE = """(a => !a || a === document.body ? 'page' : a.closest('#tb-menu') ? 'box' : a.closest('#sessions') ? 'list'
  : a.closest('#term') ? 'terminal' : a.tagName)(document.activeElement)"""  # where the keys go


async def press(person, selector: str, text: "str | None" = None) -> None:
    """A real press at the middle of the first shown element `selector` that holds `text`; the pointer stays there."""
    at = await until(person.page, f"{SPOT}({json.dumps(selector)}, {json.dumps(text)})", 10.0)  # drawn
    await (await person.front()).mouse(at[0], at[1])                         # pressed and released


async def own_view(person, words: str, then: str) -> dict:
    """The own view of the account whose line in the list holds `words`, by its three dots; as `line` gives it."""
    at = await until(person.page, f"{DOTS}({json.dumps(words)})", 10.0)      # drawn
    await (await person.front()).mouse(at[0], at[1])
    return await holds(person.page, then)


async def line(person, words: str, then: str) -> dict:
    """A press on the box's line that holds `words`; the box once one of its lines is `then`."""
    await press(person, "#tb-menu .tb-menu-line", words)                     # by its words
    return await holds(person.page, then)                                    # drawn


async def holds(page, words: str) -> dict:
    """The box as drawn once one of its lines starts with `words`."""
    return await until(page, f"((b) => b && b.lines.some((l) => l.startsWith({json.dumps(words)})) && b)({BOX})", 10.0)


async def opened(person, words: str) -> dict:
    """A press on the icon; the box once one of its lines starts with `words`; the pointer then away from it."""
    await press(person, ICON)                                                # under the icon
    await holds(person.page, words)                                          # drawn
    await away(person.page)                                                  # nothing lit by it
    return await person.page.eval(BOX)                                       # as it stands


async def away(page) -> None:
    """The pointer over the pane, outside the box."""
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 640, "y": 700})


async def shut(page) -> bool:
    """The box gone, the icon no longer lit."""
    return await until(page, f"{BOX} === null && !document.querySelector('{ICON}').classList.contains('on')", 5.0)
