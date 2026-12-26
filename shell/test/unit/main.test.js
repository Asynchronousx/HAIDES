'use strict';
// `shell/main.js` on a faked Electron and a faked spawn: the order of the start, the second launch, the title, the
// ends. The rig is `main_rig.js` (the start with its window first is `main_launch.test.js`). Each test's first
// comment line says what it would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const path = require('node:path');                                           // a program's name in its path
const { FakeApp, FakeSession, fakeEvent } = require('./electron_fakes');     // Electron's stand-ins
const folder = require('../../folder');                                      // the bridge's channel
const main = require('../../main');                                          // the start, over the real folders' rule
const menu = require('../../menu');                                          // the second host's
const windowBridge = require('../../window_bridge');                         // how a page is told
const { slashed } = require('./fakes');                                      // a path as a made-up disk writes it
const { GOOD, NAME, PRODUCT, pages, rig, settle, text } = require('./main_rig');  // the start over fakes
const paths = require('../../paths');                                        // the folders' rule itself

test('the order: the folders, setPath of Electron\'s folders, the lock, then everything else', () => {
  // Catches: the lock asked first, so that Electron's lock files land in ~/.config/<name> (the backend's own folder).
  const { calls } = rig();                                                   // started
  assert.deepEqual(calls.slice(0, 6), [
    ['makeFolders', '/data/haides', '/data/haides/shell'],                         // the folders first
    ['setPath', 'userData', '/data/haides/shell'], ['setPath', 'sessionData', '/data/haides/shell'],
    ['setPath', 'logs', '/data/haides/shell'], ['setPath', 'crashDumps', '/data/haides/shell'],
    ['requestSingleInstanceLock'],                                           // then the lock
  ]);
  assert.ok(calls.findIndex(([name]) => name === 'spawn') > 5);              // then the backend, among the rest
});

test('the third host: the window\'s files in its own local data folder, before the lock', () => {
  // Catches: a start there that makes another host's folders, or Electron's lock asked before its own folder is set.
  const calls = [];                                                          // every call, in order
  const app = new FakeApp({ calls, lock: false, switches: [] });             // a second launch: it ends at the lock
  const recorded = { ...paths, makeFolders: (made) => calls.push(['makeFolders', made.app, made.shell]) };  // no disk
  main.start({ app, env: { LOCALAPPDATA: 'C:\\made', HOME: '/home/made' }, host: 'windows', paths: recorded });
  const own = 'C:\\made\\haides\\shell';                                       // the rule's answer there
  assert.deepEqual(calls.slice(0, 2), [['makeFolders', 'C:\\made\\haides', own], ['setPath', 'userData', own]]);
  assert.deepEqual(calls.slice(-2), [['requestSingleInstanceLock'], ['quit']]);  // then the lock
});

test('the third host: the app\'s own id is said before any window; the other two are asked for none', async () => {
  // Catches: windows that the system's bar groups apart from the installed app's entry, and notices under another name.
  for (const [host, wanted] of [['windows', [['setAppUserModelId', PRODUCT.appId]]], ['macos', []], [undefined, []]]) {
    const { app, calls } = rig({ host });                                    // started
    app.readyNow();                                                          // ready
    await settle();                                                          // its window made
    assert.deepEqual(calls.filter(([name]) => name === 'setAppUserModelId'), wanted, String(host));  // the product's
    const at = (word) => calls.findIndex(([name]) => name === word);         // when
    assert.ok(at('setAppUserModelId') < at('BrowserWindow'), String(host));  // before the first
  }
});

test('the third host: a window that it takes for covered is drawn, said before the app is ready; no other host is told', () => {
  // Catches: the first window after an install that stays empty (Windows 11, 26 December), a feature that the person's
  // own start turned off and that comes back, or a word that Chromium reads too late.
  const OFF = 'CalculateNativeWinOcclusion', name = 'disable-features';      // Chromium's own word for it
  for (const [host, switches, wanted] of [['windows', [], [OFF]], ['windows', [`${name}=Other`], [`Other,${OFF}`]],
    ['macos', [], []], [undefined, [], []]]) {
    const { calls } = rig({ host, switches });                               // started, and not ready
    assert.deepEqual(calls.filter(([one]) => one === 'appendSwitch').map(([, ...said]) => said),
      wanted.map((value) => [name, value]), String(host));
  }
});

