// The Diff tab's touched paths that git shows no change for (`state.panels.diff.listed`: committed since, changed
// back, ignored by git, or outside this checkout), folded away at the end of the first group's index: one dim line,
// its chevron (`chevron-right` folded, `chevron-down` open, as the second group's line draws it) and
// `n touched, no change now`. A press opens it to the rows (icon and path, dim, no tag) and one dim line that says why;
// a second press folds it. Whether it is open is this page's own, as `js/diff` keeps its folds, and it folds again when
// the pushed `listed` changes. A row inside the checkout opens its file in the file pane (`panels.openFile`) and is the
// highlighted file of `o` under the pointer; a row outside it opens nothing. The folded line is no `.diff-entry`, so the
// filter (`js/diff_filter`, from twelve changed files on) never hides it; the open rows are entries it reads.
import { write } from "./aria.js";                                   // what a reader is told
import { standsAlone } from "./host.js";                             // a path outside the checkout
import { icon, kindIcon, span } from "./look.js";                     // the look's small builders
import * as panels from "./panels.js";                              // `open-file`, closing an open panel first
import { hold } from "./pointed.js";                                 // the highlighted file (`o`)

const WHY = "Touched by this session; git shows no change now: committed since, changed back, ignored by git, or "
  + "outside this checkout.";                                        // under the open rows, as worded
let open = false;                                                    // opened on this page
let openFor = "";                                                    // the pushed `listed` it was opened for

/**
 * The folded line of `listed` and, while open, its rows and the line of why; built at each draw of the index.
 * @param {string[]} listed touched paths git does not report, inside the checkout first (as pushed)
 * @returns {HTMLElement} the part, placed last in the first group's index by `js/diff`
 */
export function listedLine(listed) {
  const key = JSON.stringify(listed);                                // the list this draw is for
  if (key !== openFor) open = false;                                 // another list: folded again
  const box = div("diff-listed");                                    // the line, then the rows when open
  fill(box, listed, key);                                            // drawn
  return box;                                                        // placed by the caller
}

/**
 * Draw the part in `box`: the line, and while open the rows and the line of why. A press on the line opens or folds
 * it in place (the rest of the tab is not drawn again).
 * @param {HTMLElement} box the part
 * @param {string[]} listed the touched paths
 * @param {string} key that list, as text
 */
function fill(box, listed, key) {
  const line = div("diff-listed-line");                              // 24 px, dim, pressed to open or fold
  write(line, { role: "button", "aria-expanded": open });            // and said so
  line.append(icon(open ? "chevron-down" : "chevron-right"), span("", `${listed.length} touched, no change now`));
  line.addEventListener("click", () => {                             // this page's own choice
    open = !open;                                                    // opened, or folded
    openFor = open ? key : "";                                       // the list it is open for
    fill(box, listed, key);                                          // drawn again in place
  });
  box.replaceChildren(line, ...(open ? [...listed.map(row), div("diff-listed-why", WHY)] : []));  // folded: the line
}

/**
 * One touched path: its icon and its path, dim; inside the checkout it opens the file pane, outside nothing.
 * @param {string} name relative to the checkout, or absolute outside it
 * @returns {HTMLElement} the row
 */
function row(name) {
  const el = div("diff-entry listed");                               // dim: nothing to show
  el.append(kindIcon(""), span("path", name));                       // named, no tag: the line says why
  el.dataset.path = name;                                            // what the filter reads
  if (standsAlone(name)) return el;                                  // outside the checkout: nothing opens
  el.title = name;                                                   // the whole path, on hover
  write(el, { role: "button", "aria-label": name, "aria-description": "" });  // read as a button, once
  hold(el, name);                                                    // `o` opens it while the pointer rests here
  el.addEventListener("click", () => panels.openFile({ path: name }));  // in the file pane
  return el;                                                         // placed under the line
}

/**
 * A div with its classes and a text.
 * @param {string} cls its classes
 * @param {string} [text] its text (never HTML)
 * @returns {HTMLElement} the div
 */
function div(cls, text = "") {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by diff.css
  el.textContent = text;                                             // never HTML
  return el;                                                         // placed by the caller
}
