'use strict';
// The rows of the session list under its folded and open lines (`ade/web/js/group_rows.js`), and when the list goes to its
// first row (`ade/web/js/list_top.js`), and when a hide says what it ends (`ade/web/js/hide_words.js`), asked in Node with no browser: one push in, plain values out.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { pageModule } = require('../page_rig');                               // a module of the page

/**
 * A push: a heading over `a`, then `b` and `c` in a group by hand, and a second heading over `d`.
 * @param {object} [part] the fields of the view that differ
 * @param {{head?: boolean, group?: boolean}} [fold] which lines are folded
 * @param {string} [urgent] the session that asks
 * @returns {object} what the list reads of `model/state.State`
 */
function push(part = {}, fold = {}, urgent = '') {
  const row = (key, group, source = '') => ({ key, in_group: group, source, tone: key === urgent ? 'orange' : 'dim',
    orange: key === urgent, group: 'done' });                                // one that asks, the others at rest
  return { rows: [row('a', 'cli:'), row('b', 'group:1'), row('c', 'group:1'), row('d', 'cli:codex', 'codex')],
    groups: [{ id: 'cli:', name: 'Claude Code', sources: [''], folded: !!fold.head },
      { id: 'group:1', name: 'Release', under: 'cli:', folded: !!fold.group },
      { id: 'cli:codex', name: 'Codex', sources: ['codex'], folded: false }],
    sources: [{ id: '' }, { id: 'codex' }], settings: { values: { by_cli: 'on' } }, search: { keys: ['a', 'b', 'c', 'd'] },
    view: { selected: 'b', filter: null, only_folder: null, only_working: false, only_leading: false, hidden_sources: [], ...part } };
}

test('a folded line hides every session under it, the one in front too, and says so', async () => {
  // Catches: the one in front, or the one that asks, left in sight under a folded line; two lines that both stand for it;
  // a step from it that begins at the list's top; a heading's fold lost over its group's.
  const { blocks, every, fronts, namesOf, urgent, walked } = await pageModule('group_rows.js');
  const HEAD = ['cli:', 'cli::end'], REST = ['cli:codex', 'd', 'cli:codex:end'];  // a folded heading; the one after it
  for (const [fold, selected, names, line, goes] of [                        // heading or group, open or folded, who is in front
    [{}, 'b', ['cli:', 'a', 'group:1', 'b', 'c', 'group:1:end', 'cli::end'], null, 'abcd'],
    [{ group: true }, 'b', ['cli:', 'a', 'group:1', 'cli::end'], 'group:1', 'abd'],
    [{ group: true }, 'c', ['cli:', 'a', 'group:1', 'cli::end'], 'group:1', 'acd'],
    [{ group: true }, 'a', ['cli:', 'a', 'group:1', 'cli::end'], null, 'ad'],
    [{ head: true }, 'a', HEAD, 'cli:', 'ad'], [{ head: true }, 'b', HEAD, 'cli:', 'bd'],
    [{ head: true }, 'd', HEAD, null, 'd'], [{ head: true, group: true }, 'c', HEAD, 'cli:', 'cd'],
    [{ head: true }, null, HEAD, null, 'd'],                                 // nobody in front
  ]) for (const asks of ['a', 'b', 'd', '']) {                               // whoever asks: nothing of it is drawn differently
    const state = push({ selected }, fold, asks), all = blocks(state), said = JSON.stringify([fold, selected, asks]);
    assert.deepEqual(all.flatMap(namesOf), [...names, ...REST], said);       // the elements, from the top
    assert.equal(fronts(all, selected), line, said);                         // the one line that stands for it
    assert.equal(walked(state).map((row) => row.key).join(''), goes, said);  // the arrows' way
    const dots = every(all).filter((one) => one.folded).map((one) => urgent(one.rows).tone);  // each folded line's dot
    const inside = fold.head ? 'ab' : 'b';                                   // who of those that ask is under it
    assert.deepEqual(dots, fold.head || fold.group ? [asks && inside.includes(asks) ? 'orange' : 'dim'] : [], said);
  }
});