test('a packaged backend stands in the app\'s own data folder, made before it; one from source where the shell does', () => {
  // Catches: the folder the window was started from handed on (a stranger's, where one system looks for programs
  // first), the installed folder (a removal there would find it in use), or a folder that a first start has not made.
  for (const host of ['linux', 'macos', 'windows']) {                        // the same on each
    const { calls, spawn } = rig({ host, packaged: true });                  // started from a package
    assert.equal(spawn.calls[0].options.cwd, '/data/haides', host);          // `<data>/<slug>`, as the rig's rule has it
    const made = calls.findIndex(([name, app]) => name === 'makeFolders' && app === '/data/haides');  // made
    assert.ok(made >= 0 && made < calls.findIndex(([name]) => name === 'spawn'), host);  // before the child
    const program = host === 'windows' ? `${PRODUCT.slug}.exe` : 'ade';      // as the packaging names it on each
    assert.equal(path.basename(spawn.calls[0].file), program, host);         // that program, of the package's resources
  }
  assert.ok(!('cwd' in rig().spawn.calls[0].options));                       // from source: its words may be relative
});

test('the menu: the second host\'s own, once ready; none on the other two', async () => {
  // Catches: Command with C doing nothing on a Mac, or a menu that takes Alt from the terminal elsewhere.
  for (const [host, wanted] of [['macos', [NAME, 'File']], ['windows', null], [undefined, null]]) {
    const { app, calls } = rig({ host });                                    // started
    app.readyNow();                                                          // ready
    await settle();                                                          // handled
    const [[, set], ...more] = calls.filter(([name]) => name === 'menu');    // what the application was given
    assert.deepEqual([set && set.entries.slice(0, 2).map((e) => e.label), more], [wanted, []], String(host));  // once
  }
});

test('an entry of the app\'s own: the window comes in front, its page is told; a closed one is made again', async () => {
  // Catches: «Settings…» that does nothing with the window in the dock, one that throws with no window at all, or one
  // told to a page that is still loading.
  const { app, calls, windows, child } = rig({ host: 'macos' });             // started on the second host
  const chosen = (label) => calls.find(([name]) => name === 'menu')[1].entries.flatMap((e) => e.submenu)
    .find((e) => e.label === label).click();                                 // as a person chooses it
  app.readyNow();                                                            // ready: the menu is there already
  await settle();                                                            // the window, on the launch page
  chosen('Settings…');                                                       // before the first address
  assert.equal(windows[0].webContents.sent, undefined);                      // nobody told
  child.out(`ADDRESS ${GOOD}\n`);                                            // the backend's first line
  await settle();                                                            // loaded
  windows[0].minimized = true;                                               // in the dock
  windows[0].asked.length = 0;                                               // from here on
  chosen('Settings…');                                                       // now
  assert.deepEqual(windows[0].asked, ['restore', 'show', 'focus']);          // in front
  assert.deepEqual(windows[0].webContents.sent, [[windowBridge.MENU_CHANNEL, menu.SETTINGS]]);  // told, once
  windows[0].destroy();                                                      // closed: the app stays in the dock
  chosen('New Session…');                                                    // with no window
  await settle();                                                            // handled
  assert.equal(windows.length, 2);                                           // made again
  assert.equal(windows[1].webContents.sent, undefined);                      // nothing asked of a page not there yet
});

test('every session Electron makes gets no spellchecker language, from before ready', () => {
  // Catches: the default session downloading a dictionary from Google's CDN at ready, before the window exists.
  const { app } = rig();                                                     // started, not ready
  const made = new FakeSession([]);                                          // the default session, as made at ready
  app.emit('session-created', made);                                         // Electron makes it
  assert.deepEqual([made.languages, made.spell], [[], false]);               // quiet
});

test('a second launch (the lock refused): it quits, starting nothing, making no window', async () => {
  // Catches: a second backend or a second window for the same account.
  const { calls, app } = rig({ lock: false });                               // the first one runs
  app.readyNow();                                                            // even once ready
  await settle();                                                            // nothing pending
  assert.deepEqual(calls.slice(5), [['requestSingleInstanceLock'], ['quit']]);  // quit, nothing else
});

