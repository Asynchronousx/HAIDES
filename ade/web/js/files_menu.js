// The Files rows' menu (the person: «the right click on the file tab with the canonical open file directory, open
// file, ctrl+click on the file to open the folder directly … we need to be able to give all the read the user
// needs»): read acts only, nothing that writes, moves, renames or deletes. A right press on a row opens its menu at the
// pointer (`js/popup_menu`); the Menu key and Shift+F10 open the menu of the row under the pointer, at that row's left
// edge under it, while the keys are in the lists and no field has them. The entries, by the row's kind, a rule between
// the two groups: a file (a link inside the checkout too) «Open», for one with two views «Show as text» or «Show
// formatted» (the other one, for every file of its kind, and the file opened so: `js/file_views`), «Show in the file
// manager», «Open with the default program» ‖ «Copy path», «Copy relative path»; a folder and a link leading out «Show
// in the file manager» ‖ the two copies; a deleted file «Open» ‖ the two copies. The file manager is called what the
// system calls it, «Finder» or «File Explorer» (`js/host`). «Open» is a plain click's act; «Show in the file manager»
// sends `reveal-file` and «Open with the default program» `open-default`, each with the path the
// row carries in the checkout (silent when done, a refusal or a problem said on the message line); the copies write the
// absolute path (the folder Files shows, then the row's path) or the row's path as the tree shows it, from inside the
// click or the key, and say so once. Ctrl+click (or Meta+click) on a row shows it in the file manager, a folder too (it
// does not fold). The menu holds the row's values, never its element (a push rebuilds the rows); the row keeps its band
// while its menu is open (`menu-open`, accent.css), put back on the rebuilt row by its path. A choice, the closes of
// `js/popup_menu`, another session selected, another folder shown in Files and a wheel turn over the Files list close
// it. The same entries, from the same function (`ofFile`), are those of an open file and of a head of the Diff tab
// (`js/pane_menu`). A copied path is written as the system's own programs write it (`js/host.native`).
import { sendCommand } from "./api.js";                              // the one way out
import { copy } from "./clipboard.js";                               // the clipboard's one module
import * as fileViews from "./file_views.js";                       // a file's two views: which, and the other
import { fileManager, native } from "./host.js";                     // the system's own; a path as it leaves the page
import { say } from "./keymenu.js";                                  // the page's message line
import { where } from "./keys_here.js";                              // where the keys go now
import * as popup from "./popup_menu.js";                            // the menu at a point
import { reveal as shownInFolder } from "./reveal.js";               // the one way to the file manager
import { getState, subscribe } from "./store.js";                    // the pushed state

const MARK = "menu-open";                                            // the class of the row whose menu is open
const FIELD = "input, textarea, [contenteditable], #filepane, .diff-head";  // where the Menu key is another's
const rows = new WeakMap();                                          // a drawn row → its values
const s = { openFile: null, held: null };                            // a plain click's act; the open menu's row

/**
 * Listen for the Menu key, Shift+F10 and a wheel turn over the list; follow every push.
 * @param {function(string): void} openFile a plain click's act on a file (`js/files`), handed its checkout path
 */
export function mount(openFile) {
  s.openFile = openFile;                                             // «Open» is exactly the click's act
  window.addEventListener("keydown", onKey, true);                   // before the key map (it names neither key)
  document.addEventListener("wheel", onWheel, { capture: true, passive: true });  // the list scrolled under it
  subscribe(follow);                                                 // another session, another folder
}

/**
 * A row drawn (`js/files`, at every draw): its values kept for the Menu key, its band put back when its menu is open.
 * @param {HTMLElement} el the row
 * @param {object} node `model/state.NodeState`
 */
export function row(el, node) {
  rows.set(el, values(node));                                        // read by the Menu key
  if (s.held && s.held.path === node.path) el.classList.add(MARK);   // rebuilt while its menu is open
}

/**
 * A right press on a row: its menu at the pointer, the browser's own menu kept.
 * @param {MouseEvent} event the `contextmenu`
 * @param {object} node `model/state.NodeState`
 */
export function press(event, node) {
  event.preventDefault();                                            // never the browser's menu
  openAt(values(node), { x: event.clientX, y: event.clientY }, false);  // at the pointer
}

/**
 * A click on a row: with Ctrl or Meta held, the row is shown in the file manager and the click is taken.
 * @param {MouseEvent} event the click
 * @param {object} node `model/state.NodeState`
 * @returns {boolean} true when taken (no fold, no open)
 */