test('the arrows stop at every line and row that is drawn, and a line is left once another session is in front', async () => {
  // Catches: a heading or a group that no arrow reaches; a stop at what a fold hides; a line that stays lit under a
  // session that came to the front, or in a narrowed list; a step past the ends; the agent view's row not left by ↓.
  const { next, stand, stopped } = await pageModule('line_stop.js');         // the page's own memory
  const named = (one) => (one ? one.line ?? one.row : null);                 // a line's id, or a row's key
  global.document ??= { dispatchEvent() {} }; global.CustomEvent ??= class {};  // the list that would draw again
  const walk = (fold) => { let state = push({ selected: 'a' }, fold); const seen = ['cli:']; stand(state, 'cli:');
    for (let on = next(state, 1, false); on && seen.length < 9; on = next(state, 1, false)) {  // as js/keys goes
      seen.push(named(on)); stand(state, on.line ?? null); if (on.row) state = push({ selected: on.row }, fold);
    } return seen; };                                                        // to the end
  for (const [fold, way] of [[{}, ['cli:', 'a', 'group:1', 'b', 'c', 'cli:codex', 'd']], [{ group: true }, ['cli:', 'a', 'group:1', 'cli:codex', 'd']],
    [{ head: true }, ['cli:', 'cli:codex', 'd']]]) assert.deepEqual(walk(fold), way);
  const state = push({ selected: 'b' }); stand(state, 'group:1');
  assert.deepEqual([stopped(state), named(next(state, -1, false))], ['group:1', 'a']);
  for (const left of [push({ selected: 'c' }), push({ selected: 'b', filter: 're' }), push({ selected: 'b' }, { head: true })]) {
    stand(state, 'group:1'); assert.equal(stopped(left), null);              // another in front; a word; under a fold
    assert.equal(stopped(state), null);                                      // and not there again as it was before
  }
  stand(state, null); assert.equal(stopped(state), null);                    // left
  assert.equal(named(next(push({ selected: 'b' }, { group: true }), 1, false)), 'cli:codex');  // hidden: from its line
  assert.deepEqual([named(next(state, 1, true)), next(state, -1, true)], ['cli:', null]);  // from the agent view's row
  const none = push({ selected: null }); assert.deepEqual([1, -1].map((way) => named(next(none, way, false))), ['cli:', 'd']);
  stand(state, 'cli:'); assert.equal(next(state, -1, false), null); stand(state, null);  // the top
});

test('a session carried or stepped stands among what is drawn, and one that is hidden has no place', async () => {
  // Catches: a hidden session moved past rows nobody sees; a folded group that is no longer one piece for a drag.
  const { blocks } = await pageModule('group_rows.js'), { oneStep, pieces } = await pageModule('row_places.js');
  const kinds = (fold, held) => pieces(blocks(push({}, fold)), held).list.map((one) => one.kind).join(' ');  // from the top
  assert.equal(kinds({ group: true }, 'a'), 'still fold still still');       // the folded group whole
  assert.equal(kinds({}, 'a'), 'still line in in end still still');          // open, each session of it
  assert.equal(pieces(blocks(push({}, { head: true })), 'd').home, 2);       // under the next heading's line
  for (const fold of [{ group: true }, { head: true }]) for (const way of [-1, 1]) {
    assert.equal(oneStep(blocks(push({}, fold)), 'b', way), null);           // hidden: it goes nowhere
  }
});

test('while words or a folder narrow the list no line is folded', async () => {
  // Catches: a match hidden by a fold.
  const { blocks, fronts, walked } = await pageModule('group_rows.js');
  for (const part of [{ filter: 'x' }, { filter: '', only_folder: '~/shop' }, { filter: '', only_working: true }]) {
    const state = push(part, { head: true, group: true });                   // both folded in the backend
    assert.equal(walked(state).length, 4);                                   // every match
    assert.equal(fronts(blocks(state), 'b'), null);                          // in sight itself
  }
});

