'use strict';
// `shell/paths.js`: the app's folders by the backend's rule, made 0o700. Each test's first comment line says what it
// would catch.
const test = require('node:test');                                           // Node's own runner
const assert = require('node:assert/strict');                               // exact comparisons
const fs = require('node:fs');                                               // the folders made
const os = require('node:os');                                               // a temporary folder
const path = require('node:path');                                           // joined
const { appFolders, homeOf, makeFolders } = require('../../paths');          // under test
const { LINUX, MACOS, WINDOWS: THIRD } = require('../../host');              // the three hosts' names

const account = () => '/account/home';                                       // the password database's home
const SHARED = JSON.parse(fs.readFileSync(path.join(__dirname, '..', '..', '..', 'tests', 'fixtures', 'app_folders.json'),
  'utf8'));                                                                  // the cases the backend's check runs too
const unread = () => { throw new Error('the account was read'); };          // every shared case gives an absolute home
const HERE = path.sep === '\\' ? THIRD : LINUX;                             // whose rule fits this machine's own paths

/** A folder's mode, as the disk gives it. @param {string} folder a folder @returns {number} its nine bits */
const modeOf = (folder) => fs.statSync(folder).mode & 0o777;

/** What this machine's disk gives for a folder made with `mode`: the same, or one answer for all where it keeps none.
 *  @param {string} root the check's own folder @param {number} mode the mode @returns {number} its nine bits */
function kept(root, mode) {
  const probe = path.join(root, `made-with-${mode.toString(8)}`);            // a folder of its own
  fs.mkdirSync(probe);                                                       // by Node alone, nothing under test
  fs.chmodSync(probe, mode);                                                 // whatever the umask
  return modeOf(probe);                                                      // as the disk keeps it
}

/** An environment whose data folder is `data`, by whichever host's rule it is read.
 *  @param {string} home the home @param {string} data the data folder @returns {Object<string, string>} the variables */
const within = (home, data) => ({ HOME: home, XDG_DATA_HOME: data, USERPROFILE: home, LOCALAPPDATA: data });

test('the backend\'s own cases: `app` is the backend\'s data folder, `shell` inside it', () => {
  // Catches: the shell's copy of the folders' rule parting from the backend's (`ade/adapters/env.py`): the window's
  // files, its lock and its logs would land where the backend never looks.
  const cases = SHARED.cases.filter((one) => one.host === 'linux');          // today's host
  assert.ok(cases.length >= 3);                                              // the three kinds of environment
  for (const c of cases) {                                                   // each made-up home and environment
    assert.deepEqual(appFolders(c.environ, SHARED.slug, unread),
      { app: c.want.data, shell: `${c.want.data}/shell` }, c.name);          // the backend's data folder
  }
});

test('the second host\'s cases: the application support folder, no XDG variable read', () => {
  // Catches: the shell's second-host folder parting from the backend's (`ade/adapters/macos/env.py`), or an XDG
  // variable read on a host whose convention has none.
  const cases = SHARED.cases.filter((one) => one.host === MACOS);            // the second host
  assert.ok(cases.length >= 2);                                              // with and without the variables
  for (const c of cases) {                                                   // each made-up home and environment
    assert.deepEqual(appFolders(c.environ, SHARED.slug, unread, MACOS),
      { app: c.want.data, shell: `${c.want.data}/shell` }, c.name);          // the backend's data folder there
  }
  assert.deepEqual(appFolders({ HOME: '/h' }, 'made', unread, LINUX), appFolders({ HOME: '/h' }, 'made', unread));  // none: first
});

test('the third host\'s cases: the local data folder, neither HOME nor an XDG variable read', () => {
  // Catches: the window's files put in the folder that follows the person to other machines, in one that another
  // program's HOME names, or beside the current folder (a variable that names no whole place).
  const cases = SHARED.cases.filter((one) => one.host === THIRD);            // the third host
  assert.ok(cases.length >= 5);                                              // set, moved, missing, not whole, misleading
  for (const c of cases) {                                                   // each made-up home and environment
    assert.deepEqual(appFolders(c.environ, SHARED.slug, unread, THIRD),
      { app: c.want.data, shell: path.win32.join(c.want.data, 'shell') }, c.name);  // its own separator
    assert.equal(homeOf(c.environ, unread, THIRD), c.want.home, c.name);     // and the home, for the folder dialog
  }
});

test('the third host: a home that is no whole place is the account\'s; a network folder is whole', () => {
  // Catches: a home read from the current folder or the current drive; or a person whose folders lie on the network
  // sent to the account's folder, which is another one.
  for (const value of [undefined, '', 'made', 'C:made', 'C:', '\\Users\\made', '/c/Users/made', '\\\\?\\C:\\made']) {
    assert.equal(homeOf({ USERPROFILE: value, HOME: '/home/made' }, () => 'C:\\account', THIRD), 'C:\\account', String(value));
  }
  assert.equal(homeOf({ USERPROFILE: '\\\\files\\people\\made' }, unread, THIRD), '\\\\files\\people\\made');  // whole
  assert.equal(homeOf({ USERPROFILE: 'C:/Users/made' }, unread, THIRD), 'C:/Users/made');  // the other slash, as set
  assert.equal(homeOf({ USERPROFILE: 'C:\\Users\\made', HOME: '/home/made' }, unread), '/home/made');  // no host: first
});

test('a relative XDG_DATA_HOME does not count; an absolute one does', () => {
  // Catches: a shell that puts Electron's files where the backend would never look (the backend ignores it).
  assert.deepEqual(appFolders({ HOME: '/h', XDG_DATA_HOME: 'rel/data' }, 'made', account),
    { app: '/h/.local/share/made', shell: '/h/.local/share/made/shell' });
  assert.deepEqual(appFolders({ HOME: '/h', XDG_DATA_HOME: '/d' }, 'made', account), { app: '/d/made', shell: '/d/made/shell' });
  assert.equal(appFolders({ HOME: '', XDG_DATA_HOME: '' }, 'made', account).app, '/account/home/.local/share/made');
  assert.equal(appFolders({ HOME: 'rel' }, 'made', account).app, '/account/home/.local/share/made');
  assert.equal(appFolders({ HOME: 'C:\\made', XDG_DATA_HOME: 'D:\\data' }, 'made', account).app,
    '/account/home/.local/share/made');                                      // another host's whole path is none here
});

test('on empty folders both are made with mode 0o700', (t) => {
  // Catches: the backend's own folder made listable by other accounts (its control file may live there).
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'shell-paths-'));      // the check's own
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));          // removed after
  const folders = appFolders(within(root, path.join(root, 'data')), 'made', account, HERE);
  makeFolders(folders);                                                      // the first start
  assert.equal(modeOf(folders.app), kept(root, 0o700));                      // the backend's folder
  assert.equal(modeOf(folders.shell), kept(folders.app, 0o700));             // Electron's
});

test('an existing folder is left as it is, never tightened', (t) => {
  // Catches: a shell that changes the mode of a folder the person or the backend made.
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'shell-paths-'));      // the check's own
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));          // removed after
  const folders = appFolders(within(root, root), 'made', account, HERE);
  fs.mkdirSync(folders.app, { mode: 0o755 });                                // there already
  fs.chmodSync(folders.app, 0o755);                                          // whatever the umask
  makeFolders(folders);                                                      // a start
  assert.equal(modeOf(folders.app), kept(root, 0o755));                      // untouched
  assert.equal(modeOf(folders.shell), kept(root, 0o700));                    // the new one, the owner's
});
