// A JSON file laid out (`model/views/branches`): a line a value, each branch (`{…}`, `[…]`) folded or opened by a press on
// its line, by ↵ or Space, by ← and →; ↑ and ↓ go from branch to branch, and scroll where none is in sight. A long
// file starts with its first two levels open. The lines are made as they come into sight (`js/as_seen`). A value is the
// file's own words, never worked out.
import { asSeen } from "./as_seen.js";                               // lines as they come into sight
import { write } from "./aria.js";                                   // what a reader is told
import { div } from "./diff.js";                                     // the small builder
import { inSight } from "./in_sight.js";                             // a line that is on the screen
import { coloured, icon, span } from "./look.js";                    // the look's small builders

const STEP = 200;                                                    // lines made at a time
const LONG = 400;                                                    // a file of more lines starts folded …
const OPEN = 2;                                                      // … from this level on
const [DEPTH, KEY, CLASS, TEXT, LINE, END, SIZE] = [0, 1, 2, 3, 4, 5, 6];  // what a line is, in the backend's order
const MOVES = { ArrowDown: 1, ArrowUp: -1 };                         // to another branch

/**
 * The numbers of the lines to be seen: every one but those inside a folded branch, whose end goes with them.
 * @param {Array<Array>} lines the file's
 * @param {Set<number>} folded the branches that are
 * @returns {number[]} in order
 */
function seenOf(lines, folded) {
  const out = [];                                                    // in order
  for (let i = 0; i < lines.length; i += 1) {                        // from the top
    out.push(i);                                                     // this one
    if (folded.has(i)) i = lines[i][END];                            // what it holds is passed over
  }
  return out;                                                        // drawn
}

/**
 * One line: its fold mark, its name, its value; a folded branch with its end and how many values it holds.
 * @param {Array<Array>} lines the file's
 * @param {number} i which
 * @param {boolean} shut folded
 * @returns {HTMLElement} the line
 */
function lineOf(lines, i, shut) {
  const one = lines[i], branch = one[END] > 0, el = div("dline branch-line");  // as a file's line
  el.dataset.line = one[LINE];                                       // where the text has it
  el.style.paddingLeft = `${2 * one[DEPTH]}ch`;                      // two characters a level
  const mark = span("fold-mark");                                    // the chevron's column, empty for a value
  if (branch) mark.append(icon(shut ? "chevron-right" : "chevron-down"));  // folded, or open
  el.append(mark);                                                   // first
  if (one[KEY]) el.append(span("syn-name", one[KEY]), ": ");         // its name
  coloured(el, [[one[CLASS], one[TEXT]]]);                           // its value, or its bracket
  if (shut) el.append(` … ${lines[one[END]][TEXT]}`, span("branch-size", `  ${one[SIZE]}`));  // its end, on this line
  write(el, { role: "treeitem", "aria-level": one[DEPTH] + 1, "aria-expanded": branch ? !shut : null });  // to a reader
  if (branch) { el.dataset.branch = i; el.tabIndex = -1; }           // it can be pressed, and take the keys
  return el;                                                         // placed by the caller
}

/**
 * Draw the file into `el`.
 * @param {HTMLElement} el where it goes
 * @param {{result: {data: {lines: Array<Array>}, more: boolean}}} answer `model/views/branches.make`'s
 * @param {{body: HTMLElement, toText: function(): void}} pane what scrolls; the file's text
 * @returns {{reach: function(number): void}} the lines made up to a line of the file
 */