test('the first instance hears a second launch before its window: nothing to focus, nothing made', async () => {
  // Catches: a crash or a stray window when a second launch comes during the backend's start.
  const { app, calls, windows } = rig();                                     // started, no address yet
  app.emit('second-instance');                                               // a second launch
  await settle();                                                            // handled
  assert.deepEqual(windows, []);                                             // no window made
  assert.ok(!calls.some(([name]) => name === 'BrowserWindow'));              // none at all
});

test('the first address is loaded in the window made once ready; titled with the product\'s name, kept; no menu', async () => {
  // Catches: the page's <title> replacing the product's name, a window before ready, or a menu that takes keys.
  const { app, child, calls, windows } = rig();                              // started
  child.out(`ADDRESS ${GOOD}\n`);                                            // the first address
  await settle();                                                            // waiting for ready
  assert.equal(windows.length, 0);                                           // not before ready
  app.readyNow();                                                            // ready
  await settle();                                                            // made
  assert.equal(windows.length, 1);                                           // one window
  assert.equal(windows[0].options.title, NAME);                              // the product's name
  assert.deepEqual(pages(windows[0]), [GOOD]);                               // the first address loaded
  const title = fakeEvent();                                                 // the page's own <title>
  windows[0].emit('page-title-updated', title, 'ade');                       // asked
  assert.equal(title.prevented, true);                                       // refused
  assert.deepEqual(calls.find(([name]) => name === 'menu'), ['menu', null]); // no application menu
  app.emit('second-instance');                                               // a second launch now
  assert.deepEqual(windows[0].asked, ['show', 'show', 'focus']);             // shown at its making; then in front
});

test('the window takes the packaged icon when the resources hold one, and none from source', async () => {
  // Catches: a packaged window drawn with Electron's default icon, or a source run given a file that is not there.
  for (const [icon, want] of [[true, '/opt/x/resources/icon.png'], [false, undefined]]) {  // packaged; from source
    const { app, child, windows } = rig({ icon });                           // started
    child.out(`ADDRESS ${GOOD}\n`);                                          // the first address
    app.readyNow();                                                          // ready
    await settle();                                                          // made
    const given = windows[0].options.icon;                                   // as this system writes it
    assert.equal(given && slashed(given), want);                             // the resources' icon, or none
  }
});

test('a later address shows the window and loads nothing', async () => {
  // Catches: a stale address (a link clicked in a terminal) loaded, showing «not found».
  const { app, child, windows } = rig();                                     // started
  app.readyNow();                                                            // ready
  child.out(`ADDRESS ${GOOD}\n`);                                            // the load
  await settle();                                                            // made
  child.out('ADDRESS http://127.0.0.1:41234/stale-code\n');                  // a later one
  assert.deepEqual(pages(windows[0]), [GOOD]);                               // nothing new loaded
  assert.deepEqual(windows[0].asked, ['show', 'show', 'focus']);             // shown at its making; shown again
});

test('a 404 first load asks `address` and loads the answer', async () => {
  // Catches: a window left on «not found» after a cold start longer than the code's 10 s.
  const { app, child, windows } = rig();                                     // started
  app.readyNow();                                                            // ready
  child.out(`ADDRESS ${GOOD}\n`);                                            // the load
  await settle();                                                            // made
  windows[0].webContents.emit('did-navigate', fakeEvent(), GOOD, 404, 'Not Found');  // the code too old
  assert.deepEqual(child.stdin.writes, ['address\n']);                       // a fresh one asked
  child.out('ADDRESS http://127.0.0.1:41234/fresh-code\n');                  // the answer
  await settle();                                                            // loaded
  assert.deepEqual(pages(windows[0]), [GOOD, 'http://127.0.0.1:41234/fresh-code']);
});

test('closing the window ends the backend, then the app, with code 0', async () => {
  // Catches: a backend left running after the window closed (it would hold the runtime folder).
  const { app, child, windows, calls } = rig();                              // started
  app.readyNow();                                                            // ready
  child.out(`ADDRESS ${GOOD}\n`);                                            // the load
  await settle();                                                            // made
  windows[0].close();                                                        // the person closes it
  app.emit('window-all-closed');                                             // as Electron says it
  assert.equal(child.stdin.ended, true);                                     // the polite end
  assert.equal(app.exits.length, 0);                                        // not before the backend's end
  child.end(0);                                                              // the clean stop
  await settle();                                                            // the quit goes on
  assert.deepEqual(app.exits, [0]);                                          // then the app
  assert.ok(calls.findIndex(([n]) => n === 'exit') > 0);                     // once
});

