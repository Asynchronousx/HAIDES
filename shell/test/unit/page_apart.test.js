'use strict';
/**
 * The page's own rules for a session's own window (`ade/web/js/own_window.js`), read as the browser
 * reads them: which address is whose, what a command says there, the state such a window has.
 */
const assert = require('node:assert/strict');
const path = require('node:path');
const test = require('node:test');
const { pathToFileURL } = require('node:url');

const JS = path.resolve(__dirname, '..', '..', '..', 'ade', 'web', 'js');    // the page's modules
const STATE = { apart: [{ id: 'a/1', key: 'a/2', terminal: { pane: 7 }, front: true },
  { id: 'b', key: 'b', terminal: {},
  front: false }], terminal: { pane: 1 }, events: [{ key: 'b' }], rows: [],
  view: { selected: 'b', tab: 'diff', file: 'x' } };

/** `own_window.js` as a page at the address's end `search` has it: a module of its own at each call. */
async function ownWindow(search) {
  const before = globalThis.location;
  globalThis.location = { search };                                          // read once, as it is loaded
  try { return await import(`${pathToFileURL(path.join(JS, 'own_window.js')).href}?at=${encodeURIComponent(search)}`); }
  finally { if (before === undefined) delete globalThis.location; else globalThis.location = before; }
}

test('the main window\'s page: its commands and its socket are as they were', async () => {
  // Catches: `?of=` or a session put on what the main window sends, whose every command would then be another's.
  for (const search of ['', '?page=2', '?notapart=x']) {
    const own = await ownWindow(search), args = { session: 'b' };
    assert.equal(own.id, null, search);
    assert.equal(own.scoped('command'), 'command');
    assert.equal(own.speaking('stop', args), args);
  }
});

test('a session\'s own window: every command names its session, whatever was asked, by the row it is now', async () => {
  // Catches: a command of such a page that names another session, or the row its session had when it went out.
  const own = await ownWindow('?apart=a%2F1');
  assert.equal(own.id, 'a/1');
  assert.equal(own.scoped('term'), 'term?of=a%2F1');
  assert.equal(own.entry(STATE).terminal.pane, 7);
  assert.deepEqual(own.speaking('dropped', { session: 'b', paths: ['p'] }), { session: 'a/2', paths: ['p'] });
  assert.deepEqual(own.speaking('zoom-in', {}), {});                         // every window's
  assert.equal(own.entry({ ...STATE, apart: [] }), null);                    // back
});

test('its state is the pushed one with its own session, its own terminal and no event', async () => {
  // Catches: a notice made twice, the main window's tab or file in it, the state of the store changed for others.
  const { projected } = await ownWindow('?apart=a%2F1');
  const its = projected(STATE, STATE.apart[0]);
  assert.deepEqual([its.view.selected, its.view.tab, its.view.file, its.terminal, its.events],
    ['a/2', 'session', null, { pane: 7 }, []]);
  assert.deepEqual([STATE.view.selected, STATE.terminal, STATE.events.length], ['b', { pane: 1 }, 1]);
});

test('which sessions are out, and whose window is in front', async () => {
  // Catches: a notice of a session its person looks at, or none for one whose window is behind.
  const { inFront, isOut } = await ownWindow('');
  assert.deepEqual(['a/2', 'b', 'c', null].map((key) => isOut(STATE, key)), [true, true, false, false]);
  assert.deepEqual(['a/2', 'b', 'c'].map((key) => inFront(STATE, key)), [true, false, false]);
  assert.equal(isOut(null, 'b') || isOut({}, 'b'), false);                   // before the first state
});
