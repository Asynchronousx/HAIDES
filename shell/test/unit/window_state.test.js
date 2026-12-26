'use strict';
// `shell/window_state.js`: the window's kept file, its fields' rules, its read (never throws, never blocks), its whole
// write and the size given back. Each test's first comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fs = require('node:fs');                                               // a real folder for the reads
const os = require('node:os');                                               // its place
const path = require('node:path');                                           // joined
const ws = require('../../window_state');                                    // under test
const { FakeFiles } = require('./electron_fakes');                           // the file system in memory
const { keptMode } = require('./fakes');                                     // a mode as this system keeps it

const D = { width: 1280, height: 800, maximized: false, fullscreen: false, ground: '#20282a', accent: '#10b8b8',
  dim: '#97a2a2', text: '#d3dddd', style: 'retro', bar: 36 };                // the defaults, written out here
const GOOD = { width: 1000, height: 700, maximized: true, fullscreen: false, ground: '#112233', accent: '#445566',
  dim: '#778899', text: '#99aabb', style: 'minimal', bar: 40, mark: { x: 100, y: 120, size: 64 } };  // a whole file

/** @param {*} content what the file holds (a string as it is, anything else as JSON); undefined: no file */
function readOf(content) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'window-state-'));  // a folder of its own
  try {
    if (content !== undefined) {                                             // a file there
      fs.writeFileSync(path.join(folder, ws.FILE), typeof content === 'string' ? content : JSON.stringify(content));
    }
    return ws.read(folder);                                                  // as the start reads it
  } finally {
    fs.rmSync(folder, { recursive: true, force: true });                     // gone
  }
}

test('the defaults are written out, and are the default palette\'s four colours', () => {
  // Catches: a default changed in one place only (the check of both trees reads the palette's).
  assert.deepEqual(ws.defaults(), D);                                        // no mark
  assert.deepEqual(ws.DEFAULTS, D);                                          // the frozen copy
});

test('a table of files and what each gives', () => {
  // Catches: a start that throws on a broken file, or a bad field that takes a good one's place.
  const rows = [
    ['absent', undefined, D], ['not JSON', '{width: 1000', D], ['an array', [1000, 700], D], ['null', 'null', D],
    ['a number', '42', D], ['whole and valid', GOOD, GOOD],
    ['width too small', { ...GOOD, width: 399 }, { ...GOOD, width: 1280 }],
    ['width not whole', { ...GOOD, width: 1000.5 }, { ...GOOD, width: 1280 }],
    ['width a string', { ...GOOD, width: '1000' }, { ...GOOD, width: 1280 }],
    ['height too large', { ...GOOD, height: 16385 }, { ...GOOD, height: 800 }],
    ['maximized not a boolean', { ...GOOD, maximized: 'yes' }, { ...GOOD, maximized: false }],
    ['fullscreen not a boolean', { ...GOOD, fullscreen: 1 }, { ...GOOD, fullscreen: false }],
    ['ground short', { ...GOOD, ground: '#123' }, { ...GOOD, ground: D.ground }],
    ['accent a name', { ...GOOD, accent: 'teal' }, { ...GOOD, accent: D.accent }],
    ['dim with alpha', { ...GOOD, dim: '#77889900' }, { ...GOOD, dim: D.dim }],
    ['text a name', { ...GOOD, text: 'white' }, { ...GOOD, text: D.text }],
    ['an older build\'s, with no text', (({ text, ...rest }) => rest)(GOOD), { ...GOOD, text: D.text }],
    ['an older build\'s, with no style', (({ style, ...rest }) => rest)(GOOD), { ...GOOD, style: 'retro' }],
    ['a style that is none', { ...GOOD, style: 'Minimal' }, { ...GOOD, style: 'retro' }],
    ['bar too small', { ...GOOD, bar: 23 }, { ...GOOD, bar: 36 }],
    ['bar too large', { ...GOOD, bar: 97 }, { ...GOOD, bar: 36 }],
    ['mark outside the window', { ...GOOD, mark: { x: 960, y: 10, size: 64 } }, (({ mark, ...rest }) => rest)(GOOD)],
    ['mark too small', { ...GOOD, mark: { x: 0, y: 0, size: 15 } }, (({ mark, ...rest }) => rest)(GOOD)],
    ['mark negative', { ...GOOD, mark: { x: -1, y: 0, size: 64 } }, (({ mark, ...rest }) => rest)(GOOD)],
    ['mark not whole', { ...GOOD, mark: { x: 1.5, y: 0, size: 64 } }, (({ mark, ...rest }) => rest)(GOOD)],
    ['upper-case colour', { ...GOOD, ground: '#AABBCC' }, { ...GOOD, ground: '#aabbcc' }],
    ['a field more', { ...GOOD, path: '/home/made' }, GOOD],
  ];
  for (const [name, content, want] of rows) assert.deepEqual(readOf(content), want, name);  // each row
});

