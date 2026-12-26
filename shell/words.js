'use strict';
/**
 * Every sentence a person may read from the shell, in one place. A sentence that names the product takes the name it
 * is given (`product.js`); none holds an address the backend printed (a later address may carry the page's secret in
 * its path): the shell says what KIND of thing went wrong, never the address.
 *
 * Two strings here are not the product's name: `python -m ade --stop` names the Python package `ade` (it is not
 * renamed with the product) and the environment variable of the run from source.
 */
const { MACOS, WINDOWS } = require('./host');                                // the two hosts with no deb and no rpm

const VARIABLE = 'ADE_SHELL_BACKEND';                                        // the run from source's backend command
const SOURCE_STOP = 'python -m ade --stop';                                  // the Python package's own stop
const FOLDER_OPEN = 'the folder dialog is already open';                     // the backend's own words (folder_dialog.py)
const FOLDER_FAILED = 'the folder dialog could not open';                    // the backend's own words, too
const FOLDER_REFUSED = 'only the app\'s own page may open the folder dialog';  // a sender of another origin
// The update check and its install (`updates.js`, `update_bridge.js`): none names an address or a file
const UPDATE_REFUSED = 'only the app\'s own page may ask for an update';    // a sender of another origin
const UPDATE_UNREACHABLE = 'the release feed could not be read';             // a failed check, whatever its cause
const UPDATE_NOT_CHECKED = 'no newer version was found: check for an update first';  // install before `available`
const UPDATE_NO_PAGE = 'this build names no release page to open';           // an `http:`, empty or placeholder page
const UPDATE_STALLED = 'the download stopped and was cancelled; nothing was changed';  // no progress for the bound
const UPDATE_DOWNLOAD_FAILED = 'the new version could not be downloaded; nothing was changed';  // the library failed
const UPDATE_NOT_ENTRY = 'the downloaded file is not the release\'s AppImage; nothing was changed';  // another file
const UPDATE_NOT_REPLACED = 'the new version could not replace this one; nothing was changed';  // copy or rename failed

/**
 * The kept end of the backend's standard error, under a message, or nothing.
 * @param {string} kept the last lines it wrote
 * @returns {string} a blank line and the lines, or ''
 */
function tail(kept) {
  const text = String(kept || '').trim();                                    // nothing but space is nothing
  return text ? `\n\nWhat it wrote last:\n${text}` : '';                     // under the sentence
}

/**
 * Not packaged, no backend command was named.
 * @param {string} name the product's name
 * @returns {string} the message
 */
function noCommand(name) {
  return `${name} was run from its source without a backend: set ${VARIABLE} to the backend's command, `
    + 'a JSON array of its words. Nothing was started.';                     // the one way, said
}

/**
 * Another backend of this product holds the account's runtime folder (the backend's exit code 3).
 * @param {string} name the product's name
 * @returns {string} the message
 */
function anotherRuns(name) {
  return `Another ${name} backend already runs for this account: one started from a source checkout. `
    + `${name} does not attach to a backend it did not start. End that one in its checkout, with the checkout's `
    + `own interpreter (${SOURCE_STOP}), then start ${name} again.`;        // never a bare command on the PATH
}

/**
 * The backend ended on its own, before the window or while it was open.
 * @param {string} name the product's name
 * @param {{code: ?number, signal: ?string, error: ?string, windowShown: boolean, stderr: string}} end how it ended
 * @returns {string} the message
 */
function ended(name, { code, signal, error, windowShown, stderr }) {
  const how = error ? `could not be started (${error})`                       // a missing or unrunnable file
    : signal ? `was ended by the signal ${signal}` : `ended with code ${code}`;  // its own end
  const when = windowShown ? 'while its window was open' : 'before its window opened';  // which moment
  return `${name}'s backend ${how} ${when}. ${name} closes.${tail(stderr)}`;  // and what it wrote
}

/**
 * The backend gave no first address within the bound.
 * @param {string} name the product's name
 * @param {number} seconds the bound
 * @param {string} stderr the kept end of its standard error
 * @returns {string} the message
 */
function noAddress(name, seconds, stderr) {
  return `${name}'s backend gave no address within ${seconds} s and was ended. ${name} closes.${tail(stderr)}`;
}

/**
 * The backend's first address is not its own page.
 * @param {string} name the product's name
 * @param {string} stderr the kept end of its standard error
 * @returns {string} the message
 */
function badAddress(name, stderr) {
  return `${name}'s backend gave a first address that is not its own page (http, 127.0.0.1, a port, one path `
    + `segment), so nothing was loaded and the backend was ended. ${name} closes.${tail(stderr)}`;  // never the address
}

/**
 * The process was started with the browser's sandbox switched off (electron-builder's AppImage launcher does it by
 * itself where the system refuses user namespaces): the app does not run so. On the other two hosts only the person's
 * own switch does it: there is no other package to name.
 * @param {string} name the product's name
 * @param {string} [host] the host (`host.js`); none: the first
 * @returns {string} the message
 */
function noSandbox(name, host) {
  if (host === MACOS || host === WINDOWS) return `${name} was started with the browser's sandbox switched off, and it `
    + 'does not run without it. Start it again with no such switch. Nothing was started.';
  return `This package of ${name} cannot keep the browser's sandbox on this system, and ${name} does not run without `
    + 'it. The deb or the rpm package sets the sandbox up: install one of them instead. Nothing was started.';
}

/**
 * The page's window could not be made (an error of Electron's own while guarding or making it).
 * @param {string} name the product's name
 * @returns {string} the message
 */
function noWindow(name) {
  return `${name}'s window could not be made, so its backend was ended. ${name} closes.`;
}

/**
 * The page was lost and could not be loaded again.
 * @param {string} name the product's name
 * @param {number} tries how many fresh addresses were asked for
 * @returns {string} the message
 */
function pageLost(name, tries) {
  return `${name}'s page was lost and could not be loaded again after ${tries} tries. ${name} closes.`;
}

/**
 * The update check got no answer within its bound.
 * @param {number} seconds the bound
 * @returns {string} the words
 */
function updateNoAnswer(seconds) {
  return `the release feed did not answer within ${seconds} s`;              // never its address
}

/**
 * An update put in place by `installUpdate()`: the running app goes on as it was.
 * @param {string} version the version installed
 * @returns {string} the words
 */
function updateInstalled(version) {
  return `version ${version} is installed; it runs from the app's next start`;  // nothing is restarted
}

/**
 * What a screen reader says of the sign on the app's icon.
 * @param {number} n how many sessions wait, one or more
 * @returns {string} the window title's own words, whole
 */
function needYou(n) {
  return n === 1 ? '1 session needs you' : `${n} sessions need you`;         // the number, past nine too
}

module.exports = {                                                           // read by the modules that speak
  VARIABLE, SOURCE_STOP, FOLDER_OPEN, FOLDER_FAILED, FOLDER_REFUSED,
  UPDATE_REFUSED, UPDATE_UNREACHABLE, UPDATE_NOT_CHECKED, UPDATE_NO_PAGE, UPDATE_STALLED, UPDATE_DOWNLOAD_FAILED,
  UPDATE_NOT_ENTRY, UPDATE_NOT_REPLACED,
  anotherRuns, badAddress, ended, needYou, noAddress, noCommand, noSandbox, noWindow, pageLost, updateInstalled,
  updateNoAnswer,
};