export function click(event, node) {
  if (!event.ctrlKey && !event.metaKey) return false;                // a plain click: the row's own
  showPlace(node.checkout_path);                                     // as the menu's entry
  return true;                                                       // taken
}

/**
 * What the menu holds of a row: never the element.
 * @param {object} node `model/state.NodeState`
 * @returns {{path: string, checkout: string, kind: string, outside: boolean, mark: ?string, views: ?string}} its values
 */
function values(node) {
  return { path: node.path, checkout: node.checkout_path, kind: node.kind, outside: !!node.outside, mark: node.mark,
    views: node.two_views || null };                                 // the kind of a file with two views
}

/**
 * Open the menu of a row: inside the peeked bar when the bar is peeked (the peek stays while the pointer is in it).
 * @param {object} held the row's values
 * @param {{x: number, y: number}} at the corner wanted
 * @param {boolean} keyboard opened by a key: its first entry lit
 */
function openAt(held, at, keyboard) {
  const state = getState(), files = state && state.panels.files;     // the tree as pushed
  if (!files) return;                                                // nothing drawn: no row to act on
  const bar = document.getElementById("bar");                        // the left bar
  const within = bar && bar.classList.contains("peek") ? bar.getBoundingClientRect() : undefined;  // a peek's box
  popup.open(entries(held, files), at, { within, keyboard, onClose: drop, name: held.path });  // the one before
                                                                     // closes first
  s.held = { ...held, root: files.root, session: state.view.selected };  // what closes it on a push
  for (const el of document.querySelectorAll("#files .tree-line")) {   // the drawn rows
    if (el.dataset.path === held.path) el.classList.add(MARK);       // its band, while open
  }
}

/**
 * The entries of a file named by its path in the checkout alone: one that is open, or a head of the Diff tab.
 * @param {{path: string, views: ?string, mark: ?string, open?: boolean}} file its path, the kind of one with two views,
 *   how it changed; `open`: «Open» stands first (left out for the file that is open)
 * @returns {Array<?{label: string, run: function(): void}>} the entries of its line in Files; `null` is the rule
 */
export function ofFile({ path, views, mark, open }) {
  const files = getState().panels.files;                             // the folder Files shows, when it is known
  return entries({ path: files && fromFolder(path, files.base), checkout: path, kind: "file", mark, views, here: !open }, files);
}

/**
 * A path of the checkout as seen from the folder Files shows.
 * @param {string} path relative to the checkout
 * @param {string} base that folder's place in the checkout, "" at its top
 * @returns {string} relative to the folder, `../` for each step above it
 */
function fromFolder(path, base) {
  const to = path.split("/"), from = base ? base.split("/") : [];    // step by step
  let same = 0;                                                      // the steps they share
  while (same < from.length && from[same] === to[same]) same += 1;   // from the top
  return [...from.slice(same).map(() => ".."), ...to.slice(same)].join("/");  // up, then down
}

/**
 * The entries of a file or a folder, in their fixed order, with their acts bound to its values.
 * @param {object} held the row's values; `here`: it is the open file, which is not opened again
 * @param {?{root: string, top: string}} files the folder Files shows and its checkout, absolute; none: no copies
 * @returns {Array<?{label: string, run: function(): void}>} the entries; `null` is the rule
 */
function entries(held, files) {
  const own = acts(held), full = files && absolute(held, files);     // what is done with it; its absolute path
  if (!files) return own;                                            // the folder is not known: nothing to copy
  return [...own, ...(own.length ? [null] : []),                     // a rule between the two groups
    { label: "Copy path", run: () => copy(native(full), "path copied") },
    { label: "Copy relative path", run: () => copy(native(held.path), "relative path copied") }];  // the second group
}

/**
 * The absolute path of a file: under the folder Files shows as that one is written, else under the checkout.
 * @param {object} held the row's values
 * @param {{root: string, top: string}} files the two folders
 * @returns {string} its path, with `/`
 */
function absolute(held, { root, top }) {
  const [folder, path] = held.path.startsWith("../") ? [top, held.checkout] : [root, held.path];  // above it, or in it
  return folder.endsWith("/") ? folder + path : `${folder}/${path}`;  // the disk's own top ends with one
}

/**
 * The first group of the entries: what can be done with the file.
 * @param {object} held the row's values
 * @returns {Array<{label: string, run: function(): void}>} none for a deleted file that is open
 */
