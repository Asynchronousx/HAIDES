// Whose page this is: the main window's, or that of one session shown in a window of its own, which the host window
// opens at the page's address with `?apart=<id>` (`shell/apart.js`). There every command names the session of that
// window and the terminal's socket is that window's own; the backend refuses such a page anything else
// (`model/apart`), so nothing typed, dropped or pressed in it reaches another session. Here too: the state
// such a page has, and which sessions are out, by the pushed state's list. Pure but for the address, read once.

const address = typeof location === "undefined" ? "" : String(location.search);  // as it was opened
const asked = /[?&]apart=([^&#]+)/.exec(address);                   // with a window's id, or not
export const id = asked ? decodeURIComponent(asked[1]) : null;      // the window's, or null: the main window's page
const its = { key: null };                                          // its session's row: it may change

/**
 * The entry of this page's window in a pushed state; from then on its commands name that session.
 * @param {object} state `model/state.State`
 * @returns {object|null} `model/state.ApartState`, or null: its session is in no window of its own
 */
export function entry(state) {
  const found = (state.apart || []).find((one) => one.id === id) || null;  // by the window, not by the row
  if (found) its.key = found.key;                                   // carried to another row, say
  return found;
}

/**
 * The address of a command or of the terminal's socket, for this page.
 * @param {string} route `command` or `term`, relative to the page
 * @returns {string} the same, of this window when it is a session's own
 */
export function scoped(route) {
  return id === null ? route : `${route}?of=${encodeURIComponent(id)}`;  // the backend's own word for it
}

/**
 * A command's arguments as this page sends them: with its session, in a session's own window.
 * @param {string} name the command
 * @param {object} args its arguments
 * @returns {object} the same, or with `session`; the scale is of every window, and names none
 */
export function speaking(name, args) {
  return id === null || name.startsWith("zoom-") ? args : { ...args, session: its.key };  // never another's
}

/**
 * The state as the page of one session has it.
 * @param {object} state `model/state.State`
 * @param {object} its `model/state.ApartState`
 * @returns {object} the same, that session selected, in its terminal, with no event
 */
export function projected(state, its) {
  return { ...state, terminal: its.terminal, events: [],            // its own pane; no notice from here
    view: { ...state.view, selected: its.key, tab: "session", file: null, agents: null } };  // nothing beside it
}

/**
 * Whether the row `key` is in a window of its own.
 * @param {object|null} state `model/state.State`
 * @param {string|null} key a row's key
 * @returns {boolean} it is
 */
export function isOut(state, key) {
  return Boolean(state && key) && (state.apart || []).some((one) => one.key === key);  // absent until the first one
}

/**
 * Whether the window of the row `key` has the keyboard: its person sees what happens there.
 * @param {object} state `model/state.State`
 * @param {string} key a row's key
 * @returns {boolean} it is out, and in front
 */
export function inFront(state, key) {
  return (state.apart || []).some((one) => one.key === key && one.front);  // as that window's page says
}
