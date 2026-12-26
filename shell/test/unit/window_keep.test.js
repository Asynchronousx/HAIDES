'use strict';
// `shell/window_keep.js`: what a window's events keep, the limiter of the writes (a clock handed in), the going's one
// synchronous write, and the bridge's `look`. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const { keep, limiter } = require('../../window_keep');                      // under test
const ws = require('../../window_state');                                    // the file's rules
const { FakeFiles, fakeWindowClass } = require('./electron_fakes');          // Electron's stand-ins
const { FakeClock } = require('./fakes');                                    // a clock that moves when told

const FILE = '/shell/window.json';                                           // where the fakes keep it

/** A window over fakes, kept from `kept` (the defaults by default). */
function rig(kept = ws.defaults()) {
  const win = new (fakeWindowClass([]))({ width: kept.width, height: kept.height });  // a living window
  const files = new FakeFiles();                                             // in memory
  const clock = new FakeClock();                                             // still until told
  const keeper = keep({ win, folder: '/shell', kept, timers: clock, files }); // keeping
  const file = () => JSON.parse(files.entries.get(FILE) || 'null');          // what is written, or null
  const writes = () => files.ops.filter(([op]) => op === 'rename').length;   // how many writes
  return { win, files, clock, keeper, file, writes };                        // for the check
}

test('the limiter: three changes inside 500 ms give one write, at the end of the wait, of the latest', () => {
  // Catches: a write per resize event (dozens a second while dragging), or the first value written instead of the last.
  const clock = new FakeClock();                                             // still
  let value = 0;                                                             // what the write reads
  const written = [];                                                        // what was written
  const l = limiter({ timers: clock, write: () => written.push(value) });    // the latest, read at the write
  value = 1; l.put(); clock.advance(100);                                    // a change
  value = 2; l.put(); clock.advance(100);                                    // another
  value = 3; l.put(); clock.advance(299);                                    // a third, 499 ms after the first
  assert.deepEqual(written, []);                                             // nothing yet
  clock.advance(1);                                                          // 500 ms
  assert.deepEqual(written, [3]);                                            // one write, the last value
  value = 4; l.put(); l.cancel(); clock.advance(1000);                       // a change, then the wait dropped
  assert.deepEqual(written, [3]);                                            // nothing more
});

test('a resize while normal keeps the size; while maximised or in fullscreen the earlier normal size stays', () => {
  // Catches: the maximised or fullscreen size kept as the window's normal size.
  const { win, clock, file } = rig();                                        // kept from the defaults
  win.bounds = { x: 0, y: 0, width: 900, height: 640 };                      // dragged smaller
  win.emit('resize');                                                        // told
  clock.advance(500);                                                        // written
  assert.deepEqual([file().width, file().height], [900, 640]);               // kept
  win.maximized = true; win.bounds = { x: 0, y: 0, width: 1920, height: 1080 };  // maximised (a bounds that follows it)
  win.emit('resize');                                                        // told
  win.maximized = false; win.fullscreen = true;                              // then fullscreen
  win.emit('resize');                                                        // told
  clock.advance(500);                                                        // written
  assert.deepEqual([file().width, file().height], [900, 640]);               // the earlier normal size
});

test('each state event keeps its field; an unmaximize while in fullscreen is ignored', () => {
  // Catches: a window left maximised coming back normal because entering fullscreen sent an unmaximize.
  const { win, clock, file } = rig();                                        // kept
  win.emit('maximize'); clock.advance(500);                                  // maximised
  assert.equal(file().maximized, true);                                      // kept
  win.fullscreen = true; win.emit('enter-full-screen'); win.emit('unmaximize'); clock.advance(500);  // fullscreen
  assert.deepEqual([file().fullscreen, file().maximized], [true, true]);     // the unmaximize ignored
  win.fullscreen = false; win.emit('leave-full-screen'); win.emit('unmaximize'); clock.advance(500);  // out of both
  assert.deepEqual([file().fullscreen, file().maximized], [false, false]);   // each kept
});

test('the close writes at once, the window read at that moment: maximised, then in fullscreen; twice is the same file', () => {
  // Catches: a state lost at an exit (no wait survives it), or the earlier event's value written instead of the window's.
  const a = rig();                                                           // kept
  a.win.bounds = { x: 0, y: 0, width: 1100, height: 720 };                   // its normal size, with no event
  a.win.maximized = true;                                                    // maximised, with no event
  a.keeper.going();                                                          // the app goes
  assert.deepEqual([a.file().maximized, a.file().fullscreen, a.file().width, a.file().height], [true, false, 1100, 720]);
  const first = a.files.entries.get(FILE);                                   // as written
  a.win.close();                                                             // then the window's own close
  assert.equal(a.files.entries.get(FILE), first);                            // the same file
  assert.equal(a.writes(), 2);                                               // written twice, alike
  const b = rig({ ...ws.defaults(), maximized: true });                      // kept maximised before
  b.win.fullscreen = true;                                                   // left in fullscreen
  b.win.close();                                                             // closed by the person
  assert.deepEqual([b.file().fullscreen, b.file().maximized], [true, true]); // fullscreen; maximised as before it
  b.clock.advance(1000);                                                     // nothing waits
  assert.equal(b.writes(), 1);                                               // the going's alone
});

test('a close that is held back is not the going: the window stays, and is kept on', () => {
  // Catches: a window whose size is no longer remembered once its person has kept it open.
  const r = rig();                                                           // kept
  r.win.prependOnceListener('close', (event) => event.preventDefault());     // asked about first
  r.win.close();
  assert.deepEqual([r.win.isDestroyed(), r.writes()], [false, 0]);           // nothing written
  r.win.bounds = { x: 0, y: 0, width: 1100, height: 720 }; r.win.emit('resize'); r.clock.advance(1000);
  assert.equal(r.file().width, 1100);
});

