'use strict';
// What a screen reader says of a session (`ade/web/js/row_said.js`), asked in Node with no browser: the order of the
// parts, the word of a row at rest, whose it is only while there is more than one account, times and counts in whole
// words, a hidden session, a past conversation and a subagent. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { pageModule } = require('../page_rig');                               // a module of the page

const CLAUDE = { id: '', label: 'Claude Code', can: [], cli: 'claude', account: '', name: 'Claude Code', sign: 'M8 2' };
const OTHER = { id: 'codex', label: 'Codex', can: [], cli: 'codex', account: '', name: 'Codex', sign: 'M2 8' };
const ONE = { sources: [CLAUDE] };                                           // one account, as the backend tells it
const TWO = { sources: [{ ...CLAUDE, account: 'work' },                      // two of one CLI: it says its name once
  { id: 'b', label: 'claude home', can: [], cli: 'claude', account: 'home' }] };  // the second names itself on its rows
const THREE = { sources: [...TWO.sources, OTHER] };                          // and one of another CLI
const NAME = 'tidy the retry test';                                          // a made-up session
const ROW = { name: NAME, folder: 'shop', words: 'needs approval', state: 'blocked', waited: '', counts: null,
  counts_seen: false };                                                      // as pushed
const PAST = { name: 'old invoice notes', folder: 'shop', since: '2h ago' };  // a session that is no row

/**
 * What is said of a made-up row.
 * @param {object} [part] the fields that differ
 * @param {object} [state] the pushed accounts
 * @returns {Promise<string>} the row in words
 */
async function heard(part = {}, state = ONE) {
  return (await pageModule('row_said.js')).rowSaid(state, { ...ROW, ...part });  // the one rule
}

test('a row says its name, its state, its pin, its account, its folder and its group, in that order', async () => {
  // Catches: the source or the folder first (a list whose entries all begin alike), a part lost, one said twice; the
  // CLI said where one alone is there, or not said where two are.
  assert.equal(await heard(), `${NAME}, needs approval, folder shop`);       // one account: not named
  assert.equal(await heard({ pinned: true }, TWO), `${NAME}, needs approval, pinned, work, folder shop`);
  for (const [source, state, whose] of [['b', TWO, 'home'], ['b', THREE, 'Claude Code home'],
    ['codex', THREE, 'Codex']]) {
    assert.equal(await heard({ source }, state), `${NAME}, needs approval, ${whose}, folder shop`);  // in one breath
  }
  const groups = [{ id: 'group:1', name: 'Release' }, { id: 'cli:', name: 'Claude Code', sources: [''] }];  // by hand; not
  assert.equal(await heard({ in_group: 'group:1' }, { ...ONE, groups }), `${NAME}, needs approval, folder shop, group Release`);
  assert.equal(await heard({ in_group: 'cli:' }, { ...ONE, groups }), `${NAME}, needs approval, folder shop`);
  assert.equal(await heard({ name: '3cc41e53', unnamed: true }), '3cc41e53, needs approval, folder shop');  // its id
});

test('a row at rest says so, though it draws no word for it', async () => {
  // Catches: a row whose state only a dim dot tells, also where it draws that it ends with the window (a session of a
  // CLI that no server keeps); a dot between two words read by its name.
  assert.equal(await heard({ words: '', state: 'done' }), `${NAME}, your turn, folder shop`);  // a turn ended
  assert.equal(await heard({ words: '', state: 'idle' }), `${NAME}, at rest, folder shop`);  // no turn known
  assert.equal(await heard({ words: '', state: 'working' }), `${NAME}, at rest, folder shop`);  // nothing of it runs
  const ends = { words: 'ends with the window', state: 'done' };             // all that such a row draws
  assert.equal(await heard(ends), `${NAME}, your turn, ends with the window, folder shop`);  // its state first
  const works = { words: 'working · ends with the window', state: 'working' };  // one that says its state
  assert.equal(await heard(works), `${NAME}, working, ends with the window, folder shop`);  // once
  const asleep = await heard({ words: 'asleep: a click wakes it' });         // two words of the backend's
  assert.equal(asleep, `${NAME}, asleep: a click wakes it, folder shop`);    // a colon is a pause too
});

test('one account is never named', async () => {
  // Catches: the same word in every row, with nothing to tell apart; a page told of no account at all.
  for (const state of [ONE, {}, null]) assert.ok(!/claude/i.test(await heard({}, state)), JSON.stringify(state));
});

test('the wait and the counts come after, in whole words', async () => {
  // Catches: `4m` read as metres, `+12,-3` read as signs, one line called lines, counts the row draws no more.
  const { rowMore } = await pageModule('row_said.js');                       // what is read after the row
  for (const [waited, added, removed, seen, words] of [                      // each made-up row
    ['4m', 12, 3, false, 'for 4 minutes, 12 lines added, 3 removed'], ['1h', 0, 1, false, 'for 1 hour, 1 line removed'],
    ['2d', 1, 0, false, 'for 2 days, 1 line added'], ['', 1, 0, true, ''],   // seen on its Diff tab: drawn no more
  ]) assert.equal(rowMore({ ...ROW, waited, counts: { added, removed }, counts_seen: seen }), words);  // in words
  assert.equal(rowMore(ROW), '');                                            // nothing beside its words
});

test('a hidden session and a past conversation are said as a row is', async () => {
  // Catches: a hidden session that does not say it is hidden; a past conversation called hidden when it is not.
  const { entrySaid } = await pageModule('row_said.js');                     // the same rule
  for (const [state, part, words] of [                                       // each made-up entry
    [ONE, {}, 'hidden 2 hours ago'], [TWO, { since: 'just now' }, 'hidden just now, work'],  // hidden ones
    [ONE, { mark: '' }, '2 hours ago'], [ONE, { mark: 'hidden' }, 'hidden, 2 hours ago'],  // past conversations
  ]) assert.equal(entrySaid(state, { ...PAST, ...part }), `old invoice notes, ${words}, folder shop`);  // in order
});

test('a subagent says its mark in a word, and a key its name', async () => {
  // Catches: `◐`, `✓` or `↵` read by the sign's own name, or not at all; a mark told of one that has none.
  const { aloud, marked } = await pageModule('aloud.js');                    // signs into words
  for (const [mark, words] of [                                              // each mark the strip draws
    ['◐', 'Explore: made-up task, running'], ['✓', 'Explore: made-up task, done'],  // the two signs
    ['ended', 'Explore: made-up task, ended'], ['', 'Explore: made-up task'],  // a word as it is, and none
  ]) assert.equal(marked('Explore: made-up task', mark), words);             // after its name
  assert.equal(aloud('↑↓ move · ↵ open'), 'up down move, enter open');       // two keys side by side are two words
});
