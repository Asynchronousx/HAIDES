'use strict';
// `shell/updates.js`, the install: a system package opens the release's page; an
// AppImage downloads and replaces its own file (the shell's replace, never the library's install) and answers
// `installed`: no relaunch, no quit; the new version runs from the app's next start. Everything injected, the real
// `electron-updater` never loaded. Each test's first comment line says what it would catch. Expected values are
// written out here.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const updates = require('../../updates');                                    // under test
const words = require('../../words');                                        // the words said
const { slashed } = require('./fakes');                                      // a path as a made-up disk writes it
const { APPDIR, APPIMAGE, DOWNLOADED, ENTRY, INFO, fakeLibrary, rig, settle } = require('./update_fakes');

const DEB = { APPIMAGE: '/home/made/Apps/Other.AppImage', APPDIR: '/tmp/.mount_OtherX' };  // inherited, not ours

/** A system package's rig: the deb's executable, its resources, its feed. */
function debRig(over = {}) {
  const r = rig({ env: DEB, execPath: '/opt/HAIDES/ade', ...over });        // outside the inherited APPDIR
  r.o.resourcesPath = '/opt/HAIDES/resources';                               // the deb's
  r.o.fsys.existsSync = (file) => slashed(file) === '/opt/HAIDES/resources/app-update.yml';  // its feed
  return r;                                                                  // for the check
}

test('install before any available: error with words, nothing loaded or asked', async () => {
  // Catches: an install that downloads whatever the feed says without a check the page showed.
  const { o, lib, calls } = rig();                                           // an AppImage with a feed
  assert.deepEqual(await updates.create(o).install(), { state: 'error', error: words.UPDATE_NOT_CHECKED });
  assert.deepEqual([lib.calls, calls], [[], []]);                            // nothing done
});

test('a system package: the release page opened once, page answered, nothing downloaded, no installer called', async () => {
  // Catches: a deb or rpm downloading the package and running dpkg/dnf under pkexec or sudo (root is never asked).
  const { o, lib, opened } = debRig({ openFails: true });                    // the opener fails: still `page`
  const u = updates.create(o);                                               // one shell
  await u.check();                                                           // available
  assert.deepEqual(await u.install(), { state: 'page', url: 'https://releases.example.org/ade' });
  await settle();                                                            // the opener's failure swallowed
  assert.deepEqual(opened, ['https://releases.example.org/ade']);            // once
  assert.deepEqual(lib.calls, [['check', 'common']]);                        // no download, no install
});

test('a release page that is http:, empty or under .invalid: error, the opener never called', async () => {
  // Catches: today's placeholder (`https://example.invalid/ade`) opened, or a plain-http page handed to the browser.
  for (const homepage of ['http://releases.example.org/ade', '', 'https://example.invalid/ade', 'https://x.INVALID./a',
    'not an address', 'file:///etc/passwd']) {
    const { o, opened } = debRig({ homepage });                              // a deb with that page
    const u = updates.create(o);                                             // one shell
    await u.check();                                                         // available
    assert.deepEqual(await u.install(), { state: 'error', error: words.UPDATE_NO_PAGE }, homepage);
    assert.deepEqual(opened, [], homepage);                                  // never opened
  }
});

test('an AppImage whose file is gone or whose folder is not writable: the page path, before any download', async () => {
  // Catches: a 150 MB download that can only fail at its end, a rename that creates a file where none is, or a line that
  // promises an install where the press opens a page.
  for (const over of [{ files: [`${APPDIR}/resources/app-update.yml`] }, { writable: false }]) {
    const { o, lib, opened } = rig(over);                                    // an AppImage that cannot be replaced
    const u = updates.create(o);                                             // one shell
    assert.deepEqual(await u.check(), { state: 'available', version: '0.1.1', page: true });  // told before the press
    assert.deepEqual(await u.install(), { state: 'page', url: 'https://releases.example.org/ade' });
    assert.ok(!lib.calls.some(([name]) => name === 'download'), JSON.stringify(over));  // nothing downloaded
    assert.equal(opened.length, 1);                                          // the page
  }
});

