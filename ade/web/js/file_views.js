// The two views of a file (formatted, or its text: `model/file_views`): which one the page asks for, what the other is
// called, and the one act of the switch in the pane's head (`js/filepane`), a right press on the file or on its row
// (`js/files_menu`) and the key (`js/keys`): the setting of the file's kind goes to the view not shown (`file-view`),
// for every file of that kind, and the push draws the pane again. No kind is known here: the backend names it
// (`two_views` of the open file and of a row), and the setting has the same name. A file that cannot be formatted stays
// text whatever the setting says (`stays`, told by the pane): the act then changes nothing and says why. The key acts
// only while the open file has the keys: the focus inside the pane, after a press in it or Shift+Tab in the list.
// Imported, it calls nothing (it closes an import cycle through `js/keymenu`, harmless so).
import { sendCommand } from "./api.js";                              // the one way out
import { refused, say } from "./keymenu.js";                         // the page's message line
import { getState } from "./store.js";                               // the open file, the settings, as pushed

const SHOW = { formatted: "Show formatted", text: "Show as text" };  // a view → what showing it is called
const text = { path: null, why: "" };                                // the file that stays text, and why

/**
 * Whether a file is to be shown formatted: it has two views, and its kind's setting says so.
 * @param {object|null} facts `model/state.FilePaneState`
 * @returns {boolean} true: its pieces are asked for
 */
export function asked(facts) {
  return Boolean(facts && facts.two_views) && getState().settings.values[facts.two_views] === "formatted";  // pushed
}

/**
 * The pane drew a file: it stays text because it cannot be formatted, or it does not.
 * @param {string} path the file
 * @param {string} why the reason, "" for one drawn as asked
 */
export function stays(path, why) {
  Object.assign(text, { path, why });                                // the last one drawn alone
}

/**
 * Why the file `path` is shown as text although formatted was asked for.
 * @param {string} path the file
 * @returns {string} the words, "" when it is not so
 */
export function reason(path) {
  return text.path === path && text.why ? `shown as text: ${text.why}` : "";  // as the pane's own line says it
}

/**
 * The view that is not shown, of a file of `kind`.
 * @param {string} kind a kind of `model/file_views`: its setting's name
 * @param {string} path the file
 * @returns {string} `formatted` or `text`
 */
function other(kind, path) {
  const page = getState().settings.values[kind] === "formatted" && !reason(path);  // formatted is what is shown
  return page ? "text" : "formatted";                                // the one a press shows
}

/**
 * What showing that other view is called, in a menu.
 * @param {string} kind a kind of `model/file_views`
 * @param {string} path the file
 * @returns {string} «Show formatted» or «Show as text»
 */
export function words(kind, path) {
  return SHOW[other(kind, path)];                                    // one of the two
}

/**
 * Show the other view of a file, and of every file of its kind from now on; a refusal, and a file that stays text, are
 * said.
 * @param {string} kind a kind of `model/file_views`
 * @param {string} path the file
 * @returns {Promise<boolean>} whether the setting changed
 */
export async function show(kind, path) {
  const why = reason(path);                                          // it cannot be formatted
  if (why) { say(`${path}: ${why}`); return false; }                 // said again, nothing changed
  const answer = await sendCommand("file-view", { kind, value: other(kind, path) });  // named: never a second toggle
  if (!answer.ok) say(refused("file-view", answer.error));           // refused: said
  return answer.ok;                                                  // pushed to every window
}

/**
 * The open file when it has two views and the keys: the focus is inside its pane.
 * @returns {object|null} `model/state.FilePaneState`, or null
 */
export function withKeys() {
  const state = getState(), facts = state && state.view.file !== null ? state.panels.file : null;  // none in a peek
  const el = document.activeElement;                                 // where the keys go
  return facts && facts.two_views && el && el.closest("#filepane") ? facts : null;  // in its head or its body
}

/**
 * The key: the other view of the open file while it has the keys; nothing elsewhere.
 */
export function press() {
  const facts = withKeys();                                          // read at the press
  if (facts) show(facts.two_views, facts.path);                      // as the switch
}