test('the list goes to its first row when the person changes what it shows, and never by itself', async () => {
  // Catches: a list left in its middle after a word, a folder, a sign or by CLI; one that jumps when a session changes, is
  // chosen, or when an account goes away; the session opened through the lens lost as the lens closes.
  const { anew } = await pageModule('list_top.js');                          // one push after another
  const by = (state, value) => ({ ...state, settings: { values: { by_cli: value } } });  // how it stands
  const moved = push(); moved.rows.reverse();                                // the backend's order changed
  const fewer = push(); fewer.sources = [{ id: '' }];                        // an account removed
  for (const [state, top, why] of [
    [push(), false, 'the first push'], [push(), false, 'the same again'], [moved, false, 'rows moved'],
    [push({ selected: 'd' }), false, 'another in front'], [push({ selected: 'd', filter: '' }), true, 'the lens opened'],
    [push({ selected: 'd', filter: 're' }), true, 'words'], [push({ selected: 'd', filter: 're ' }), false, 'a space'],
    [push({ selected: 'a', filter: 're' }), false, 'an arrow in the lens'],
    [push({ selected: 'a' }), false, 'closed over the one opened through it'],
    [push({ selected: 'a', filter: '' }), true, 'opened again'],
    [push({ selected: 'a', filter: '', only_folder: '~/x' }), true, 'a folder'], [push({ selected: 'a' }), true, 'all again'],
    [by(push({ selected: 'a' }), 'off'), true, 'one list'], [push({ selected: 'a' }), true, 'by CLI'],
    [push({ selected: 'a', hidden_sources: ['codex'] }), true, 'a sign turned off'], [push({ selected: 'a' }), true, 'and on'],
    [push({ selected: 'a', hidden_sources: ['codex'] }), true, 'off again'],
    [{ ...fewer, view: { ...fewer.view, selected: 'a' } }, false, 'that account gone'],
  ]) assert.equal(anew(state), top, why);                                    // in this order
});

test('a folded line shows what asks most: one that waits for its own program comes after those at work', async () => {
  // Catches: a violet dot over a session that asks or works, or a grey one over a session that waits.
  const { urgent } = await pageModule('group_rows.js');
  const dotOf = (...tones) => urgent(tones.map((tone) => ({ tone, group: 'done', orange: tone === 'orange' }))).tone;
  assert.equal(dotOf('dim', 'waits'), 'waits');
  for (const more of ['orange', 'ready', 'alive', 'moving']) assert.equal(dotOf('waits', more, 'dim'), more);
});

test('a hide says that it stops whatever still runs, whatever the dot says', async () => {
  // Catches: a command of a finished session, or a loop between two rounds, that dies with no word; a stop told of a
  // session at rest, or of one that the hide does not stop.
  const { ends, rowForms, allForms } = await pageModule('hide_words.js');
  const row = (tone, state, status, actions = ['stop']) => ({ tone, state, status, actions });  // as pushed
  const run = [row('dim', 'done', 'busy'), row('dim', 'working', 'idle'), row('ready', 'done', 'busy'), row('alive', 'working', 'busy'),
    row('waits', 'working', 'busy'), row('orange', 'blocked', 'waiting')];                                    // each has something to lose
  const rest = [row('dim', 'done', 'idle'), row('ready', 'done', 'idle'), row('dim', null, null), row('dim', 'done', 'busy', [])];
  assert.deepEqual([...run, ...rest].map(ends), [...run.map(() => true), ...rest.map(() => false)]);
  assert.equal(rowForms(run[0], 'd')[0], 'd again: stops it, hides it');     // said before the second press
  assert.match(allForms([...run, ...rest]).one, /stops 6 at work$/);         // and counted by the hide of all
});
