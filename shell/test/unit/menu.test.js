'use strict';
// `shell/menu.js`: the application's menu, on the second host alone. Each test's first comment line says what it would
// catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                                // exact comparisons
const { HELP, NEW, SETTINGS, entries, install } = require('../../menu');     // under test

const NAME = 'Made up';                                                      // a product's name

/** @returns {{menu: Array, pressed: string[]}} the entries, and what the app's own ones asked for */
function made() {
  const pressed = [];                                                        // each word, in order
  return { menu: entries(NAME, (word) => pressed.push(word)), pressed };
}

/** @param {string} [host] the host @returns {Array} what the application was given: the entries, or null */
function given(host) {
  const calls = [];                                                          // each menu set
  const Menu = { buildFromTemplate: (list) => ({ list }), setApplicationMenu: (menu) => calls.push(menu) };  // Electron's
  install(Menu, host, NAME, () => {});                                       // as the start does
  return calls;                                                              // one
}

/** @param {Array} list entries @returns {object[]} each of them, and what the groups among them hold */
const all = (list) => list.flatMap((e) => [e, ...all(e.submenu || [])]);

test('no menu on the first and the third host; the second has one', () => {
  // Catches: a menu that takes Alt and its letters from the terminal, or a Mac window where Command with C does nothing.
  for (const host of [undefined, 'linux', 'windows']) assert.deepEqual(given(host), [null], String(host));  // none
  const [menu, ...more] = given('macos');                                    // set once
  assert.deepEqual([more, menu.list.length], [[], 5]);                       // the app's, File, Edit, Window, Help
});

test('the standard entries are there: edit, hide, quit, minimise, close, the full screen', () => {
  // Catches: an entry a person looks for left out, now that the application's group is written out one by one.
  const held = all(made().menu).map((e) => e.role).filter(Boolean);          // every role, the groups' too
  for (const role of ['about', 'services', 'hide', 'hideOthers', 'unhide', 'quit', 'close', 'editMenu', 'undo', 'redo',
    'cut', 'copy', 'paste', 'selectAll', 'window', 'minimize', 'zoom', 'togglefullscreen', 'front',
    'help']) assert.ok(held.includes(role), role);                           // each, by the system's word
});

test('the app\'s own three: Settings with Command and the comma, New Session with Command and N, Help', () => {
  // Catches: an entry with no act, one that asks for another panel, or the settings where nobody on that system looks.
  const { menu, pressed } = made();                                          // the menu
  const own = all(menu).filter((e) => e.click);                              // the ones with an act of ours
  assert.deepEqual(own.map((e) => [e.label, e.accelerator]), [['Settings…', 'Command+,'], ['New Session…', 'Command+N'],
    [`${NAME} Help`, undefined]]);                                           // their words and keys, in this order
  own.forEach((e) => e.click());                                             // each chosen once
  assert.deepEqual(pressed, [SETTINGS, NEW, HELP]);                          // each asks for its own
  assert.deepEqual([menu[0].label, menu[0].submenu.findIndex((e) => e.label === 'Settings…')], [NAME, 2]);  // the app's
});                                                                          // menu, after «About» and its line

test('no other entry takes a key of the page, loads it again or opens the developer\'s tools', () => {
  // Catches: the browser's own zoom beside the page's, a reload that loses the terminal, a hidden way into the page.
  const never = /zoomin|zoomout|resetzoom|reload|forcereload|toggledevtools|viewmenu/i;  // Electron's words for them
  const { menu } = made();                                                   // the menu
  assert.deepEqual(all(menu).filter((e) => never.test(e.role || '')), []);   // none
  const keyed = all(menu).filter((e) => e.accelerator).map((e) => e.accelerator);  // every key that is not a role's
  assert.deepEqual(keyed, ['Command+,', 'Command+N']);                       // neither is a terminal's nor the page's
});
