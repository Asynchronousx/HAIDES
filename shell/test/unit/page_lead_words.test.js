'use strict';
// What the page says when a leading ends, and whether a session may lead at all (`ade/web/js/lead_words.js`), asked in
// Node with no browser. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { pageModule } = require('../page_rig');                               // a module of the page

test('the end of a leading names up to two sessions that finish, and counts what was dropped', async () => {
  // Catches: an end that leaves out who goes on, a list of names longer than the line, «1 orders», a word for nothing.
  const { overWords } = await pageModule('lead_words.js');
  const says = (finish, dropped, picked) => overWords({ over: { finish, dropped }, picked });
  assert.equal(says(['A', 'B'], 1), 'it leads no more · «A» and «B» finish theirs · 1 order dropped');
  assert.equal(says(['A'], 0), 'it leads no more · «A» finishes its order');
  assert.equal(says(['A', 'B', 'C'], 2, true),
    'it leads no more · 3 sessions finish theirs · 2 orders dropped · from now on one that you pick');
  assert.equal(says([], 0, false), 'it leads no more');
  assert.equal(overWords({ picked: true }), 'it leads no more · from now on one that you pick');  // nobody led by then
});

test('a session may lead under both values that allow it, and under no other', async () => {
  // Catches: a sign that explains itself again under «any, one at a time»; a value of a later version taken for a yes.
  const { mayLead } = await pageModule('lead_words.js');
  assert.deepEqual(['off', 'on', 'any', 'later', undefined].map((control) => mayLead({ control })), [false, true, true, false, false]);
});
