'use strict';
// `shell/updates.js`, the check: everything injected (the library's loader, the app, the files, the
// clock), the real `electron-updater` never loaded. Each test's first comment line says what it would catch. Expected
// values are written out here.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const updates = require('../../updates');                                    // under test
const words = require('../../words');                                        // the words said
const { slashed } = require('./fakes');                                      // a path as a made-up disk writes it
const { APPDIR, APPIMAGE, FEED, INFO, fakeLibrary, rig, settle } = require('./update_fakes');  // the stand-ins

test('no feed file in the resources: off at once, the library never loaded', async () => {
  // Catches: a normal build (no `repository`, no feed) asking the outside, or loading a library that reaches Electron.
  const { o, lib } = rig({ files: [APPIMAGE] });                             // no app-update.yml
  assert.deepEqual(await updates.create(o).check(() => {}), { state: 'off' });
  assert.equal(lib.loads, 0);                                                // never loaded
});

test('not packaged: off, the library never loaded', async () => {
  // Catches: the run from source (a development window, the checks) asking a feed.
  const { o, lib } = rig({ packaged: false });                               // from source
  assert.deepEqual(await updates.create(o).check(), { state: 'off' });
  assert.equal(lib.loads, 0);                                                // never loaded
});

test('available: its version; none: none; the AppImage\'s own class constructed, never the automatic choice', async () => {
  // Catches: the library left to choose its class (it reads `package-type`, which may be another target's).
  const { o, lib } = rig();                                                  // an AppImage with a feed
  const u = updates.create(o);                                               // one shell
  assert.deepEqual(await u.check(), { state: 'available', version: '0.1.1' });  // offered
  const none = rig({ lib: fakeLibrary({ check: () => Promise.resolve({ isUpdateAvailable: false, updateInfo: INFO }) }) });
  assert.deepEqual(await updates.create(none.o).check(), { state: 'none' });  // nothing newer
  assert.deepEqual(lib.made.map((m) => m.kind), ['appimage']);               // built by the module, once
});

test('the settings after construction: no download, no install at quit, no downgrade, no pre-release, no ranges, no logger', async () => {
  // Catches: a download started by the check, an install at quit, a pre-release taken, a log line with the feed.
  const { o, lib } = rig();                                                  // an AppImage with a feed
  await updates.create(o).check();                                           // constructed
  const u = lib.made[0];                                                     // the instance
  assert.deepEqual([u.autoDownload, u.autoInstallOnAppQuit, u.allowDowngrade, u.allowPrerelease,
    u.disableDifferentialDownload, u.loggerSet], [false, false, false, false, true, null]);
});

test('the per-installation header is kept off, and no id is made', async () => {
  // Catches: every check sending `x-user-staging-id` (a random id kept in <userData>/.updaterId): the app sends no id.
  const { o, lib } = rig();                                                  // an AppImage with a feed
  await updates.create(o).check();                                           // constructed
  const u = lib.made[0];                                                     // the instance
  u.requestHeaders = { 'x-user-staging-id': 'b' };                           // even merged from the options
  assert.deepEqual(u.computeFinalHeaders({ 'x-user-staging-id': 'a', accept: '*/*' }), { accept: '*/*' });
  assert.equal(await u.stagingUserIdPromise.value, null);                    // no id read or written
  assert.equal(await u.isUserWithinRollout(INFO), true);                     // a staged release never asks for one
});