test('markIn: a mark with w and h is judged inside its own viewport; without both as before; one alone or bad refused', () => {
  // Catches: a mark measured in a maximised window (its page larger than the kept normal size) refused, an older
  // build's mark lost, or a half-given viewport taken as the older form.
  const mark = { x: 1250, y: 10, size: 64, w: 1440, h: 868 };                // past the kept 1287, inside 1440 x 868
  assert.deepEqual(ws.markIn(mark, 1287, 804), mark);                        // kept, its viewport with it
  assert.equal(ws.markIn({ x: 1250, y: 10, size: 64 }, 1287, 804), null);    // an older one: inside 1287 x 804, refused
  assert.deepEqual(ws.markIn({ x: 100, y: 10, size: 64 }, 1287, 804), { x: 100, y: 10, size: 64 });  // an older one
  assert.deepEqual(ws.markIn({ x: 100, y: 10, size: 64, w: null, h: undefined }, 1287, 804), { x: 100, y: 10, size: 64 });
  assert.equal(ws.markIn({ ...mark, x: 1400 }, 1287, 804), null);            // outside its own viewport
  for (const bad of [{ w: undefined }, { h: null }, { w: 1440.5 }, { h: '868' }, { w: 0 }, { h: 16385 }]) {  // each
    assert.equal(ws.markIn({ ...mark, ...bad }, 1287, 804), null, JSON.stringify(bad));  // refused, as any bad mark
  }
  assert.deepEqual(readOf({ ...GOOD, mark }), { ...GOOD, mark });            // read back whatever the kept size
});

test('a file over 4096 bytes and a path that is not a regular file give the defaults', () => {
  // Catches: a start that reads a huge file, or blocks on a pipe put where the file was.
  assert.deepEqual(readOf(JSON.stringify({ ...GOOD, pad: 'x'.repeat(4096) })), D);  // too large
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'window-state-'));  // a folder of its own
  try {
    fs.mkdirSync(path.join(folder, ws.FILE));                                // a folder in the file's place
    assert.deepEqual(ws.read(folder), D);                                    // the defaults
    const other = path.join(folder, 'elsewhere.json');                       // a file elsewhere
    fs.writeFileSync(other, JSON.stringify(GOOD));                           // valid
    fs.rmdirSync(path.join(folder, ws.FILE));                                // the folder gone
    fs.symlinkSync(other, path.join(folder, ws.FILE));                       // a link in the file's place
    assert.deepEqual(ws.read(folder), D);                                    // never followed
  } finally {
    fs.rmSync(folder, { recursive: true, force: true });                     // gone
  }
});

test('the save: one temporary file beside it, 0o600, then one rename; the round trip gives the state back', () => {
  // Catches: a file half-written at a crash, readable by others, or a write that keeps something the read refuses.
  const files = new FakeFiles();                                             // in memory
  assert.equal(ws.write('/shell', { ...GOOD, path: '/home/made' }, files), true);  // written
  assert.deepEqual(files.ops.map(([op, file, , mode]) => [op, file, mode]), [
    ['write', '/shell/window.json.tmp', 0o600], ['rename', '/shell/window.json.tmp', undefined]]);  // in this order
  assert.equal(files.ops[1][2], '/shell/window.json');                       // renamed in place
  assert.deepEqual(ws.read('/shell', files), GOOD);                          // the same back, the extra field gone
  const real = fs.mkdtempSync(path.join(os.tmpdir(), 'window-state-'));    // and on a real folder
  try {
    ws.write(real, GOOD);                                                    // written
    assert.equal(fs.statSync(path.join(real, ws.FILE)).mode & 0o777, keptMode(0o600));  // the owner's alone
    assert.deepEqual(ws.read(real), GOOD);                                   // read back
    assert.deepEqual(fs.readdirSync(real), [ws.FILE]);                       // no temporary file left
  } finally {
    fs.rmSync(real, { recursive: true, force: true });                       // gone
  }
});

test('a write that fails answers false and throws nothing', () => {
  // Catches: a close that throws in the main process because the folder went or the disk is full.
  const files = new FakeFiles();                                             // in memory
  files.writeFileSync = () => { throw Object.assign(new Error('full'), { code: 'ENOSPC' }); };  // a full disk
  assert.equal(ws.write('/shell', GOOD, files), false);                      // not written, said
});

test('the size given back is limited to the work area; with no area it is as kept', () => {
  // Catches: a window kept on a larger screen opening past this one's edges.
  assert.deepEqual(ws.sized(GOOD, { width: 1920, height: 1080 }), { width: 1000, height: 700 });  // inside
  assert.deepEqual(ws.sized({ ...GOOD, width: 3000, height: 2000 }, { width: 1366, height: 740 }), { width: 1366, height: 740 });
  assert.deepEqual(ws.sized(GOOD, null), { width: 1000, height: 700 });     // nothing read
  assert.deepEqual(ws.sized(GOOD, { width: 1, height: 1 }), { width: 1000, height: 700 });  // no display (headless)
  assert.deepEqual(ws.sized(GOOD, { width: 399, height: 900 }), { width: 1000, height: 700 });  // below the bounds
});

test('fit brings a measured size inside the bounds, whole', () => {
  // Catches: a window dragged smaller than the bounds kept as the default 1280 instead of its own smallest size.
  assert.deepEqual([ws.fit(350, 'width'), ws.fit(250, 'height'), ws.fit(20000, 'width'), ws.fit(900.6, 'width')],
    [400, 300, 16384, 901]);                                                 // each inside
});
