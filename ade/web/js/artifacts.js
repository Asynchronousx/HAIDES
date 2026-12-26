// The pages the session in front published, on the line over it: «Artifacts 7», right after its tabs, in their type and
// colours, the number as the Diff's numbers stand beside «Diff», dim. It is drawn while there is at least one page and
// the session's CLI offers `pages` (`js/sources`: asked of the source, never of a name), and takes no room otherwise:
// with another CLI, with no page, while they are still being read (`artifacts` in `panels.pending`), with a view in the
// pane; a panel over the centre covers it as it does the tabs (centre.css). It is a button and no tab: it stands beside
// the row of tabs, never in it. Where the line is short its word gives way and the page's icon stays with the number
// (`js/whose` measures the line for both); its hint has the whole.
// A press, or ↵ on it, opens its menu under it (`js/popup_menu`), the two left edges on one line: a line for each page,
// in the pushed order, its icon, its title, the arrow of a way out at the end; more than ten scroll (menu.css). A line
// chosen sends the page's link through `open-link` (`js/link_open`): the backend checks it and hands it to the browser,
// this page fetches nothing, and what fails is said on the message line. The menu goes with the word.
// Tab in the list is the key map's (the next tab), so the way to the word by keys is Shift+Tab in the list, while no
// file is open: with one it goes to the file's numbers (`js/line_ref`), as before.
import { write } from "./aria.js";                                   // what a reader is told
import { open as openLink } from "./link_open.js";                   // the one way a link leaves the app
import * as loading from "./loading.js";                             // whether the pages are still being read
import { icon, span } from "./look.js";                              // the look's small builders
import { viewOf } from "./pane_views.js";                            // a view in the pane is nobody's session
import * as popup from "./popup_menu.js";                            // the menu itself
import { changed } from "./same.js";                                 // what was drawn last
import { offers, selectedSource } from "./sources.js";               // what the session's CLI offers
import { getState } from "./store.js";                               // the last push

const s = { el: null, count: null, open: false };                    // the word, its number; its menu

/**
 * Build the word once, not drawn until a push has pages for it.
 * @param {HTMLElement} row the row of tabs (`#tab-row`), which it follows
 */
export function mount(row) {
  s.el = span("tab tab-pages");                                      // a tab's look (centre.css)
  s.count = span("counts");                                          // its number, dim
  s.el.append(icon("app-window"), span("tab-text", "Artifacts"), s.count);  // the icon in the short form alone
  s.el.tabIndex = 0;                                                 // a stop of Tab
  s.el.hidden = true;                                                // nothing yet
  write(s.el, { role: "button", "aria-haspopup": "menu", "aria-expanded": false });  // it opens a menu
  s.el.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  s.el.addEventListener("click", () => open(false));                 // under the pointer: no line lit
  s.el.addEventListener("keydown", onKey);                           // before the page's key map
  document.addEventListener("keydown", fromList);                    // Shift+Tab in the list
  row.after(s.el);                                                   // on the line, after the tabs
}

/**
 * Draw the pushed state; called at every push: the word there or not, its number.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const { selected } = state.view;                                   // the session in front
  const theirs = selected && !viewOf(state) && offers(state, "pages", selectedSource(state));  // one that can have any
  const count = theirs && !loading.waiting(state, "artifacts") ? state.panels.artifacts.length : 0;  // 0: nothing here
  if (!changed("artifacts", [selected, count])) return;              // as drawn
  if (s.open && (!count || s.el.dataset.session !== selected)) popup.close();  // the pages of a session that left
  s.el.hidden = !count;                                              // no page: no room
  s.el.dataset.session = selected || "";                             // whose they are
  s.count.textContent = String(count);                               // how many
  const said = `${count} artifact${count === 1 ? "" : "s"}: the page${count === 1 ? "" : "s"} this session published`;
  s.el.title = said;                                                 // the whole, in the short form too
  write(s.el, { "aria-label": `Artifacts, ${count}` });              // its name, in both forms
}

/**
 * Open the menu under the word.
 * @param {boolean} keyboard by a key: its first line lit
 */
function open(keyboard) {
  const box = s.el.getBoundingClientRect();                          // where the word stands
  const gap = parseFloat(getComputedStyle(s.el).getPropertyValue("--s4")) || 0;  // under it, at the zoom
  popup.open(getState().panels.artifacts.map(line), { x: box.left, y: box.bottom + gap }, {  // left edges on one line
    keyboard, kind: "pages", name: "Artifacts", onClose: () => mark(false),
  });
  mark(true);                                                        // from now on
}

/**
 * The menu open or closed, on the word: lit while it is open.
 * @param {boolean} on it is open
 */
function mark(on) {
  s.open = on;                                                       // read at the next push
  s.el.classList.toggle("on", on);                                   // in the text's colour (centre.css)
  write(s.el, { "aria-expanded": on });                              // and to a reader
}

/**
 * One page's line: its icon (`app-window`), its title, its way out (`arrow-up-right`).
 * @param {object} page `model/state.ArtifactState`
 * @returns {object} an entry of `js/popup_menu`
 */
function line(page) {
  return { label: page.title, mark: icon("app-window"), end: icon("arrow-up-right"),  // left to right
    hint: `Opens the page in your browser: ${page.url}`, said: `${page.title}, opens in your browser`,  // no address read
    run: () => openLink(page.url) };                                 // the browser, never a fetch
}

/**
 * ↵ or Space on the word opens the menu, Esc gives the keys back to the pane; every other key is the page's (`js/keys`).
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (!["Enter", " ", "Escape"].includes(event.key)) return;         // not its own
  event.preventDefault();                                            // the key map leaves a taken key alone
  if (event.key === "Escape") return void document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));
  open(true);                                                        // its first page lit
}

/**
 * Shift+Tab in the list, with no file open: the word takes the keys, when it is drawn.
 * @param {KeyboardEvent} event the key
 */
function fromList(event) {
  if (event.key !== "Tab" || !event.shiftKey || event.ctrlKey || event.altKey || event.metaKey) return;  // that chord
  if (event.target.id !== "sessions" || getState().view.file) return;  // a field in the list; the file's numbers
  if (!s.el.getClientRects().length) return;                         // not drawn: the browser's own way
  event.preventDefault();                                            // not on to what the browser has next
  s.el.focus({ preventScroll: true });                               // ↵ opens its menu
}
