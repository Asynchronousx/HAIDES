'use strict';
// The page's name for a key (`js/keys.js`, `chordOf`) and its link candidates (`js/links.js`), as the first host has
// them today, frozen in `tests/fixtures/linux-page.json` and asked with no host named. Each test's first comment line
// says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fs = require('node:fs');                                               // the frozen file
const { GOLDEN, HELD, KEYS, LINES, answers } = require('../page_rig');       // the questions

const THEN = JSON.parse(fs.readFileSync(GOLDEN, 'utf8'));                    // as committed

test('every key, with every combination of modifiers, has the name it had', async () => {
  // Catches: a chord this host never read before (the Meta key named here), one it lost, or Shift named beside
  // another key: a key of the list would run another command, or none.
  const { chords } = await answers();                                        // as the tree answers
  assert.deepEqual(Object.keys(chords).sort(), Object.keys(THEN.chords).sort());  // the same keys asked
  for (const [key, then] of Object.entries(THEN.chords)) {                   // each key
    HELD.forEach((held, n) => assert.equal(chords[key][n], then[n], `${key} ${JSON.stringify(held)}`));  // by name
  }
});

test('every line of a screen gives the candidates it gave', async () => {
  // Catches: a word underlined and opened that was the session's before, a path no longer found, or its columns moved.
  const { candidates } = await answers();                                    // as the tree answers
  assert.deepEqual(candidates, THEN.candidates);                             // each with its columns
});

test('the questions are all in the file', () => {
  // Catches: a key or a line gone from the rig, so that nothing asks it any more.
  assert.equal(Object.keys(THEN.chords).length, KEYS.length + 1);            // and the dead backquote
  assert.deepEqual(Object.keys(THEN.candidates), LINES);                     // each line, in order
  assert.ok(KEYS.length >= 40 && LINES.length >= 11 && HELD.length === 16);  // none dropped
});