test('a feed that cannot be read: error with words, no rejection left', async () => {
  // Catches: an unhandled rejection in the main process, or an error said with the feed's address or a stack.
  const lib = fakeLibrary({ check: () => Promise.reject(new Error('net::ERR_CONNECTION_REFUSED http://127.0.0.1:9/')) });
  const { o } = rig({ lib });                                                // the feed refuses
  const answer = await updates.create(o).check();                            // asked
  assert.deepEqual(answer, { state: 'error', error: words.UPDATE_UNREACHABLE });
  assert.ok(!/http|127\.0\.0\.1|\//.test(answer.error), answer.error);       // no address, no path
});

test('a library that never answers: error at the bound (30 s); a later check builds a new updater', async () => {
  // Catches: a feed that accepts and never answers holding the check (and every later one) forever.
  const lib = fakeLibrary({ check: () => new Promise(() => {}) });           // the library's own timeout never fires
  const { o, clock } = rig({ lib });                                         // the stand-ins
  const u = updates.create(o);                                               // one shell
  let answer = null;                                                         // not yet
  u.check().then((a) => { answer = a; });                                    // asked
  await settle();                                                            // under way
  clock.advance(29999);                                                      // just short of the bound
  await settle();                                                            // nothing yet
  assert.equal(answer, null);                                                // still waiting
  clock.advance(1);                                                          // the bound
  await settle();                                                            // said
  assert.deepEqual(answer, { state: 'error', error: words.updateNoAnswer(30) });
  u.check();                                                                 // asked again
  await settle();                                                            // under way
  assert.equal(lib.made.length, 2);                                          // not the stuck one
});

test('a second check while one runs answers the first\'s result, with one request', async () => {
  // Catches: two requests for one press, or a second answer that differs from the first.
  let release = null;                                                        // the first check, held
  const lib = fakeLibrary({ check: () => new Promise((done) => { release = done; }) });
  const { o } = rig({ lib });                                                // the stand-ins
  const u = updates.create(o);                                               // one shell
  const first = u.check();                                                   // asked
  const second = u.check();                                                  // meanwhile
  await settle();                                                            // under way
  release({ isUpdateAvailable: true, updateInfo: INFO });                    // answered
  assert.deepEqual([await first, await second], [{ state: 'available', version: '0.1.1' },
    { state: 'available', version: '0.1.1' }]);
  assert.equal(lib.calls.filter(([name]) => name === 'check').length, 1);    // one request
});

test('the package rule: APPIMAGE and APPDIR inherited from an outer AppImage, execPath outside: a system package', async () => {
  // Catches: a deb started from a terminal that is an AppImage replacing THAT program's file.
  const env = { APPIMAGE: '/home/made/Apps/Other.AppImage', APPDIR: '/tmp/.mount_OtherX' };  // the outer one's
  const { o, lib } = rig({ env, execPath: '/opt/HAIDES/ade' });              // the deb's own executable
  o.resourcesPath = '/opt/HAIDES/resources';                                 // the deb's resources
  o.fsys.existsSync = (file) => slashed(file) === '/opt/HAIDES/resources/app-update.yml';  // its feed
  assert.deepEqual(await updates.create(o).check(), { state: 'available', version: '0.1.1', page: true });  // no install
  assert.deepEqual(lib.made.map((m) => m.kind), ['common']);                 // a check's class, not the AppImage's
  for (const near of [`${APPDIR}-other/ade`, '/tmp/.mount_adeX']) {          // a sibling named alike, the folder's prefix
    const again = rig({ execPath: near });                                   // not inside APPDIR
    await updates.create(again.o).check();                                   // asked
    assert.deepEqual(again.lib.made.map((m) => m.kind), ['common'], near);   // a system package
  }
});

test('a package of the second and of the third host: checked by the class that belongs to no system, its page opened', async () => {
  // Catches: the second host's own updater taken hold of (it refuses an app that nobody signed), an installer fetched and
  // started by the app itself, a line that promises an install, or a press on it that does nothing.
  for (const [execPath, resourcesPath] of [['/Applications/HAIDES.app/Contents/MacOS/HAIDES', '/Applications/HAIDES.app/Contents/Resources'],
    ['C:\\Users\\made\\AppData\\Local\\Programs\\haides\\HAIDES.exe', 'C:\\Users\\made\\AppData\\Local\\Programs\\haides\\resources']]) {
    const { o, lib, opened, calls } = rig({ env: {}, execPath, repository: 'https://github.com/made/up' });  // no AppImage's names
    Object.assign(o, { resourcesPath });                                     // where that package has them
    o.fsys.existsSync = (file) => slashed(file) === `${slashed(resourcesPath)}/app-update.yml`;  // a release's
    const u = updates.create(o);                                             // one window
    assert.deepEqual(await u.check(), { state: 'available', version: '0.1.1', page: true });  // the line: «download»
    const page = 'https://github.com/made/up/releases/latest';               // the release's own
    assert.deepEqual(await u.install(), { state: 'page', url: page });       // pressed
    await settle();                                                          // the opener's turn
    assert.deepEqual([lib.made.map((m) => m.kind), opened, lib.calls], [['common'], [page], [['check', 'common']]]);
    assert.deepEqual(calls, [['load']]);                                     // nothing fetched, replaced or started
  }
});

test('the feed is read where the resources are, and nothing is said with its address', async () => {
  // Catches: a feed looked for elsewhere (the page cannot steer it: the file is in the read-only resources).
  const { o } = rig({ files: [APPIMAGE, '/elsewhere/app-update.yml'] });     // not in the resources
  assert.deepEqual(await updates.create(o).check(), { state: 'off' });       // none there
  assert.ok(FEED.startsWith(o.resourcesPath));                               // the rig's own feed is there
});