test('after the verified replace: installed with its version, and nothing else: no relaunch, no quit, no change of the environment', async () => {
  // Catches: the library's install (deletes the file first, moves it under a new name, starts it with no arguments),
  // or a relaunch (under FUSE the relaunched AppImage cannot mount itself), a quit, or an environment
  // changed for a new app that is never started: the running app goes on as it was.
  const { o, lib, calls, clock, env } = rig();                               // an AppImage with a feed
  const before = { ...env };                                                 // the environment as it was
  const u = updates.create(o);                                               // one shell
  await u.check();                                                           // available
  assert.deepEqual(await u.install(), { state: 'installed', version: '0.1.1' });  // the answer
  clock.advance(60000);                                                      // any timer it might have left
  assert.deepEqual(calls.map(([name]) => name), ['load', 'replace']);        // never relaunch, never quit
  assert.deepEqual(calls[1][1], { source: DOWNLOADED, target: APPIMAGE, sha512: ENTRY.sha512 });  // the feed's entry
  assert.deepEqual(env, before);                                             // untouched
  assert.deepEqual(lib.calls, [['check', 'appimage'], ['download', 'appimage']]);  // never install or quitAndInstall
});

test('a version installed in this run is not offered again, and a second install for it fetches nothing', async () => {
  // Catches: the same version offered after its install (the page would ask the person to install it again), or a
  // second press downloading and replacing the file once more.
  const { o, lib, calls } = rig();                                           // an AppImage with a feed
  const u = updates.create(o);                                               // one shell
  await u.check();                                                           // available
  await u.install();                                                         // installed
  assert.deepEqual(await u.check(), { state: 'installed', version: '0.1.1' });  // the feed asked again: not offered
  assert.deepEqual(await u.install(), { state: 'installed', version: '0.1.1' });  // nothing to do
  assert.equal(lib.calls.filter(([name]) => name === 'download').length, 1); // one download in all
  assert.equal(calls.filter(([name]) => name === 'replace').length, 1);      // one replace in all
  const newer = fakeLibrary({ check: () => Promise.resolve({ isUpdateAvailable: true, updateInfo: { ...INFO, version: '0.1.2' } }) });
  const again = rig({ lib: newer });                                         // a feed with a newer one meanwhile
  const v = updates.create(again.o);                                         // another shell
  assert.deepEqual(await v.check(), { state: 'available', version: '0.1.2' });  // a different version is offered
});

test('a second install while one runs answers the first\'s; one called during a check waits for it', async () => {
  // Catches: two downloads or two replaces for one press, or an install racing the check it needs.
  let release = null;                                                        // the check, held
  const lib = fakeLibrary({ check: () => new Promise((done) => { release = done; }) });
  const { o, calls } = rig({ lib });                                         // an AppImage with a feed
  const u = updates.create(o);                                               // one shell
  u.check();                                                                 // under way
  const first = u.install();                                                 // waits for it
  const second = u.install();                                                // meanwhile
  await settle();                                                            // nothing yet
  assert.equal(lib.calls.filter(([name]) => name === 'download').length, 0); // the check first
  release({ isUpdateAvailable: true, updateInfo: INFO });                    // answered
  assert.deepEqual([await first, await second], [{ state: 'installed', version: '0.1.1' },
    { state: 'installed', version: '0.1.1' }]);
  assert.equal(lib.calls.filter(([name]) => name === 'download').length, 1); // once
  assert.ok(!calls.some(([name]) => name === 'relaunch' || name === 'quit')); // never
});

test('a download with no progress for 30 s is cancelled: error, nothing replaced', async () => {
  // Catches: a feed that stalls mid-file holding the install forever (the library's own timeout never fires).
  let token = null;                                                          // the download's
  const lib = fakeLibrary({ download: (u, t) => { token = t; return new Promise((done, fail) => t.onCancel(() => fail(new Error('cancelled')))); } });
  const { o, calls, clock } = rig({ lib });                                  // an AppImage with a feed
  const u = updates.create(o);                                               // one shell
  await u.check();                                                           // available
  let answer = null;                                                         // not yet
  u.install().then((a) => { answer = a; });                                  // asked
  await settle();                                                            // under way
  lib.made[0].emit('download-progress', { percent: 10 });                    // some progress
  clock.advance(29999);                                                      // then none, just short of the bound
  await settle();                                                            // still waiting
  assert.equal(answer, null);                                                // the bound counts from the last progress
  clock.advance(1);                                                          // the bound
  await settle();                                                            // said
  assert.deepEqual(answer, { state: 'error', error: words.UPDATE_STALLED });
  assert.equal(token.cancelled, true);                                       // the library told
  assert.ok(!calls.some(([name]) => name === 'replace'));                   // nothing replaced
});

