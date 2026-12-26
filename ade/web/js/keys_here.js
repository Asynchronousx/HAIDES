// Where the keys go, read from the page's own state (`document.activeElement`, as the key menu reads it), never from
// `:focus-within`: a window behind another keeps its answer, as a multiplexer's active pane keeps its border. `where`
// answers `term` (the session's terminal or the loader over it, `js/pane_keys`, or the Shell tab's shell: the pane under
// the tabs has the keys), `shell` (the drawer's shell), `panel` (an open panel) or `list` (anywhere else: the list's keys
// work there, `js/keys`). `mount` writes the answer to the app's `data-keys` at each move of the focus and at each push,
// the attribute only when it changed, and beside it which element owns the keys' line when the focus is in one: a field
// with a line of its own (the new-session panel's two boxes, a rename), the Diff tab's head, a line's number in the file
// pane (`js/line_ref`), or the session switcher's box (`js/switcher`, which takes the focus while open: no line
// is lit then), the field or the buttons of the form that adds an account (`js/account_form`), or the question of
// a closing window (`js/closing`, whose border is the line while it stands). That
// element carries `data-keys-line` and the app `data-keys-own`. The quiet look lights exactly one line in the accent from
// these (accent.css), and the key menu draws its menus from the same answer (`js/keymenu`). Nothing is sent, nothing is
// decided here.
// What takes the keys for a while gives them back to where they were: `placeOf` names the place, and every panel over the
// centre has the one rule, `lend` as it opens and `giveBack` at its own Esc or button.
import { subscribe } from "./store.js";                              // every pushed state

const OWN = ".new-box, .prompt-box:not(.new-box *), .rename-field, .name-field, .account-name, .group-field, .diff-head, "
  + ".switcher, .closing, .gutter[data-line], .tb-menu-field, .tb-menu-clis, .model-find";  // those with a line of their own
let root = null;                                                     // `#app`, which carries the answer
let owner = null;                                                    // the element marked now, or null
let lent = "terminal";                                               // who had the keys as a panel opened, for `ade:focus`

/**
 * Where the keys go now.
 * @returns {string} `term`, `shell`, `panel` or `list`
 */
export function where() {
  const el = document.activeElement;                                 // where the keys go
  if (el && el.closest("#term, .pane-card, #shell-tab")) return "term";  // the widget, its loader, or the tab's shell
  if (el && el.closest("#shell")) return "shell";                    // the drawer's shell
  return el && el.closest("#panel") ? "panel" : "list";              // an open panel, or the list's keys
}

/**
 * The place whose keys `el` has, as `ade:focus` names it: the list, the drawer's shell, else what stands under the tabs.
 * @param {?Element} el what has the focus, or nothing
 * @returns {string} `list`, `shell` or `terminal`
 */
export function placeOf(el) {
  if (el && el.closest("#sessions")) return "list";                  // the list's keys
  return el && el.closest("#shell") ? "shell" : "terminal";          // the drawer's; the session, or the tab's shell
}

/**
 * A box over the page closed: the focus back to what had it before. A loader may have gone meanwhile (`js/pane_keys`):
 * the pane is asked, which gives the keys to whatever stands there now.
 * @param {?HTMLElement} el what had it, or nothing
 */
export function backTo(el) {
  if (!el || !el.isConnected || typeof el.focus !== "function") return;  // it is gone: the page's
  if (!el.closest(".pane-card")) return el.focus({ preventScroll: true });  // as it was
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // `js/main` routes it
}

/**
 * A panel opens and is about to take the keys: who has them gets them back. One opened over another keeps who had them
 * before the first.
 */
export function lend() {
  const el = document.activeElement;                                 // who has them now
  if (!el || !el.closest("#panel")) lent = placeOf(el);              // not a panel: theirs
}

/**
 * A panel closed by its own Esc or button: the keys go back to where they were as it opened (`js/main` routes it).
 */
export function giveBack() {
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: lent }));  // back
}

/**
 * Write the answer on the app's root now, at each move of the focus and at each push.
 * @param {HTMLElement} el `#app`
 */
export function mount(el) {
  root = el;                                                         // the answer's place
  for (const kind of ["focusin", "focusout"]) document.addEventListener(kind, write);  // the focus moved
  subscribe(write);                                                  // a push may move it (a card takes the widget)
  write();                                                           // as the page starts
}

/**
 * The answer written, only when it changed (a write of the same value is still a change of the page), and the
 * element that owns the line marked, the one before unmarked.
 */
function write() {
  const now = where();                                               // where the keys go
  if (root.dataset.keys !== now) root.dataset.keys = now;            // the sheets follow it
  const el = document.activeElement;                                 // where the focus is
  const own = el instanceof Element ? el.closest(OWN) : null;        // a field's own line, the Diff head, or none
  if (own === owner) return;                                         // unchanged
  if (owner) owner.removeAttribute("data-keys-line");                // the line before goes back to rest
  owner = own;                                                       // the one now
  if (own) own.setAttribute("data-keys-line", "");                   // its line lit (accent.css)
  root.toggleAttribute("data-keys-own", Boolean(own));               // the region's line left at rest
}