test('not packaged with no backend command: nothing starts, the message once ready, a non-zero exit', async () => {
  // Catches: a guess that starts the real backend (the login shell, then claude) from a source checkout.
  const { app, calls, windows } = rig({ env: {} });                          // the variable unset
  assert.ok(!calls.some(([name]) => name === 'spawn'));                      // nothing started
  app.readyNow();                                                            // ready
  await settle();                                                            // the message
  assert.equal(windows.length, 1);                                           // the message window
  const said = text(windows[0].webContents.loaded[0]);         // its page
  assert.match(said, /set ADE_SHELL_BACKEND to the backend's command/);      // the words
  app.emit('second-instance');                                               // a second launch meanwhile
  assert.deepEqual(windows[0].asked, ['show', 'focus']);                     // the message brought forward
  windows[0].close();                                                        // read and closed
  app.emit('window-all-closed');                                             // as Electron says it
  await settle();                                                            // then the end
  assert.deepEqual(app.exits, [1]);                                          // a non-zero exit, once
});

test('the backend ends while the window is open: the window goes, the message, a non-zero exit', async () => {
  // Catches: a window left on a dead backend, or an end said with no reason.
  const { app, child, windows } = rig();                                     // started
  app.readyNow();                                                            // ready
  child.out(`ADDRESS ${GOOD}\n`);                                            // the load
  await settle();                                                            // made
  windows[0].webContents.emit('did-navigate', fakeEvent(), GOOD, 200, 'OK');  // committed
  windows[0].webContents.emit('did-finish-load');                            // the page loaded: its window was open
  child.err('Traceback: something broke\n');                                 // its last words
  child.end(1);                                                              // it ended
  await settle();                                                            // said
  assert.equal(windows[0].destroyed, true);                                  // the page's window gone
  const said = text(windows[1].webContents.loaded[0]);         // the message's page
  assert.match(said, /ended with code 1 while its window was open[\s\S]*something broke/);
  windows[1].close();                                                        // read and closed
  await settle();                                                            // then the end
  assert.deepEqual(app.exits, [1]);                                          // non-zero
});

test('code 3 before an address: the «another runs» words, no page window, a non-zero exit', async () => {
  // Catches: an app that attaches to a backend it did not start.
  const { app, child, windows } = rig();                                     // started
  app.readyNow();                                                            // ready
  child.end(3);                                                              // another runs
  await settle();                                                            // said
  assert.equal(windows.length, 1);                                           // the message only
  assert.match(text(windows[0].webContents.loaded[0]), /Another .+ backend already runs/);
  windows[0].close();                                                        // closed
  await settle();                                                            // the end
  assert.deepEqual(app.exits, [1]);                                          // non-zero
});

test('the folder dialog\'s handler comes with the window, for its origin; a quit answers an open dialog null', async () => {
  // Catches: a bridge with no handler (the page's call would hang), one that trusts any origin, or a quit held open
  // by a dialog nobody closes.
  const { app, child, windows, handlers, dialogs } = rig({ env: { HOME: '/home/made',
    ADE_SHELL_BACKEND: '["/made/up/backend"]' } });                          // started
  assert.deepEqual(Object.keys(handlers), []);                               // nothing before the window
  app.readyNow();                                                            // ready
  child.out(`ADDRESS ${GOOD}\n`);                                            // the load
  await settle();                                                            // made
  const handler = handlers[folder.CHANNEL];                                  // installed
  const own = handler({ senderFrame: { url: 'http://127.0.0.1:41234/secret/' } }, '');  // the page asks
  assert.deepEqual(await handler({ senderFrame: { url: 'http://127.0.0.1:9/' } }, ''), { error: require('../../words').FOLDER_REFUSED });
  assert.deepEqual(dialogs, [[windows[0], { defaultPath: '/home/made', properties: ['openDirectory', 'createDirectory'] }]]);
  app.emit('window-all-closed');                                             // the app quits meanwhile
  assert.deepEqual(await own, { path: null });                               // answered
});

test('the third host: the folder dialog opens at its own home, not at the one another program\'s HOME names', async () => {
  // Catches: the home asked by the first host's rule there, where Git Bash sets HOME to a folder of its own form.
  const { app, child, handlers, dialogs } = rig({ host: 'windows', env: { HOME: '/c/other',
    USERPROFILE: 'C:\\Users\\made', ADE_SHELL_BACKEND: '["/made/up/backend"]' } });  // started
  app.readyNow();                                                            // ready
  child.out(`ADDRESS ${GOOD}\n`);                                            // the load
  await settle();                                                            // made
  handlers[folder.CHANNEL]({ senderFrame: { url: 'http://127.0.0.1:41234/secret/' } }, '');  // the page asks
  await settle();                                                            // the dialog opens one step later
  assert.equal(dialogs[0][1].defaultPath, 'C:\\Users\\made');                // the account's own
  app.emit('window-all-closed');                                             // the end
});

test('a window that cannot be made: the message and a non-zero exit, no backend left', async () => {
  // Catches: an app left with a backend and no window when making the window fails (an unhandled rejection).
  const { app, child, d, windows } = rig();                                  // started
  d.session.defaultSession.setPermissionRequestHandler = () => { throw new Error('broken'); };  // the guard fails
  app.readyNow();                                                            // ready
  child.out(`ADDRESS ${GOOD}\n`);                                            // the load
  await settle();                                                            // tried
  assert.equal(child.stdin.ended, true);                                     // the backend is being ended
  child.end(0);                                                              // it ends
  await settle();                                                            // the message
  assert.match(text(windows[windows.length - 1].webContents.loaded[0]), /window could not be made/);
  windows[windows.length - 1].close();                                       // read and closed
  await settle();                                                            // the end
  assert.deepEqual(app.exits, [1]);                                          // non-zero
});

test('started with the sandbox switched off: no backend, no page, the message (also on standard error), code 1', async () => {
  // Catches: an app that runs unsandboxed because a launcher (electron-builder's AppImage AppRun, where user namespaces
  // are refused) added the switch by itself: the rule is that the app never runs with its sandbox off.
  const { app, calls, windows, stderr } = rig({ switches: ['no-sandbox'] }); // as AppRun starts it
  assert.ok(!calls.some(([name]) => name === 'spawn'));                      // no backend
  assert.deepEqual(calls.slice(0, 6).map(([name]) => name), ['makeFolders', 'setPath', 'setPath', 'setPath', 'setPath',
    'requestSingleInstanceLock']);                                           // Electron's files still in their folder
  const words = 'cannot keep the browser\'s sandbox on this system';         // the message's core, written out here
  assert.ok(stderr.join('').includes(words), stderr.join(''));               // readable with no display
  app.readyNow();                                                            // ready
  await settle();                                                            // the message
  assert.equal(windows.length, 1);                                           // the message only: no page window
  const said = text(windows[0].webContents.loaded[0]);                       // its page
  assert.match(said, /This package of .+ cannot keep the browser's sandbox on this system/);
  assert.match(said, /The deb or the rpm package sets the sandbox up/);      // what to do
  windows[0].close();                                                        // read and closed
  app.emit('window-all-closed');                                             // as Electron says it
  await settle();                                                            // the end
  assert.deepEqual(app.exits, [1]);                                          // as every early end
});

test('started with the sandbox off on the other two hosts: refused too, in words that name no package of the first', async () => {
  // Catches: a person of either told to install a deb, or an app that runs there with no sandbox.
  for (const host of ['macos', 'windows']) {                                 // where only the person's switch does it
    const { app, calls, stderr } = rig({ host, switches: ['no-sandbox'] });  // started so
    app.readyNow();                                                          // ready
    await settle();                                                          // the message
    assert.ok(!calls.some(([name]) => name === 'spawn'), host);              // no backend
    assert.match(stderr.join(''), /started with the browser's sandbox switched off/, host);  // what happened
    assert.doesNotMatch(stderr.join(''), /\bdeb\b|\brpm\b/, host);           // nothing of the first host's
  }
});

test('started with the sandbox on: the backend starts as before, nothing on standard error', () => {
  // Catches: a refusal that bites a normal start.
  const { calls, stderr } = rig({ switches: ['ozone-platform'] });           // another switch only
  assert.ok(calls.some(([name]) => name === 'spawn'));                       // the backend started
  assert.deepEqual(stderr, []);                                              // nothing said
});

const FRESH = 'http://127.0.0.1:41234/fresh-code';                           // the backend's answer to `address`

/** A start on `host` whose first window was made, then closed by the person. */
async function closed(host) {
  const r = rig({ host });                                                   // started
  r.app.readyNow();                                                          // ready
  r.child.out(`ADDRESS ${GOOD}\n`);                                          // the load
  await settle();                                                            // made
  r.windows[0].close();                                                      // the person closes it
  r.app.emit('window-all-closed');                                           // as Electron says it
  return r;                                                                  // for the check
}

test('the first host: closing the window ends the backend, then the app', async () => {
  // Catches: the second host's life leaking onto the first, where an app with no window could not be reached again.
  const { app, child } = await closed('linux');                              // forced to the first host
  assert.equal(child.stdin.ended, true);                                     // the polite end
  child.end(0);                                                              // the clean stop
  await settle();                                                            // the quit goes on
  assert.deepEqual(app.exits, [0]);                                          // then the app
});

test('the second host: closing the window stops nothing and ends nothing', async () => {
  // Catches: the app or its backend ended with its window, where an application stays with no window open.
  const { app, child } = await closed('macos');                              // forced to the second host
  await settle();                                                            // anything under way
  assert.equal(child.stdin.ended, false);                                    // the backend runs
  assert.deepEqual(app.exits, []);                                           // and the app
});

test('the second host: activate with no window makes it again once, on a fresh address; with one, nothing', async () => {
  // Catches: no way back to a closed window, a spent address loaded again, two windows for two clicks, or the bridge's
  // handlers installed twice (Electron's `ipcMain.handle` is not asked twice for a channel; the stand-in throws).
  const { app, child, windows, handlers } = await closed('macos');           // no window
  app.emit('activate');                                                      // the dock's icon
  app.emit('activate');                                                      // again, before the answer
  assert.deepEqual(child.stdin.writes, ['address\n']);                       // one fresh address asked
  child.out(`ADDRESS ${FRESH}\n`);                                           // the answer
  await settle();                                                            // made
  assert.equal(windows.length, 2);                                           // one window more
  assert.deepEqual(pages(windows[1]), [FRESH]);                              // on the fresh address
  assert.ok(handlers[folder.CHANNEL]);                                       // the bridge kept, installed once
  app.emit('activate');                                                      // with the window open
  await settle();                                                            // anything under way
  assert.equal(windows.length, 2);                                           // nothing made
  assert.deepEqual(child.stdin.writes, ['address\n']);                       // nothing asked
});

test('the second host: activate before the first address makes no second window and asks nothing', async () => {
  // Catches: a window made again before the backend's first address, or an address asked of a backend still starting.
  const { app, child, windows } = rig({ host: 'macos' });                    // started, no address yet
  app.readyNow();                                                            // ready: the launch window
  await settle();                                                            // listening
  app.emit('activate');                                                      // the dock's icon
  windows[0].close();                                                        // even with that window closed
  app.emit('activate');                                                      // again
  await settle();                                                            // anything under way
  assert.deepEqual([windows.length, child.stdin.writes], [1, []]);           // nothing more made, nothing asked
});

test('the second host: a later address or a second launch with no window makes one window', async () => {
  // Catches: `haides` run again (its later address) or a second launch doing nothing while the window is closed.
  const asks = [(r) => r.child.out('ADDRESS http://127.0.0.1:41234/later-code\n'), (r) => r.app.emit('second-instance')];
  for (const ask of asks) {                                                  // each way it is asked
    const r = await closed('macos');                                         // no window
    ask(r);                                                                  // asked
    assert.deepEqual(r.child.stdin.writes, ['address\n']);                   // a fresh address asked
    r.child.out(`ADDRESS ${FRESH}\n`);                                       // the answer
    await settle();                                                          // made
    assert.equal(r.windows.length, 2);                                       // one window more
    assert.deepEqual(pages(r.windows[1]), [FRESH]);                          // on it
  }
});

test('the second host: a quit with no window stops the backend, then exits', async () => {
  // Catches: a backend left running when the app is quit from the dock or the keyboard with its window closed.
  const { app, child } = await closed('macos');                              // no window
  const quitting = fakeEvent();                                              // the quit, as Electron says it
  app.emit('before-quit', quitting);                                         // asked
  assert.equal(quitting.prevented, true);                                    // held until the backend has ended
  assert.equal(child.stdin.ended, true);                                     // the polite end
  child.end(0);                                                              // the clean stop
  await settle();                                                            // the quit goes on
  assert.deepEqual(app.exits, [0]);                                          // then the app
});
