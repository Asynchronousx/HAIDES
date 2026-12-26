// How a terminal's widget follows a new grid, on the system its program runs on: read by the session's widget
// (`js/terminal`) and the shells' (`js/shell_widget`). On the third host a console of the app's own stands between the
// program and the page. It keeps rows of its own: at a new width it wraps every line again, the cursor's line too, on a
// taller grid it adds blank rows below, and from then on it names places by those rows. xterm does neither unless it is
// told. It leaves the cursor's line as it was, for the shells of the other two systems, which draw their prompt again
// by themselves at a new width, and it fetches rows from its history. A shell of the third host draws nothing again:
// the first command typed at a prompt longer than the pane stood on the prompt itself. That console comes with the app,
// the same one on every version of the system, so xterm is given no build number: with a system's own below 21376 it
// would wrap no line at all.
import { host, WINDOWS } from "./host.js";                           // the system served

export const CONSOLE = Object.freeze({ reflowCursorLine: true, windowsPty: Object.freeze({ backend: "conpty" }) });

/**
 * What the widgets are told on a system, beside their look.
 * @param {string} on the system, as `js/host` names it
 * @returns {object} options of xterm's `Terminal`; none where the program itself hears of a new grid
 */
export function consoleOptions(on) {
  return on === WINDOWS ? CONSOLE : {};                              // the other two stay as xterm is
}

/**
 * Tell a widget, once a pushed state has named the system (a widget is made before the first one).
 * @param {object} term the xterm `Terminal`
 */
export function followConsole(term) {
  for (const [name, value] of Object.entries(consoleOptions(host()))) {  // none on the other two
    if (term.options[name] !== value) term.options[name] = value;    // once: the values are always the same ones
  }
}