export function draw(el, answer, { body, toText }) {
  const { data: { lines }, more } = answer.result, holder = div("branches");  // the file's lines; where they go
  const long = lines.length > LONG;                                  // folded from the start
  const folded = new Set(long ? lines.keys().filter((i) => lines[i][END] && lines[i][DEPTH] >= OPEN) : []);  // these
  let seen = null, order = [];                                       // the lines made; those to be seen
  const fill = (upTo) => {                                           // from the top, as folded now
    order = seenOf(lines, folded);                                   // what is seen
    holder.replaceChildren();                                        // drawn again
    if (seen) seen.end.remove();                                     // the last drawing's end
    seen = asSeen(holder, body, { count: order.length, step: STEP, make: (i) => lineOf(lines, order[i], folded.has(order[i])) });
    holder.after(seen.end);                                          // under the lines
    seen.reach(upTo);                                                // no fewer than before
    const first = holder.querySelector("[data-branch]");             // Tab's stop
    if (first) first.tabIndex = 0;                                   // one for the whole file
  };
  const turn = (line, shut) => {                                     // a branch the other way
    const i = Number(line.dataset.branch), had = line.contains(document.activeElement);  // which; whether it has the keys
    if (shut) folded.add(i); else folded.delete(i);                  // from now on
    fill(seen.drawn());                                              // drawn so; the pane stays where it is scrolled
    if (had) take(holder.querySelector(`[data-branch="${i}"]`));     // the keys stay on it
  };
  holder.addEventListener("click", ({ target }) => {                 // a press
    const line = target.closest("[data-branch]");                    // on a branch's line
    if (line && getSelection().isCollapsed) turn(line, !folded.has(Number(line.dataset.branch)));  // no text was selected
  });
  holder.addEventListener("keydown", (event) => onKey(event, folded, turn));  // a branch with the keys
  write(holder, { role: "tree", "aria-label": "JSON" });             // one thing, to a reader
  el.append(holder);                                                 // the lines
  fill(0);                                                           // the first ones
  if (more) el.append(theRest(toText));                              // the text has it whole
  return { alone: true, reach: (line) => seen.reach(order.findLastIndex((i) => lines[i][LINE] <= line) + STEP) };  // and under it
}

/**
 * The line under a file that is not laid out whole.
 * @param {function(): void} toText shows the file's text
 * @returns {HTMLElement} the line, pressable
 */
function theRest(toText) {
  const el = div("diff-page", "… more: show the text");              // as under a Markdown file
  el.setAttribute("role", "button");                                 // read as one
  el.addEventListener("click", toText);                              // pressed
  return el;                                                         // placed by the caller
}

/**
 * The keys given to a branch's line, Tab's stop from then on.
 * @param {HTMLElement|null} line the line
 */
function take(line) {
  if (!line) return;                                                 // none that way
  for (const old of line.parentNode.querySelectorAll('[tabindex="0"]')) old.tabIndex = -1;  // the last stop
  line.tabIndex = 0;                                                 // this one
  line.focus();                                                      // scrolled into view by the browser
}

/**
 * A key on a branch's line; any other key, and a chord, is the page's.
 * @param {KeyboardEvent} event the key
 * @param {Set<number>} folded the branches that are
 * @param {function(HTMLElement, boolean): void} turn folds a line's branch, or opens it
 */
function onKey(event, folded, turn) {
  const line = event.target.closest("[data-branch]"), { key } = event;  // whose key it is
  const press = key === "Enter" || key === " ", side = key === "ArrowLeft" || key === "ArrowRight";  // what it asks
  if (!line || event.ctrlKey || event.altKey || event.metaKey || !(press || side || MOVES[key])) return;  // not here
  if (MOVES[key]) return move(event, line, MOVES[key]);              // along the file
  event.preventDefault();                                            // taken: neither scrolled nor mapped
  const shut = folded.has(Number(line.dataset.branch)), to = press ? !shut : key === "ArrowLeft";  // as it is; as asked
  if (to !== shut && !event.repeat) turn(line, to);                  // folded or opened, once
}

/**
 * ↓ or ↑ on a branch's line: to the next branch that way that is in sight. With none the browser scrolls the file, so
 * that the values between two branches are read on the way.
 * @param {KeyboardEvent} event the key
 * @param {HTMLElement} line the branch that has the keys
 * @param {number} by one on, or one back
 */
function move(event, line, by) {
  const all = [...line.parentNode.querySelectorAll("[data-branch]")], at = all.indexOf(line);  // those drawn; this one
  const that = by > 0 ? all.slice(at + 1) : all.slice(0, at).reverse();  // the others that way, the nearest first
  const next = that.find((one) => inSight(one, line.closest(".file-body")));  // it may have been scrolled away itself
  event.stopPropagation();                                           // never the list's
  if (!next) return;                                                 // scrolled by the browser
  event.preventDefault();                                            // taken
  take(next);
}
