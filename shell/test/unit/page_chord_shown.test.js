'use strict';
// How the page draws a chord on each system (`ade/web/js/chord_shown.js`), over the key map's own names, and the two
// presses it leaves to the third system (`ade/web/js/keys.js`), asked in Node with no browser. Each test's first comment
// line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { pageModule } = require('../page_rig');                               // a module of the page

const DRAWN = [                                                              // the map's name; the first and the third; the second
  ['n', 'n', 'n'], ['?', '?', '?'], ['+', '+', '+'], ['enter', '↵', '↵'], ['up', '↑', '↑'], ['tab', 'tab', 'tab'],
  ['esc', 'esc', 'esc'], ['ctrl+q', 'ctrl+q', '⌃Q'], ['ctrl+tab', 'ctrl+tab', '⌃⇥'], ['ctrl+`', 'ctrl+`', '⌃`'],
  ['ctrl++', 'ctrl++', '⌃+'], ['shift+tab', 'shift+tab', '⇧⇥'], ['alt+up', 'alt+↑', '⌥↑'],
  ['ctrl+shift+s', 'ctrl+shift+s', '⌃⇧S'], ['meta++', 'meta++', '⌘+'], ['meta+=', 'meta+=', '⌘='],
  ['meta+-', 'meta+-', '⌘-'], ['meta+0', 'meta+0', '⌘0'], ['meta+shift+s', 'meta+shift+s', '⇧⌘S'],
  ['meta+ctrl+alt+shift+k', 'meta+ctrl+alt+shift+k', '⌃⌥⇧⌘K'],
];

test('a chord is drawn in words on the first system and the third, in the signs of its menus on the second', async () => {
  // Catches: a chord read back in the map's own words on a Mac, its modifiers in another order than every menu there,
  // a letter as typed and not as the key shows it, `+` lost where it is the key, or today's drawing moved elsewhere.
  const { shown } = await pageModule('chord_shown.js');                      // under test
  for (const [chord, words, signs] of DRAWN) {                               // each
    for (const host of ['linux', 'windows']) assert.equal(shown(chord, host), words, `${host} ${chord}`);  // in words
    assert.equal(shown(chord, 'macos'), signs, `macos ${chord}`);            // in signs
  }
});

test('a chord in signs is heard in words, as one in words is', async () => {
  // Catches: a reader left to name the signs of the second system's keys as it likes, or to say nothing of them.
  const [{ shown }, { aloud }] = [await pageModule('chord_shown.js'), await pageModule('aloud.js')];  // both
  for (const [chord, words] of [['meta+shift+s', 'shift command S'], ['ctrl+tab', 'control tab'], ['ctrl+q', 'control Q'],
    ['alt+up', 'option up'], ['enter', 'enter'], ['meta+ctrl+alt+shift+k', 'control option shift command K']]) {
    assert.equal(aloud(shown(chord, 'macos')), words, chord);                // each sign by its key's name
  }
  assert.equal(aloud(shown('ctrl+tab', 'linux')), 'ctrl+tab');               // words are left as they are
});

test('the system is the one the pushed state names', async () => {
  // Catches: a drawing chosen from the machine the page is drawn on.
  const { shown } = await pageModule('chord_shown.js');                      // under test
  const { setState } = await pageModule('store.js');                         // the pushed state
  setState({ host: 'macos' });                                               // the second
  assert.equal(shown('meta+shift+s'), '⇧⌘S');                                // its signs
  setState({});                                                              // the first is never named
  assert.equal(shown('ctrl+q'), 'ctrl+q');                                   // its words
});

test('the key menu, the help and the top bar read the one drawing', async () => {
  // Catches: a second copy of it, left behind in one of them when the other moves.
  const { chordWord } = await pageModule('keymenu.js');                      // what the others draw a chord with
  const { setState } = await pageModule('store.js');                         // the pushed state
  setState({ host: 'macos' });                                               // the second
  assert.equal(chordWord({ 'meta+shift+s': 'shell', 'ctrl+tab': 'page:switch' }, 'shell'), '⇧⌘S');  // the menu's
  assert.equal(chordWord({ 'ctrl+tab': 'page:switch' }, 'page:switch'), '⌃⇥');  // the top bar's
  assert.equal(chordWord({}, 'shell'), '');                                  // none: nothing
  setState({});                                                              // as the other checks expect it
});

test('Alt+F4 and Alt+Space are left to the third system, and nothing is on the other two', async () => {
  // Catches: Alt+F4 pressed in a session sent to it, its window staying open; or a key of a session lost elsewhere.
  const { systemsOwn } = await pageModule('keys.js');                        // under test
  const { setState } = await pageModule('store.js');                         // the pushed state
  const pressed = (key, held = {}) => ({ key, altKey: false, ctrlKey: false, metaKey: false, shiftKey: false, ...held });
  const own = [pressed('F4', { altKey: true }), pressed(' ', { altKey: true })];  // closes; the window's own menu
  const others = [pressed('F4'), pressed(' '), pressed('F4', { ctrlKey: true, altKey: true }), pressed('f', { altKey: true }),
    pressed('Enter', { altKey: true })];                                     // a session's
  for (const [host, wanted] of [['windows', true], ['macos', false], [undefined, false]]) {  // each system
    setState(host ? { host } : {});                                          // served
    for (const event of own) assert.equal(systemsOwn(event), wanted, `${host} ${JSON.stringify(event)}`);  // left, or not
    for (const event of others) assert.equal(systemsOwn(event), false, `${host} ${JSON.stringify(event)}`);  // never
  }
});
