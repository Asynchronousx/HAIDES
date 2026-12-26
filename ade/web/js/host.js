// The system whose paths and keys the backend serves, as the pushed state names it (`host`; absent on the first one),
// and a path as that system writes it. The state and every command hold a path in one form, names parted by `/`
// (`model/path_form`); only what leaves the page for another program (the clipboard, the desktop's folder dialog) is
// turned, by `native`: the twin of the backend's own, both checked on one table (`tests/fixtures/path_forms.json`).
import { getState } from "./store.js";                               // the pushed state; it imports nothing itself

export const LINUX = "linux", MACOS = "macos", WINDOWS = "windows";  // the systems, as the backend names them

const MANAGERS = { [MACOS]: "Finder", [WINDOWS]: "File Explorer" };  // where a system's own has a name people use
const DRIVE = /^[A-Za-z]:\//;                                        // `C:/`: a drive's root, in the one form

/**
 * The system served.
 * @returns {string} one of the three names; the first until the state names another
 */
export function host() {
  const state = getState();                                          // null before the first push
  return (state && state.host) || LINUX;                             // absent: the first
}

/**
 * What shows a person's files and folders, as the system served calls it, for a sentence («Show in …»).
 * @returns {string} its name on the second and the third system; on the first, where it may be any, what it is
 */
export function fileManager() {
  return MANAGERS[host()] || "the file manager";                     // Files, Dolphin, Thunar, …
}

/**
 * A path as the system's own programs write it.
 * @param {string} path in the one form
 * @param {string} [on] the system; the one served when left out
 * @returns {string} with `\` between its names on the third system, else as it is
 */
export function native(path, on = host()) {
  return on === WINDOWS ? path.replaceAll("/", "\\") : path;         // one slash turned
}

/**
 * Whether a path of a list stands alone, outside the checkout the others are relative to.
 * @param {string} path in the one form
 * @param {string} [on] the system; the one served when left out
 * @returns {boolean} it begins with a slash, or with a drive where there are drives
 */
export function standsAlone(path, on = host()) {
  return path.startsWith("/") || (on === WINDOWS && DRIVE.test(path));  // `/a`, `//server/share`; `C:/a`
}
