// The menu of a file where it is opened, and of its head in the Diff tab: the same entries as on its line in Files, made
// by the one function that makes those (`js/files_menu.ofFile`). A right press anywhere on the open file, its name, its
// text, a picture, the words that say why it is not shown, opens it at the pointer, without «Open», since it is open; the
// Menu key and Shift+F10 open it while the keys are in the file, under what has them. With text marked in the file,
// «Copy» stands first. Ctrl+click (or Meta+click) on the name shows the file in the file manager, as on its line. A look
// (`js/peek`) has no menu, nor has a page drawn from an HTML file inside its frame, which tells nothing of a press on it:
// the name over it has one. Another file or another session closes the menu.
import { copy } from "./clipboard.js";                               // the clipboard's one module
import * as filesMenu from "./files_menu.js";                       // a file's entries; its place
import * as popup from "./popup_menu.js";                            // the menu at a point
import { getState, subscribe } from "./store.js";                    // the open file, as pushed

const KEPT = 12;                                                     // from the file's corner, when a key opens it there
const s = { region: null, body: null, on: null };                    // the pane; its lines; what the open menu is for

/**
 * Listen in the pane, and for the two keys, once. The name's click is heard here, on the pane: the name is no button.
 * @param {HTMLElement} region the pane
 * @param {HTMLElement} name the file's path, in its head
 * @param {HTMLElement} body what is scrolled
 */
export function mount(region, name, body) {
  Object.assign(s, { region, body });                                // kept
  region.addEventListener("contextmenu", (event) => {                // a right press, anywhere on it
    if (opened()) at(event, opened(), marked());                     // the open file's, never a look's
  });
  region.addEventListener("click", (event) => {                      // on the name, with Ctrl or Meta held
    if (event.target === name && opened() && (event.ctrlKey || event.metaKey)) filesMenu.showPlace(opened().path);
  });
  window.addEventListener("keydown", onKey, true);                   // before the key map (it names neither key)
  subscribe((state) => { if (s.on && s.on !== place(state)) popup.close(true); });  // its file went
}

/**
 * A head of the Diff tab drawn: a right press on it, and the two keys while it has them, open its file's menu.
 * @param {HTMLElement} el the head
 * @param {object} file `model/state.FileState`
 */
export function heading(el, file) {
  const facts = { path: file.path, views: file.two_views, mark: file.status, open: true };  // it may not be open
  el.addEventListener("contextmenu", (event) => at(event, facts, ""));  // at the pointer
  el.addEventListener("keydown", (event) => { if (filesMenu.asksMenu(event)) under(event, el, facts, ""); });  // under it
}

/**
 * The open file, as its menu needs it.
 * @returns {?{path: string, views: ?string, mark: string}} null when none is open
 */
function opened() {
  const { view: { file: path }, panels: { file, diff } } = getState();  // as pushed
  if (path === null) return null;                                    // none, or a look
  const change = diff && [...diff.first, ...diff.second].find((one) => one.path === path);  // when it is changed
  return { path, views: file && file.path === path ? file.two_views : null, mark: change ? change.status : null };
}

/**
 * The text marked in the file.
 * @returns {string} "" when there is none, or it lies elsewhere
 */
function marked() {
  const selection = window.getSelection();                           // the page's one
  const here = selection.rangeCount > 0 && selection.getRangeAt(0).intersectsNode(s.body);  // in the file
  return here ? selection.toString() : "";                           // as Ctrl+C takes it
}

/**
 * Which file of which session is open.
 * @param {object} state `model/state.State`
 * @returns {string} the two, as one text
 */
function place(state) {
  return `${state.view.selected}\n${state.view.file}`;               // compared alone
}

/**
 * Open the menu of a file.
 * @param {{path: string, views: ?string, mark: ?string, open?: boolean}} file whose it is
 * @param {string} text the marked text, or ""
 * @param {{x: number, y: number}} where the corner wanted
 * @param {boolean} keyboard opened by a key: its first entry lit
 */
function show(file, text, where, keyboard) {
  const first = text ? [{ label: "Copy", run: () => copy(text, "text copied") }, null] : [];  // before the file's own
  popup.open([...first, ...filesMenu.ofFile(file)], where, { keyboard, name: file.path, onClose: () => { s.on = null; } });
  s.on = place(getState());                                          // what closes it on a push
}

/**
 * At the pointer.
 * @param {MouseEvent} event the `contextmenu`
 * @param {object} file as `show` takes it
 * @param {string} text the marked text, or ""
 */
function at(event, file, text) {
  event.preventDefault();                                            // never the browser's menu
  show(file, text, { x: event.clientX, y: event.clientY }, false);   // where it was pressed
}

/**
 * Under what has the keys, or in the file's corner when that is the file.
 * @param {KeyboardEvent} event the key, taken
 * @param {HTMLElement} el what has the keys
 * @param {object} file as `show` takes it
 * @param {string} text the marked text, or ""
 */
function under(event, el, file, text) {
  event.preventDefault();                                            // the browser's own key
  const box = el.getBoundingClientRect(), whole = el === s.body;     // as drawn
  show(file, text, whole ? { x: box.left + KEPT, y: box.top + KEPT } : { x: box.left, y: box.bottom }, true);
}

/**
 * The Menu key or Shift+F10 while the keys are in the open file.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const el = document.activeElement;                                 // what has them
  if (!filesMenu.asksMenu(event) || !el || !s.region.contains(el) || !opened()) return;  // not ours
  under(event, el, opened(), marked());                              // the file's
}
