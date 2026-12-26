'use strict';
// Which accounts the page counts (`ade/web/js/sources.js`), asked in Node with no browser: the ones the list can show
// sessions of. The CLIs' icon, its menu and its key stand on that count. Each test's first comment line says what it
// would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { pageModule } = require('../page_rig');                               // a module of the page

const FIRST = { id: '', label: 'Claude Code', can: [], cli: 'claude', account: '', name: 'Claude Code' };
const OTHER = { id: 'codex', label: 'Codex', can: [], cli: 'codex', account: '', name: 'Codex' };
const gone = (one) => ({ ...one, lacks: 'program' });                        // its CLI is not on the computer

/**
 * The ids that are counted.
 * @param {object[]} sources as the backend pushes them
 * @param {object[]} [rows] the list
 * @returns {Promise<string[]>} in their order
 */
async function counted(sources, rows = []) {
  return (await pageModule('sources.js')).listable({ sources, rows }).map((one) => one.id);  // the one rule
}

test('an account whose CLI is not on the computer is counted while it has sessions', async () => {
  // Catches: a computer that never had Claude Code offered a choice between it and the one CLI it has; a session left
  // out of a menu that is there to find it; one that is only signed out taken for one that is missing.
  assert.deepEqual(await counted([gone(FIRST), OTHER]), ['codex']);          // nothing to choose among
  assert.deepEqual(await counted([FIRST, gone(OTHER)], [{ source: 'codex' }]), ['', 'codex']);  // its rows are there
  assert.deepEqual(await counted([gone(FIRST), OTHER], [{ name: 'a' }]), ['', 'codex']);  // the first one's name none
  assert.deepEqual(await counted([FIRST, { ...OTHER, lacks: 'login' }]), ['', 'codex']);  // somebody can sign in
});

/**
 * What stands before the name of a session of the first account, for each of the four choices.
 * @param {object} more parts of the state: the accounts, the rows, what narrows the list
 * @returns {Promise<string[]>} the letter or the number for `logo`, `by_cli`, `numbers`, `off`; `-`: nothing
 */
async function before(more) {
  const { marked } = await pageModule('sources.js'), icon = { logo: 'several', by_cli: 'several', numbers: 'off', off: 'off' };
  return Object.keys(icon).map((sessions) => {
    const state = { sources: [{ ...FIRST, letter: 'C' }, { ...OTHER, letter: 'O' }], view: { filter: null, hidden_sources: [] },
      search: { keys: [] }, settings: { values: { sessions, cli_icon: icon[sessions] } }, ...more };
    const mark = marked(state, state.rows[0]);                               // of the first row
    return mark ? mark.letter : '-';
  });
}

test('what stands before a name is the choice of the four, with one CLI as with two', async () => {
  // Catches: no sign with one CLI alone; a sign beside a number; the place of a row in a narrowed list drawn as its own.
  const mine = { key: 'a', number: 3 }, its = { key: 'b', number: 1, source: 'codex' };
  assert.deepEqual(await before({ rows: [mine] }), ['C', '-', '3.', '-']);   // by CLI: one alone has no heading either
  assert.deepEqual(await before({ rows: [mine, its] }), ['C', 'C', '3.', '-']);  // where the headings are not drawn
  const left = { view: { filter: 'a', hidden_sources: [] }, rows: [mine, its] };  // the lens open
  assert.deepEqual(await before({ ...left, search: { keys: ['x', 'a'] } }), ['C', 'C', '2.', '-']);
  assert.deepEqual(await before({ ...left, search: { keys: ['x'] } }), ['C', 'C', '3.', '-']);  // not drawn there: its own
});
