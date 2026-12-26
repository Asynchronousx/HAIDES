'use strict';
// A first prompt typed in New session and not sent (`ade/web/js/prompt_kept.js`), asked in Node with no browser: what is kept, and
// when it goes. The panel with it: `tests/e2e/test_prompt_kept.py`. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { pageModule } = require('../page_rig');                               // a module of the page

test('kept as typed with its folder and account; an emptied or blank one is forgotten', async () => {
  // Catches: a text trimmed or cut, a folder lost, an emptied prompt that comes back.
  const kept = await pageModule('prompt_kept.js');
  assert.equal(kept.left(), null);                                           // nothing yet
  kept.keep(' two\nlines ', '/home/user/shop', 'codex');
  assert.deepEqual(kept.left(), { text: ' two\nlines ', folder: '/home/user/shop', source: 'codex' });
  assert.deepEqual(kept.left(), kept.left());                                // read, and still there
  kept.keep('x', '', '');                                                    // no folder named; Claude Code's own
  assert.deepEqual(kept.left(), { text: 'x', folder: undefined, source: '' });  // account, which is one too
  kept.keep('x', '', null);                                                  // no CLI on the computer
  assert.equal(kept.left().source, null);
  kept.keep(' \n', '/home/user/shop', 'codex');
  assert.equal(kept.left(), null);
});

test('a session runs with it: gone, but not another one typed meanwhile', async () => {
  // Catches: a prompt sent twice, a new text lost to an older start's answer.
  const kept = await pageModule('prompt_kept.js');
  kept.keep('first ', '/a', ''); kept.sent('first');
  assert.equal(kept.left(), null);
  kept.keep('second', '/a', ''); kept.sent('first');
  assert.equal(kept.left().text, 'second');                                  // its own
  kept.sent(undefined);                                                      // a start with no prompt
  assert.equal(kept.left().text, 'second');
});
