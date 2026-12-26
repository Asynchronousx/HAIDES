'use strict';
// A key's name in the key map on each system (`ade/web/js/keys.js`), asked in Node with no browser, over the table the
// backend's own reading of a chord is checked on too (`tests/fixtures/host_chords.json`): Meta is the main key on the
// second system, the system's own key on the third, and not looked at on the first. Each test's first comment line says
// what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fs = require('node:fs');                                               // the shared table
const path = require('node:path');                                           // its place
const { pageModule } = require('../page_rig');                               // a module of the page

const { cases } = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', '..', 'tests', 'fixtures',
  'host_chords.json'), 'utf8'));                                            // the keys both sides read

/**
 * The name of a key on the system a pushed state names.
 * @param {string} host the system
 * @param {{key: string, code: string, held: string[]}} pressed one entry of the table
 * @returns {Promise<string|null>} as `js/keys` gives it
 */
async function named(host, pressed) {
  (await pageModule('store.js')).setState(host === 'linux' ? {} : { host }); // the first system is never named
  const held = (key) => pressed.held.includes(key);                          // one of the four modifiers
  return (await pageModule('keys.js')).chordOf({ key: pressed.key, code: pressed.code, ctrlKey: held('ctrl'),
    altKey: held('alt'), shiftKey: held('shift'), metaKey: held('meta') });  // as the browser tells it
}

for (const host of ['linux', 'macos', 'windows']) {
  test(`a key has the name the key map gives it: ${host}`, async () => {
    // Catches: the second system's main key not looked at (its zoom types `=` into the list), Shift lost beside it, a
    // chord of the third's own key that runs a command of the app too, or today's names moved.
    for (const pressed of cases) {                                           // each key of the table
      assert.equal(await named(host, pressed), pressed[host], JSON.stringify(pressed));  // its name there, or none
    }
  });
}