function acts(held) {
  const open = held.here ? []                                        // it is open
    : [{ label: "Open", key: "page:open", run: () => s.openFile(held.checkout) }];  // a plain click's act
  const shown = { label: `Show in ${fileManager()}`, run: () => showPlace(held.checkout) };  // in its folder
  if (held.mark === "deleted") return open;                          // not on disk: its diff only
  if (held.kind === "dir" || held.outside) return [shown];           // a folder, a link leading out
  const other = { label: "Open with the default program", run: () => openDefault(held.checkout) };  // the desktop's
  const view = held.views ? [{ label: fileViews.words(held.views, held.checkout), run: () => inOther(held),
    ...(held.here ? { key: "page:view" } : {}) }] : [];              // the key acts on the open file alone
  return [...open, ...view, shown, other];                           // a file, a link inside
}

/**
 * A file with two views in the one its kind is not shown in: its kind's setting, then the file opened as a plain click
 * opens it. One that stays text, and a refusal, are said and open nothing.
 * @param {object} held the row's values
 */
function inOther(held) {
  fileViews.show(held.views, held.checkout).then((done) => {         // kept first
    if (done && !held.here) s.openFile(held.checkout);               // the open one is drawn again by the push
  });
}

/**
 * `reveal-file`: the row selected in its folder by the file manager; said only when refused or not started.
 * @param {string} path the row's path in the checkout
 */
export function showPlace(path) {
  shownInFolder((more) => sendCommand("reveal-file", { path, ...more })).then(told);  // checked by the backend
}

/**
 * `open-default`: the file opened by the desktop's default program; said only when refused or not started.
 * @param {string} path the row's path in the checkout
 */
function openDefault(path) {
  sendCommand("open-default", { path }).then(told);                  // checked and opened by the backend
}

/**
 * What came back, on the message line: a refusal or a problem; a success is silent (the window that opens says it).
 * @param {{ok: boolean, result: object, error: string}} answer the backend's answer
 */
function told(answer) {
  const problem = answer.ok && answer.result ? answer.result.problem : null;  // a program that could not start
  say(answer.ok ? (problem ? problem.message : "") : answer.error);  // said, or the line cleared
}

/**
 * The menu closed, by any path: no row keeps its band.
 */
function drop() {
  s.held = null;                                                     // nothing open
  for (const el of document.querySelectorAll(`#files .tree-line.${MARK}`)) el.classList.remove(MARK);  // unmarked
}

/**
 * Whether a key asks for a menu, wherever the keys are.
 * @param {KeyboardEvent} event the key
 * @returns {boolean} the Menu key, or Shift+F10 with nothing else held
 */
export function asksMenu(event) {
  const plain = !event.ctrlKey && !event.altKey && !event.metaKey;   // no other modifier
  return event.key === "ContextMenu" || (event.key === "F10" && event.shiftKey && plain);  // the two keys
}

/**
 * The Menu key or Shift+F10 while the keys are in the lists and no field has them: the menu of the row under the
 * pointer, at its left edge under it. Anything else, or no row there: the key is not touched.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (!asksMenu(event) || s.held || where() !== "list") return;                // not ours: the terminal's, the shell's, a panel's
  const active = document.activeElement;                             // a field takes it as its own
  if (active instanceof Element && active.closest(FIELD)) return;    // a rename, the filter's line, an open file
  const el = document.querySelector("#files .tree-line:hover");      // the row under the pointer
  const held = el && el.isConnected && !el.classList.contains("cut") ? rows.get(el) : undefined;  // drawn now
  if (!held) return;                                                 // no row there: nothing
  event.preventDefault();                                            // the browser's own key
  const r = el.getBoundingClientRect();                              // the row as drawn
  openAt(held, { x: r.left, y: r.bottom }, true);                    // at its left edge, under it
}

/**
 * A wheel turn over the Files list closes the menu (its row moves away from it).
 * @param {WheelEvent} event the turn
 */
function onWheel(event) {
  if (s.held && event.target instanceof Element && event.target.closest("#files .list-body")) popup.close(true);
}

/**
 * Every push: another session selected, or another folder shown in Files, closes the menu (its values are stale).
 * @param {object} state `model/state.State`
 */
function follow(state) {
  if (!s.held) return;                                               // nothing open
  const files = state.panels.files;                                  // the tree as pushed
  if (state.view.selected !== s.held.session || !files || files.root !== s.held.root) popup.close(true);
}
