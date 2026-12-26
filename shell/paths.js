'use strict';
/**
 * The app's folders, by the backend's own rule (`ade/adapters/env.py`, `Env.app_dirs` and `Env._xdg`): the data
 * folder is `$XDG_DATA_HOME` only when it is an ABSOLUTE path (a relative one is invalid and ignored), else
 * `<home>/.local/share`; the home is `$HOME` when it is absolute, else the account's own. Under it, `<slug>` is the
 * backend's own folder and `<slug>/shell` is Electron's (its profile, its caches, its lock, its logs and crash
 * dumps), so that nothing of Electron lands in `~/.config/<slug>`, the backend's config folder. On the second host
 * (`host.js`, given by `main.js`) the backend's folder is `<home>/Library/Application Support/<slug>`, read from no
 * `XDG_*` variable (`ade/adapters/macos/env.py`), and Electron's is `<slug>/shell` there too. On the third the home is
 * `%USERPROFILE%` (never `$HOME`, which other programs set there to a place of their own) and the backend's folder
 * `%LOCALAPPDATA%\<slug>` (never `%APPDATA%`, which goes from one machine to another), each only when it names a whole
 * place, else the account's own.
 *
 * Both folders are made with mode 0o700 when the shell makes them (the backend makes its folder so, and without
 * `$XDG_RUNTIME_DIR` its control file lives there); a folder that exists is left as it is, never tightened. The third
 * host keeps no mode: a folder made there takes the rights of `%LOCALAPPDATA%`, the person's own.
 */
const fs = require('node:fs');                                               // the folders, made
const os = require('node:os');                                               // the account's home
const path = require('node:path');                                           // a folder's parent, on this machine's disk
const { posix, win32 } = require('node:path');                               // by the host asked, whatever machine asks
const { LINUX, MACOS, WINDOWS } = require('./host');                         // the three hosts' names

const WHOLE = /^(?:[A-Za-z]:[\\/]|[\\/]{2}[^\\/?.][^\\/]*[\\/]+[^\\/])/;       // `C:\…`, `\\server\share…`: one place, whole
const SHELL = 'shell';                                                       // Electron's own folder, under the app's
const MODE = 0o700;                                                          // the owner's alone, as the backend's

/**
 * The person's home, as the backend reads it.
 * @param {Object<string, string|undefined>} env the environment
 * @param {function(): string} [account] the account's home from the password database (a check gives its own)
 * @param {string} [host] the host (`host.js`); the first host's rule when left out
 * @returns {string} `$HOME` when absolute (the third host: `%USERPROFILE%`), else the account's
 */
function homeOf(env, account = () => os.userInfo().homedir, host = LINUX) {
  const value = (host === WINDOWS ? env.USERPROFILE : env.HOME) || '';       // the usual source
  const whole = host === WINDOWS ? WHOLE.test(value) : posix.isAbsolute(value);  // one place, whatever the folder
  return whole ? value : account();                                          // never the current folder
}

/**
 * The data folder, as the backend reads it.
 * @param {Object<string, string|undefined>} env the environment
 * @param {function(): string} [account] as `homeOf`'s
 * @returns {string} `$XDG_DATA_HOME` when absolute, else `<home>/.local/share`
 */
function dataHome(env, account) {
  const value = env.XDG_DATA_HOME || '';                                     // as set
  return posix.isAbsolute(value) ? value : posix.join(homeOf(env, account), '.local', 'share');  // only absolute counts
}

/**
 * The third host's data folder, which stays on this machine.
 * @param {Object<string, string|undefined>} env the environment
 * @param {function(): string} [account] as `homeOf`'s
 * @returns {string} `%LOCALAPPDATA%` when it names a whole place, else `<home>\AppData\Local`
 */
function localData(env, account) {
  const value = env.LOCALAPPDATA || '';                                      // as set
  return WHOLE.test(value) ? value : win32.join(homeOf(env, account, WINDOWS), 'AppData', 'Local');  // its default
}

/**
 * The app's two folders.
 * @param {Object<string, string|undefined>} env the environment
 * @param {string} slug the product's slug (`product.js`)
 * @param {function(): string} [account] as `homeOf`'s
 * @param {string} [host] the host (`host.js`); the first host's rule when left out
 * @returns {{app: string, shell: string}} `<data>/<slug>` (the second host: `<home>/Library/Application Support/<slug>`,
 *   the third: `%LOCALAPPDATA%\<slug>`) and `<app>/shell`
 */
function appFolders(env, slug, account, host = LINUX) {
  if (host === WINDOWS) {                                                    // its own separator, its own variables
    const own = win32.join(localData(env, account), slug);                   // the backend's own data folder there
    return { app: own, shell: win32.join(own, SHELL) };                      // and Electron's, inside it
  }
  const support = () => posix.join(homeOf(env, account), 'Library', 'Application Support');  // the second host's base
  const app = posix.join(host === MACOS ? support() : dataHome(env, account), slug);  // the backend's own data folder
  return { app, shell: posix.join(app, SHELL) };                             // and Electron's, inside it
}

/**
 * Make the two folders where they are missing: the data folder's own parents with the default mode, the app's
 * folder and Electron's with 0o700; an existing one is left as it is.
 * @param {{app: string, shell: string}} folders `appFolders`'s answer
 * @param {object} [fsys] the file system (a check gives its own)
 */
function makeFolders(folders, fsys = fs) {
  fsys.mkdirSync(path.dirname(folders.app), { recursive: true });            // `~/.local/share`, as any program would
  for (const folder of [folders.app, folders.shell]) {                       // outermost first
    if (!fsys.existsSync(folder)) fsys.mkdirSync(folder, { mode: MODE });    // made by the shell: the owner's alone
  }
}

module.exports = { MODE, SHELL, appFolders, dataHome, homeOf, makeFolders };  // read by main.js and the checks
