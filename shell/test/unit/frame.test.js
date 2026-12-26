'use strict';
// `shell/frame.js`: the window's frame, own or the system's; the options of each; the value chosen for each host and
// each word of the environment; the repaint of a living window. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const frame = require('../../frame');                                        // under test
const { fakeWindowClass } = require('./electron_fakes');                     // Electron's stand-ins

const LOOK = { ground: '#20282a', accent: '#10b8b8', dim: '#97a2a2', bar: 36 };  // the default palette's

test('own: no system title bar, the overlay in the ground with its symbols in dim at the bar\'s height; system: nothing', () => {
  // Catches: a window with neither title bar nor controls, symbols left to the system's colour (dark on a dark ground),
  // or the system's frame given an overlay as well.
  assert.deepEqual(frame.options(frame.OWN, LOOK), { titleBarStyle: 'hidden',
    titleBarOverlay: { color: '#20282a', symbolColor: '#97a2a2', height: 36 } });
  assert.deepEqual(frame.options(frame.OWN, { ...LOOK, bar: 44 }).titleBarOverlay.height, 44);  // the kept height
  assert.deepEqual(frame.options(frame.SYSTEM, LOOK), {});                   // today's window
});

test('on the second host the overlay is told the bar\'s height alone: its buttons have the system\'s colours', () => {
  // Catches: the system's buttons left at the height of a title bar that is not there, or a window that is given none
  // (the page would draw under them), and the third host treated as the second.
  assert.deepEqual(frame.options(frame.OWN, LOOK, 'macos'), { titleBarStyle: 'hidden', titleBarOverlay: { height: 36 } });
  assert.deepEqual(frame.options(frame.SYSTEM, LOOK, 'macos'), {});          // the system's own title bar
  assert.deepEqual(frame.options(frame.OWN, LOOK, 'windows'), frame.options(frame.OWN, LOOK));  // as the first
});

test('the value: the word when exactly own or system; else the default', () => {
  // Catches: a word half-read (`OWN`, ` own`), or no way back to the system's own frame.
  const v = frame.VARIABLE;                                                  // the variable's name
  assert.equal(v, 'ADE_SHELL_FRAME');                                        // as the person types it
  assert.equal(frame.chosen({ [v]: 'own' }), frame.OWN);                     // the word
  assert.equal(frame.chosen({ [v]: 'system' }), frame.SYSTEM);               // the other word
  for (const word of ['OWN', ' own', 'own ', 'native', '', undefined]) {     // anything else
    assert.equal(frame.chosen({ [v]: word }), frame.DEFAULT, String(word));  // ignored
  }
  assert.equal(frame.DEFAULT, frame.OWN);                                    // the default: no system title bar
});

test('the repaint: own sets the overlay and the background; system only the background; a closed window nothing', () => {
  // Catches: a bar whose overlay keeps the old ground after a palette change, or a call on a destroyed window.
  const BrowserWindow = fakeWindowClass([]);                                 // recorded
  const own = new BrowserWindow({});                                         // a living window
  frame.repaint(own, frame.OWN, { ...LOOK, ground: '#eef4f4', dim: '#5d6a6b', bar: 40 });  // a light palette
  assert.deepEqual(own.overlays, [{ color: '#eef4f4', symbolColor: '#5d6a6b', height: 40 }]);
  assert.deepEqual(own.backgrounds, ['#eef4f4']);                            // and its own ground
  const system = new BrowserWindow({});                                      // the system's frame
  frame.repaint(system, frame.SYSTEM, LOOK);                                 // repainted
  assert.deepEqual([system.overlays, system.backgrounds], [[], ['#20282a']]);  // no overlay to paint
  const second = new BrowserWindow({});                                      // the second host's
  second.setTitleBarOverlay = undefined;                                     // Electron has no such call there
  frame.repaint(second, frame.OWN, LOOK, 'macos');                           // its buttons are the system's
  assert.deepEqual([second.overlays, second.backgrounds], [[], ['#20282a']]);  // the ground alone
  const gone = new BrowserWindow({});                                        // closed
  gone.destroy();                                                            // gone
  frame.repaint(gone, frame.OWN, LOOK);                                      // nothing to paint
  assert.deepEqual([gone.overlays, gone.backgrounds], [[], []]);             // untouched
});

test('with no display (Chromium headless) the frame is the system\'s whatever the word; a display keeps the word', () => {
  // Catches: a headless run (the checks', the package smoke's) making a window with an overlay: Electron dumps core.
  const { FakeApp } = require('./electron_fakes');                           // a command line as Chromium parsed it
  const line = (switches) => new FakeApp({ switches }).commandLine;          // its switches
  const v = frame.VARIABLE;                                                  // the variable's name
  assert.equal(frame.chosen({ [v]: 'own' }, line(['ozone-platform=headless'])), frame.SYSTEM);  // no display
  assert.equal(frame.chosen({}, line(['ozone-platform=headless', 'disable-gpu'])), frame.SYSTEM);  // default
  assert.equal(frame.chosen({}, line(['ozone-platform=wayland'])), frame.OWN);  // a display: the default
  assert.equal(frame.chosen({ [v]: 'system' }, line([])), frame.SYSTEM);     // no switch: the word
});