test('after the going nothing else is kept, and `look` refuses', () => {
  // Catches: a leave-full-screen sent while the window closes overwriting what the going wrote.
  const { win, clock, keeper, file } = rig();                                // kept
  win.fullscreen = true;                                                     // in fullscreen
  keeper.going();                                                            // the app goes
  win.fullscreen = false; win.emit('leave-full-screen'); clock.advance(1000);  // the window leaves it while closing
  assert.equal(file().fullscreen, true);                                     // as it was left
  assert.equal(keeper.look({ ground: '#000000', accent: '#000000', dim: '#000000', bar: 36 }), false);  // too late
});

test('look: good values kept and written within the wait; a bad colour, a bad bar or a mark outside refused alone', () => {
  // Catches: a value of the page reaching the file or the frame unchecked, or one bad value losing every good one.
  const { keeper, clock, file } = rig();                                     // kept
  const good = { ground: '#AABBCC', accent: '#445566', dim: '#778899', bar: 44, mark: { x: 10, y: 20, size: 64 } };
  assert.equal(keeper.look(good), true);                                     // all kept
  clock.advance(500);                                                        // written
  assert.deepEqual([file().ground, file().bar, file().mark], ['#aabbcc', 44, { x: 10, y: 20, size: 64 }]);
  assert.equal(keeper.look({ ...good, accent: 'red' }), false);              // one bad colour
  assert.equal(keeper.state().accent, '#445566');                            // the earlier one stays
  assert.equal(keeper.state().ground, '#aabbcc');                            // the good ones kept
  assert.equal(keeper.look({ ...good, bar: 97 }), false);                    // a bar out of range
  assert.equal(keeper.state().bar, 44);                                      // the earlier stays
  assert.equal(keeper.look({ ...good, mark: { x: 1270, y: 0, size: 64 } }), false);  // a mark outside the window
  assert.deepEqual(keeper.state().mark, { x: 10, y: 20, size: 64 });         // refused: the kept one stays
  assert.equal(keeper.look({ ground: '#101010', accent: '#202020', dim: '#303030', bar: 36 }), true);  // no mark
  assert.deepEqual(keeper.state().mark, { x: 10, y: 20, size: 64 });         // none given: the kept one stays
  assert.equal(keeper.look('not an object'), false);                         // nothing usable
});

test('look: the name\'s colour is kept and written; a wrong one is refused, and none given changes nothing', () => {
  // Catches: the name in another palette's colour on the next start, or an older page's look refused for a colour it
  // never says.
  const { keeper, clock, file } = rig();                                     // kept from the defaults
  const colours = { ground: '#101010', accent: '#202020', dim: '#303030', bar: 36 }; // what every look has
  assert.equal(keeper.look({ ...colours, text: '#E0E0E0' }), true);          // the palette's
  clock.advance(500);                                                        // written
  assert.equal(file().text, '#e0e0e0');                                      // for the next start
  for (const bad of ['white', '', null, '#e0e0e0ff']) {
    assert.equal(keeper.look({ ...colours, text: bad }), false, String(bad)); // no colour
  }
  assert.equal(keeper.look(colours), true);                                  // none given
  assert.equal(keeper.state().text, '#e0e0e0');                              // as it was, each time
});

test('look: how the signs are drawn is kept and written; a word that is none is refused, and none given changes nothing', () => {
  // Catches: a start screen in the other style than the window's, or an older page's look refused for a word it never says.
  const { keeper, clock, file } = rig();                                     // kept from the defaults
  const colours = { ground: '#101010', accent: '#202020', dim: '#303030', bar: 36 };  // what every look has
  assert.equal(keeper.state().style, 'retro');                               // a first start's
  assert.equal(keeper.look({ ...colours, style: 'minimal' }), true);         // the person's choice
  clock.advance(500);                                                        // written
  assert.equal(file().style, 'minimal');                                     // for the next start
  for (const bad of ['Minimal', '', null, 1]) assert.equal(keeper.look({ ...colours, style: bad }), false, String(bad));
  assert.equal(keeper.look(colours), true);                                  // none given
  assert.equal(keeper.state().style, 'minimal');                             // as it was, each time
});

test('look: a mark with its viewport is kept, then stays through a look without a mark and a look with a refused one', () => {
  // Catches: the launch drawing the mark in the window's middle after a close on a session (the page sends no mark
  // then), or a mark measured in a page larger than the kept normal size (maximised) refused.
  const { keeper, clock, file } = rig();                                     // kept from the defaults: 1280 x 800
  const colours = { ground: '#101010', accent: '#202020', dim: '#303030', bar: 36 };  // the look without a mark
  const mark = { x: 1250, y: 400, size: 64, w: 1440, h: 868 };               // past 1280, inside its own 1440 x 868
  assert.equal(keeper.look({ ...colours, mark }), true);                     // kept, judged in its own viewport
  assert.equal(keeper.look(colours), true);                                  // a session in the pane: no mark
  assert.deepEqual(keeper.state().mark, mark);                               // the kept one stays, w and h with it
  assert.equal(keeper.look({ ...colours, mark: { x: 1, y: 1, size: 64, w: 1440 } }), false);  // one of the two: refused
  assert.deepEqual(keeper.state().mark, mark);                               // the kept one stays
  clock.advance(500);                                                        // written
  assert.deepEqual(file().mark, mark);                                       // in the file, w and h with it
});
