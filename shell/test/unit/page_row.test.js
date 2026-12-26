'use strict';
// What a row of the list draws of a session's name (`ade/web/js/row_words.js`), and what the box at a rest of the
// pointer says of the session (`ade/web/js/row_facts.js`), asked in Node with no browser. The name is the backend's word
// for it; the box says, where the CLI has another for it, that one too.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { pageModule } = require('../page_rig');                               // a module of the page

const ROW = { key: '3cc41e53', id: '3cc41e53', session_id: '3cc41e53-0000-4000-8000-000000000001', number: 1, folder: 'shop',
  cwd: '/home/user/shop', cwd_shown: '~/shop', words: '', tone: 'dim', hint: 'your turn: it finished', group: 'done',
  state: 'done', status: null, waiting_for: null, waited: '', counts: null, counts_seen: false, caller: null };
const CLAUDE = { id: '', cli: 'claude', account: '', name: 'Claude Code', sign: 'M8 2' };  // as `model/source_state`
const WORK = { id: 'b', cli: 'claude', account: 'Work PC' };                 // a second account of it
const CODEX = { id: 'codex', cli: 'codex', account: 'mine', name: 'Codex', letter: 'C' };  // another CLI, one account

/**
 * What the box says of a made-up row, each fact as `word: value`.
 * @param {object} [part] the fields that differ
 * @param {object[]} [sources] the pushed accounts
 * @returns {Promise<string[]>} its name, then its facts
 */
async function said(part = {}, sources = [CLAUDE]) {
  const { name, lines } = (await pageModule('row_facts.js')).facts({ sources }, { ...ROW, name: 'fix the till', ...part });
  return [name, ...lines.map(({ word, value }) => `${word}: ${value}`)];     // as a person reads them
}

test('a row draws the name it was given, and the box says the one its CLI has where they differ', async () => {
  // Catches: another name than the backend's drawn; an id that nobody gave told as a name somebody gave; the CLI's own
  // name lost from the box once the person has given another, or told twice where it is the same, or told where there
  // is none.
  const { drawn } = await pageModule('row_words.js');                        // the list's rule
  for (const [names, also] of [                                              // each row's names, and what the box adds
    [{ name: '3cc41e53', listed_name: null, unnamed: true }, []],            // nobody has named it
    [{ name: 'fix the till', listed_name: 'fix the till' }, []],             // its CLI's own
    [{ name: 'mine', listed_name: 'fix the till' }, ['also: fix the till']], [{ name: 'mine', listed_name: null }, []],
  ]) {
    assert.equal(drawn({ ...ROW, ...names }, false, '', 0).name, names.name);  // in the list
    const told = await said(names);                                          // in the box
    assert.deepEqual([told[0], told.filter((line) => line.startsWith('also'))], [names.name, also]);
  }
});

test('the facts stand in one order, and one that is not there leaves no line', async () => {
  // Catches: a fact lost, or in another place; the raw words of a CLI (`status: …`) back; an empty line for a wait, a
  // caller or a name that is not there; the folder cut to its name.
  assert.deepEqual(await said(), ['fix the till', 'cli: Claude Code', 'state: your turn: it finished', 'folder: ~/shop',
    'id: 3cc41e53']);
  const all = { listed_name: 'old name', hint: 'needs you: it asks a question', waited: '3m', caller: 'deploy.sh' };
  assert.deepEqual(await said(all), ['fix the till', 'also: old name', 'cli: Claude Code',
    'state: needs you: it asks a question (3m)', 'folder: ~/shop', 'id: 3cc41e53', 'started by: deploy.sh']);
});

test('the box always names the CLI, and the account where that CLI has several', async () => {
  // Catches: no CLI said with one account alone; an account's name said for the only one of its CLI, or not said for
  // one of two; the sign of another CLI, or of none; an account that left said by anything.
  const { facts } = await pageModule('row_facts.js');                        // with the sign too
  for (const [sources, source, value, cli] of [
    [[CLAUDE], undefined, 'Claude Code', CLAUDE], [[CLAUDE, CODEX], 'codex', 'Codex', CODEX],
    [[CLAUDE, WORK], undefined, 'Claude Code', CLAUDE], [[CLAUDE, WORK], 'b', 'Claude Code · Work PC', CLAUDE],
  ]) assert.deepEqual(facts({ sources }, { ...ROW, source }).lines[0], { word: 'cli', value, cli });  // the first line
  assert.deepEqual((await said({ source: 'gone' })).filter((line) => line.startsWith('cli')), []);
});

test('an id is its first signs, the ones an unnamed session is called by', async () => {
  // Catches: the conversation's id where the row has one of its own (two ids for one session on one box); an account's
  // name in it; an empty line for a session without any.
  for (const [id, session, shown] of [['3cc41e53', '7f0a1111-2222', ['id: 3cc41e53']],
    [null, 'codex/0199a1b2-c3d4', ['id: 0199a1b2']], [null, null, []]]) {
    assert.deepEqual((await said({ id, session_id: session })).filter((line) => line.startsWith('id')), shown);
  }
});

test('the agent view says whose it is and its folder', async () => {
  // Catches: the one row of the list whose hint stays the browser's; a state or an id told of no session.
  const { viewFacts } = await pageModule('row_facts.js');                    // its own rule
  const state = { sources: [CLAUDE, WORK], view: { agents: { where: '~/garden' } } };  // the usual CLI's, always
  assert.deepEqual(viewFacts(state, 'Agent view'), { name: 'Agent view', lines: [
    { word: 'cli', value: 'Claude Code', cli: CLAUDE }, { word: 'folder', value: '~/garden' }] });
});

test('beside its sign an account has one word, everywhere the same; without the sign, and heard, its whole name', async () => {
  // Catches: two accounts of one CLI told apart in two ways; an account that nobody named without its number; one CLI's
  // only account called by its own name; a heading that says no CLI to a reader.
  const { shortName, properName } = await pageModule('sources.js');          // the one rule
  const { heading } = await pageModule('heading.js');                        // the list by CLI
  const HOME = { ...CLAUDE, account: 'mine' }, SECOND = { ...WORK, account: '', number: 2 };  // named; not named
  for (const [sources, id, word, whole] of [                                 // beside the sign; whole
    [[CLAUDE, CODEX], '', 'Claude Code', 'Claude Code'], [[HOME, WORK, CODEX], '', 'mine', 'Claude Code · mine'],
    [[HOME, WORK, CODEX], 'b', 'Work PC', 'Claude Code · Work PC'], [[HOME, WORK, CODEX], 'codex', 'Codex', 'Codex'],
    [[CLAUDE, SECOND], 'b', 'Claude Code 2', 'Claude Code 2'], [[CLAUDE, SECOND], 'gone', '', ''],
  ]) {
    const state = { sources };                                               // as pushed
    assert.deepEqual([shortName(state, id), properName(state, id)], [word, whole]);
    if (!whole) continue;                                                    // one that left has no heading
    const head = heading(state, { id: `cli:${id}`, name: 'as pushed', sources: [id] });  // folded or open: the same
    assert.deepEqual([head.name, head.whole, head.hint], [word, whole, whole === word ? '' : whole]);
  }
});