test('a downloaded file that is not the feed\'s AppImage entry, or a failed download: error, nothing replaced', async () => {
  // Catches: a deb or another file renamed over the AppImage (the library chose by extension; the shell checks again).
  for (const [download, said] of [[() => Promise.resolve(['/home/made/.cache/ade-updater/pending/ade_0.1.1_amd64.deb']),
    words.UPDATE_NOT_ENTRY], [() => Promise.reject(new Error('sha512 checksum mismatch')), words.UPDATE_DOWNLOAD_FAILED]]) {
    const { o, calls } = rig({ lib: fakeLibrary({ download }) });            // the stand-ins
    const u = updates.create(o);                                             // one shell
    await u.check();                                                         // available
    assert.deepEqual(await u.install(), { state: 'error', error: said });    // refused
    assert.ok(!calls.some(([name]) => name === 'replace'));                  // nothing replaced
  }
  const noEntry = fakeLibrary({ check: () => Promise.resolve({ isUpdateAvailable: true,
    updateInfo: { version: '0.1.1', files: [{ url: 'ade_0.1.1_amd64.deb', sha512: 'x' }] } }) });
  const { o, lib } = rig({ lib: noEntry });                                  // a feed with no AppImage
  const u = updates.create(o);                                               // one shell
  await u.check();                                                           // available
  assert.deepEqual(await u.install(), { state: 'error', error: words.UPDATE_NOT_ENTRY });
  assert.ok(!lib.calls.some(([name]) => name === 'download'));               // nothing asked
});

test('a replace that fails: error, nothing more; the running app goes on, and the version is not taken as installed', async () => {
  // Catches: an app that quits after a failed copy or rename, or a failed replace remembered as installed.
  const { o, calls, clock } = rig({ replaceFails: true });                   // the rename fails
  const u = updates.create(o);                                               // one shell
  await u.check();                                                           // available
  assert.deepEqual(await u.install(), { state: 'error', error: words.UPDATE_NOT_REPLACED });
  clock.advance(1000);                                                       // any timer
  assert.ok(!calls.some(([name]) => name === 'relaunch' || name === 'quit'));  // nothing more
  assert.deepEqual(await u.check(), { state: 'available', version: '0.1.1' });  // still offered
});

test('progress goes to the listener of the latest check, as whole percents', async () => {
  // Catches: progress sent to a listener an older check gave, or a raw object of the library's handed on.
  const { o, lib } = rig();                                                  // an AppImage with a feed
  const u = updates.create(o);                                               // one shell
  const older = [];                                                          // the first check's listener
  const latest = [];                                                         // the second's
  await u.check((e) => older.push(e));                                       // the first
  await u.check((e) => latest.push(e));                                      // the latest
  u.install();                                                               // under way
  await settle();                                                            // downloading
  lib.made[0].emit('download-progress', { percent: 42.7, bytesPerSecond: 1, transferred: 2, total: 3 });
  assert.deepEqual([older, latest], [[], [{ percent: 42 }]]);                // the latest only, whole
});

test('nothing said holds an address or a path', () => {
  // Catches: words that would show the feed's address or the cache's path to the page.
  const said = [words.UPDATE_REFUSED, words.UPDATE_UNREACHABLE, words.UPDATE_NOT_CHECKED, words.UPDATE_NO_PAGE,
    words.UPDATE_STALLED, words.UPDATE_DOWNLOAD_FAILED, words.UPDATE_NOT_ENTRY, words.UPDATE_NOT_REPLACED,
    words.updateNoAnswer(30), words.updateInstalled('0.1.1')];              // every update sentence
  for (const text of said) assert.ok(!/https?:|127\.0\.0\.1|\/\w/.test(text), text);  // none
  assert.equal(words.updateInstalled('0.1.1'), 'version 0.1.1 is installed; it runs from the app\'s next start');
});
