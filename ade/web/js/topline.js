// The one line over the session in `#tabs` (chosen on pictures; there is no top line's region), left to right:
// `panel-left-open` while the bar is not shown on this page (it brings the bar back); the tab row (`#tab-row`): the
// Session tab, whose word is the selected session's name, `Diff +n,-n` (`Diff` alone once those sums were seen on it,
// the row's `counts_seen`) and `Shell`, each a click that sends `tab`; one on the Session tab gives its terminal the keys
// (`js/pane_keys`), one on «Shell» also starts the tab's shell and asks the focus into it, `js/shell_tab`; the pane's
// `data-tab` says which is shown; after the row, while there are
// any, the pages the session published, a button and no tab (`js/artifacts`); or, while a panel takes the
// centre, the panel's title in their place (`#pane-title`, written by the panel); the spacer (room); whose the
// session is, while the app runs more than one account (`js/whose`); the marks of who is acting (`#marks`, `js/marks`)
// and the one control (`#controls`, `js/layout`). An installed layer's module puts its own nodes right after the
// spacer. With no session selected the line holds no words: the pane's card says it. While a view runs in the pane
// (`js/pane_views`: Claude Code's agent view, its login) the Session tab's word is the view's name, and it is the only
// tab when nothing is selected. Too narrow a line cuts the session's name with `…`, the Diff and Shell tabs last.
// A tab is one element for the page's life, changed in place: the word under a still pointer keeps its colour while the
// Diff's numbers change. A screen reader is given tabs and what each shows, while there is one.
import * as artifacts from "./artifacts.js";                         // the pages the session published
import { align } from "./head_caps.js";                              // the line's icons on its words' capitals
import { countsSaid } from "./aloud.js";                             // `+n,-n`, heard
import { write } from "./aria.js";                                   // what a reader is told
import * as paneKeys from "./pane_keys.js";                         // the keys of the terminal brought in front
import * as panels from "./panels.js";                              // `tab`, closing an open panel first
import { wingArrow } from "./layout.js";                             // the bar's arrow
import { counts, icon, span } from "./look.js";                      // the look's small builders
import { ask } from "./shell_tab.js";                                // the focus into the tab's shell, once drawn
import { viewName, viewOf } from "./pane_views.js";                 // a view's name in the Session tab's place
import { changed, changedIn, place } from "./same.js";               // what was drawn last; the row's own order
import * as whose from "./whose.js";                                 // whose the session in front is

const NAMES = ["session", "diff", "shell"];                          // the tabs, in their order
const els = new Map();                                               // a tab's name → its element, built once

let tabs = null;                                                     // `#tab-row`
let show = null;                                                     // the bar's way back, at the line's left end

/**
 * Build this module's part of the line inside its region, once: the bar's way back first, then the spacer.
 * @param {HTMLElement} el the region of index.html named in this file's first line (`#tabs`)
 */
export function mount(el) {
  tabs = document.getElementById("tab-row");                         // the tab row of the line
  show = wingArrow("bar", true, icon("panel-left-open"), "Show the left bar");  // the bar back, here too (narrow)
  el.prepend(show);                                                  // at the line's left end
  el.insertBefore(span("spacer"), document.getElementById("marks"));  // pushes the rest to the right
  artifacts.mount(tabs);                                             // right after the tabs, while there are any
  whose.mount(el);                                                   // right before the marks, when there is any
  const bar = document.getElementById("bar");                        // the bar, shown or hidden by `js/layout`
  new MutationObserver(drawArrow).observe(bar, { attributes: true, attributeFilter: ["hidden"] });  // on this page
  drawArrow();                                                       // as the page starts
  const caps = new ResizeObserver(() => onCapitals(el));             // before the frame is drawn
  for (const part of [el, tabs]) caps.observe(part);                 // the zoom; the words, and the font they are in
}

/**
 * The line's icons on the capitals of its words (`js/head_caps`), measured on the first tab's.
 * @param {HTMLElement} line `#tabs`
 */
