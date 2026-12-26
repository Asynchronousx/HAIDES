'use strict';
// How the page's terminals follow a new grid (`ade/web/js/term_console.js`), asked in Node with the vendored widget and no
// browser: on the third host they hold the rows of the console that stands between, as PowerShell's own console held them
// while `tests/windows/real_sizes.py` changed its grid on such a machine (`tests/fixtures/console-sizes.json`: what it drew,
// each new grid, its rows and its cursor at each look). The other two stay as the widget is. Each test's first comment
// line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fs = require('node:fs');                                               // the recorded stories
const path = require('node:path');                                           // their place
const { pageModule } = require('../page_rig');                               // a module of the page

const SCRIPTS = path.join(__dirname, '..', '..', '..', 'ade', 'web', 'js');   // the page's modules
const STORIES = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', '..', 'tests', 'fixtures', 'console-sizes.json'),
  'utf8'));                                                                  // each story, in order

/**
 * A widget as the page makes it, on the first grid of the stories.
 * @param {object} options beside its grid
 * @returns {Promise<object>} the vendored `Terminal`
 */
async function widget(options) {
  const { Terminal } = await pageModule('../vendor/xterm.mjs');              // the page's own
  return new Terminal({ allowProposedApi: false, cols: 100, rows: 12, scrollback: 200, ...options });
}

/**
 * What is in sight of a widget, as a story has it of the console.
 * @param {object} term the widget
 * @returns {{rows: string[], at: number[]}} the rows without the blanks at their end; the cursor's column and row
 */
function seen(term) {
  const screen = term.buffer.active;                                         // its rows
  const row = (y) => screen.getLine(screen.baseY + y).translateToString(true).trimEnd();  // one, as text
  return { rows: [...Array(term.rows).keys()].map(row), at: [screen.cursorX, screen.cursorY] };  // all of them
}

/**
 * The looks at which a widget holds other rows, or its cursor elsewhere, than the console did.
 * @param {object[]} story what was drawn (`out`), each new grid (`size`), each look with the console's rows and cursor
 * @param {object} options the widget's, beside its first grid
 * @returns {Promise<string[]>} their names, in order
 */
async function apart(story, options) {
  const term = await widget(options), found = [];                            // the widget; none yet
  for (const { out, size, look, console: held } of story) {                  // one after the other
    if (out !== undefined) await new Promise((done) => { term.write(Buffer.from(out, 'latin1'), done); });  // its bytes
    if (size) term.resize(...size);                                          // the pane's new grid
    if (look === undefined) continue;                                        // nothing to compare
    try { assert.deepEqual(seen(term), held); } catch { found.push(look); }  // the same, or named
  }
  return found;                                                              // empty: the same at every look
}

test('on the third host a widget holds the rows of the console that stands between, at every grid', async () => {
  // Catches: a command drawn over a prompt longer than the pane once a file was opened beside the shell; a cursor a row
  // off after it; the last letter of an older prompt lost when the pane is wide again.
  const { consoleOptions } = await pageModule('term_console.js');            // what the page tells its widgets
  for (const [name, story] of Object.entries(STORIES)) {                     // each recorded story
    assert.deepEqual(await apart(story, consoleOptions('windows')), [], name);  // the same rows
    assert.notDeepEqual(await apart(story, {}), [], name);                   // and other ones for a widget that is not told
  }
});

test('a shell that is shown again stands as it was left, whatever grids it had', async () => {
  // Catches: its cursor rows away from its prompt after a file was opened beside it and closed, once another session was
  // looked at: the places its program named on the narrow grid, drawn on the wide one.
  const { consoleOptions } = await pageModule('term_console.js');            // what the page tells its widgets
  const { replay } = await pageModule('term_replay.js');                     // how the page writes a tail
  for (const [name, story] of Object.entries(STORIES)) {                     // each recorded story
    const tail = [[100, 12]], left = story.findLast((one) => one.look);      // its grids and bytes; the last look
    for (const { out, size } of story) if (out || size) tail.push(size || Buffer.from(out, 'latin1'));  // in order
    const own = tail.findLast((part) => Array.isArray(part));                // the grid it was left on
    const again = await widget({ ...consoleOptions('windows'), cols: own[0], rows: own[1] });  // cleared, on that grid
    assert.equal(await replay(again, [...tail, own], () => true), true);     // the whole tail
    assert.deepEqual(seen(again), left.console, name);                       // the console's rows, its cursor
    const flat = await widget({ ...consoleOptions('windows'), cols: own[0], rows: own[1] });  // the same bytes,
    await replay(flat, tail.filter((part) => !Array.isArray(part)), () => true);  // on that grid alone
    assert.notDeepEqual(seen(flat), left.console, name);                     // other rows: what the page showed before
  }
});

test('a tail that another one follows is written no further, and what comes meanwhile keeps its place', async () => {
  // Catches: the shell that was left drawn over the one that is shown now; bytes drawn before those that came first.
  const { replay } = await pageModule('term_replay.js');                     // under test
  const term = await widget({}), queue = [Buffer.from('one '), [60, 12], Buffer.from('two ')];  // two grids
  const written = replay(term, queue, () => true);                           // begun
  queue.push(Buffer.from('three'));                                          // drawn meanwhile
  assert.equal(await written, true);                                         // all of it
  assert.deepEqual([seen(term).rows[0], term.cols, queue.length], ['one two three', 60, 0]);  // in order
  assert.equal(await replay(term, [Buffer.from(' four'), [80, 12], Buffer.from(' five')], () => false), false);  // left
  assert.deepEqual([seen(term).rows[0], term.cols], ['one two three four', 60]);  // no other grid, nothing after it
});

test('the other two systems\' widgets are told nothing', async () => {
  // Catches: a prompt drawn twice there: their shells draw their own line again at a new width.
  const { consoleOptions, followConsole } = await pageModule('term_console.js');
  const { setState } = await pageModule('store.js');                         // what a push leaves
  for (const system of ['linux', 'macos']) assert.deepEqual(consoleOptions(system), {}, system);  // no option at all
  for (const [state, told] of [[{}, {}], [{ host: 'macos' }, {}], [{ host: 'windows' }, { ...consoleOptions('windows') }]]) {
    const term = { options: {} };                                            // a widget's options, as they are set
    setState(state);                                                         // the state names the system
    followConsole(term);                                                     // told, or not
    assert.deepEqual(term.options, told, JSON.stringify(state));             // by the system alone
  }
});

test('each module that makes a widget tells it', () => {
  // Catches: a widget made without its system's options, here or in a module still to come.
  const made = fs.readdirSync(SCRIPTS).filter((name) => name.endsWith('.js'))  // the page's
    .map((name) => [name, fs.readFileSync(path.join(SCRIPTS, name), 'utf8')])  // each with its text
    .filter(([, text]) => text.includes('new Terminal('));                   // those that make one
  assert.deepEqual(made.map(([name]) => name), ['shell_widget.js', 'terminal.js']);  // the shells', the session's
  for (const [name, text] of made) assert.match(text, /^  followConsole\(/m, name);  // called in a function of it
});

test('a widget is told once', async () => {
  // Catches: an option set at every push: the widget would do its work for a changed one each time.
  const { followConsole } = await pageModule('term_console.js');
  (await pageModule('store.js')).setState({ host: 'windows' });              // the third
  const sets = [], kept = {};                                                // each option set, in order
  const term = { options: new Proxy(kept, { set: (all, name, value) => { sets.push(name); all[name] = value; return true; } }) };
  followConsole(term); followConsole(term);                                  // two pushes
  assert.deepEqual(sets.sort(), ['reflowCursorLine', 'windowsPty']);         // each one time
});