function onCapitals(line) {
  const word = tabs.querySelector(".tab-text");                      // the session's name
  if (word) align(word, line);                                       // none: the figure measured last stays
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  drawArrow();                                                       // the bar as this page shows it now
  drawTabs(state);                                                   // the session's name, the tabs
  artifacts.render(state);                                           // its pages
  whose.render(state);                                               // in the room they leave
}

/**
 * The tabs of the session in front, or a view's name in their place, or nothing.
 * @param {object} state `model/state.State`
 */
function drawTabs(state) {
  const row = state.rows.find((r) => r.key === state.view.selected); // the selected row, as pushed (the follow rule)
  const view = viewName(viewOf(state));                              // a view in the pane: its name, or null
  const name = view || (row ? row.name : null);                      // the view's name, or the row's title, or none
  const sums = row && !row.counts_seen ? row.counts : null;          // seen on its Diff tab: none drawn
  if (!changed("topline.tabs", { name, tab: state.view.tab, counts: sums, row: Boolean(row) })) return;  // as drawn
  document.getElementById("pane").dataset.tab = state.view.tab;      // the Diff tab's rules key on it
  asTabs(Boolean(row || view));                                      // tabs to a reader while there is one
  const words = { session: name, diff: "Diff", shell: "Shell" };     // the session's name (or the view's) is its tab
  const there = row ? NAMES : view ? ["session"] : [];               // a view over no row: its name alone; or nothing
  place(tabs, there.map((one) => tab(one, words[one], one === state.view.tab, one === "diff" ? sums : null)));
}

/**
 * The tab row and the three parts of the pane it chooses from, as a reader is given them: a list of tabs and what each
 * shows, or nothing of the kind with no session (the pane's card stands there).
 * @param {boolean} on there is a tab
 */
function asTabs(on) {
  write(tabs, { role: on ? "tablist" : null, "aria-label": on ? "Session" : null });  // whose tabs they are
  for (const [name, word] of [["session", "Session"], ["diff", "Diff"], ["shell", "Shell"]]) {  // each part
    write(document.getElementById(`${name}-tab`), { role: on ? "tabpanel" : null, "aria-label": on ? word : null });
  }
}

/**
 * The bar's way back while the bar is not shown on this page (hidden by the view or by the narrow rule), nothing
 * otherwise.
 */
function drawArrow() {
  const hidden = document.getElementById("bar").hidden;              // as `js/layout` left it
  if (show.hidden !== !hidden) show.hidden = !hidden;                // drawn only while the bar is hidden
}

/**
 * One tab as it is now: its word, its numbers, shown or not. The element is the one made first.
 * @param {string} name one of `NAMES`
 * @param {string} text what it says
 * @param {boolean} shown its part of the pane is the one shown
 * @param {object|null} sums the first group's sums, drawn after the word in their colours; null: none
 * @returns {HTMLElement} the tab, placed by the caller
 */
function tab(name, text, shown, sums) {
  if (!els.has(name)) els.set(name, built(name));                    // the first time
  const el = els.get(name), words = el.firstChild;                   // its words, cut with … when narrow
  if (changedIn(words, [text, sums])) words.replaceChildren(text, ...(sums ? [" ", counts(sums)] : []));  // these now
  el.classList.toggle("shown", shown);                               // the shown one is lit
  write(el, { "aria-selected": shown, "aria-label": sums ? `Diff, ${countsSaid(sums)}` : null });  // and in words
  return el;
}

/**
 * A tab's element: a click sends `tab`; the session's terminal, or the tab's shell, has the keys then.
 * @param {string} name one of `NAMES`
 * @returns {HTMLElement} the tab, without its word yet
 */
function built(name) {
  const el = span(`tab tab-${name}`);                                // styled by centre.css
  el.append(span("tab-text"));                                       // its words' place
  write(el, { role: "tab", "aria-controls": `${name}-tab` });        // what it shows
  el.addEventListener("click", () => {
    const answered = panels.tab({ tab: name });                      // the shared view changes
    if (name === "session") paneKeys.toFront(answered);              // what is typed next is meant for its terminal
    if (name === "shell") answered.then((answer) => { if (answer.ok) ask(); });  // its shell started: the keys into it
  });
  return el;                                                         // filled by `tab`
}
