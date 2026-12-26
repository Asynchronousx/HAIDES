// The left bar's split between its two sections, Sessions and Files (the person's words: «adaptive resize on the
// sessions/files because having blank space seems weird … should be other than toggable, resizable»; each half of the
// bar as they grow). The page's own layout, like a scroll: no command
// and no state of the backend.
// The balance: each section takes the height its content needs (its head, what stands above its list, every row);
// while they need more than the bar has, each gets an equal share, and the room one leaves unused goes to the others in
// equal shares. A section whose list is not drawn (folded by its label, or with nothing to list) keeps its head alone.
// What room is left when every section fits goes to the last open section (the lowest one whose list is drawn), its
// rows at its top: Files with its head alone stands at the bar's bottom, at a fixed place, and Sessions with its head
// alone at the top; with no open section the room stays under the last one. The section given that room has a box
// taller than its rows: its need is then read from its rows, never from its box, until a measure sizes it to no more
// than its need; hidden meanwhile, it keeps that box, and its rows are still what is read when it is shown again (its
// box read then would take the room it once held for its need). Sizes are whole pixels.
// The dividers: the line between two sections drags; it moves room between those two only, each keeping at least its
// head and what stands above its list. The dragged split is held for the page's life, as shares of the room: a new
// window size keeps the proportions; a fold gives its room to the open sections in proportion to their shares, and the
// unfold takes it back; a section shown or hidden, a list opened that was closed at the drag, a reload, and a double
// press on a divider give the balance back. A divider next to a section whose list is not drawn does not drag. The split is measured again at the next frame after anything in the bar changed (rows,
// a fold, a section shown or hidden), after every push, and when the bar's size changes.
import { write } from "./aria.js";                                   // what a reader is told
import { subscribe } from "./store.js";                              // every push: a measure, at the next frame

const IDS = ["sessions", "files"];                                   // the sections, top to bottom
const LIST = ":scope > .rows, :scope > .tree";                        // a section's list region
const dividers = [];                                                 // the line above Files
let bar = null;                                                      // `#bar`
let held = null;                                                     // {key, weights}: a dragged split; null: the balance
let drag = null;                                                     // the drag under way
let asked = false;                                                   // a measure asked for the next frame
const roomy = new Set();                                             // the sections (ids) last sized taller than their
                                                                     // need, kept while hidden

/**
 * Put the dividers between the bar's sections and start following what changes the split, once.
 * @param {HTMLElement} el the bar (`#bar`), its two sections already mounted
 */
export function mount(el) {
  bar = el;                                                          // kept
  for (const id of IDS.slice(1)) {                                   // a divider above Files
    const line = divider();                                          // its element and its listeners
    document.getElementById(id).before(line);                        // between the sections
    dividers.push(line);                                             // in order
  }
  new ResizeObserver(ask).observe(el);                               // a new window height, a new bar width
  new MutationObserver(ask).observe(el, { subtree: true, childList: true, characterData: true, attributes: true,
    attributeFilter: ["hidden", "class"] });                         // rows, folds, sections shown or hidden
  subscribe(ask);                                                    // a push (a new font size draws no mutation)
  ask();                                                             // the first split
}

/**
 * Ask for one measure at the next frame (many changes in one frame make one measure).
 */
function ask() {
  if (asked) return;                                                 // asked already
  asked = true;                                                      // once a frame
  requestAnimationFrame(() => { asked = false; layout(); });         // after this frame's changes
}

/**
 * Measure every section, draw the dividers that stand between two shown sections, and set the shown sections' sizes:
 * the held split when there is one for these sections, else the balance.
 */
function layout() {
  if (!bar || !bar.getClientRects().length) return;                  // hidden: nothing to measure
  const parts = IDS.map((id) => part(document.getElementById(id)));  // each section as it stands
  dividers.forEach((line, i) => show(line, parts[i + 1], parts.slice(0, i + 1)));  // between two shown sections
  const shown = parts.filter((p) => p.shown);                        // the sections in the bar now
  const key = shown.map((p) => p.el.id).join();                      // which ones: a held split is theirs
  const unknown = held && shown.some((p, i) => p.open && held.weights[i] === null);  // a list closed at the drag
  if (held && (held.key !== key || unknown)) held = null;            // other sections, or one reopened: the balance
  const room = roomOf(shown);                                        // what the sections share
  const sizes = held ? sharesOf(shown, held.weights, room) : balance(shown, room);  // in whole pixels
  shown.forEach((p, i) => setSize(p.el, sizes[i]));                  // drawn
  if (held) roomy.clear();                                           // a held split: every box is read, as before
  else shown.forEach((p, i) => (sizes[i] > p.need ? roomy.add(p.el.id) : roomy.delete(p.el.id)));  // took room, or not;
                                                                     // a hidden section keeps its mark with its box
}

/**
 * One section as it stands: shown or not; whether its list is drawn (open); the height of its head and what stands
 * above its list (its floor); the height its whole content needs.
 * @param {HTMLElement} el the section
 * @returns {{el: HTMLElement, shown: boolean, open: boolean, floor: number, need: number}} in px
 */
function part(el) {
  const shown = !el.hidden && el.getClientRects().length > 0;        // in the bar's layout
  if (!shown) return { el, shown, open: false, floor: 0, need: 0 };  // takes no room
  const top = el.getBoundingClientRect().top;                        // where it starts
  const list = el.querySelector(LIST);                               // its rows' region
  const body = list && list.querySelector(":scope > .list-body");    // the rows themselves, scrolled
  const open = !!body && list.getClientRects().length > 0;           // its list drawn: not folded, something listed
  const above = (open ? list.getBoundingClientRect().top : bottomOf(el)) - top;  // the head and what is above, as drawn
  const floor = whole(above);                                        // in whole pixels
  const need = open ? whole(above + listRoom(body, roomy.has(el.id))) : floor;  // every row in view
  return { el, shown, open, floor, need };                           // as measured
}

/**
 * The height a list takes in its section, fractions kept: its whole content when the rows do not fit in its box, else
 * the box as it is drawn; in a section last sized taller than its need (it holds the room left, or held it before it
 * was hidden), the rows as they are drawn, from the box's top to the last row's end (its box is taller than its rows
 * by that room, which is not its need). The two lengths of a section
 * (what is above the list, the list) are rounded together, never each on its own: over a line half a pixel high the
 * box ends on a half pixel too, and rounded apart the two read one pixel more than the section has, so the section
 * grew by a pixel at every measure.
 * @param {HTMLElement} body the rows' box
 * @param {boolean} rows the section was last sized taller than its need: its rows are read, not its box
 * @returns {number} px
 */
function listRoom(body, rows) {
  if (body.scrollHeight > body.clientHeight) return body.scrollHeight;  // rows cut: all of them, as the browser counts
  if (!rows) return body.getBoundingClientRect().height;             // rows that fit: the box as drawn
  const pad = parseFloat(getComputedStyle(body).paddingBottom || "0");  // the box's own end under its rows
  return bottomOf(body) + pad - body.getBoundingClientRect().top;    // the room's holder: its rows, from the box's top
}

/**
 * The bottom of a section's last child in the flow (a box laid over it, as the worktree list, is not counted).
 * @param {HTMLElement} el the section
 * @returns {number} px, in the page's coordinates
 */
function bottomOf(el) {
  let bottom = el.getBoundingClientRect().top;                       // nothing in it: its top
  for (const child of el.children) {                                 // each part, in order
    if (!child.getClientRects().length) continue;                    // not drawn
    const style = getComputedStyle(child);                           // its position and margin
    if (style.position === "absolute") continue;                     // laid over the others
    bottom = Math.max(bottom, child.getBoundingClientRect().bottom + parseFloat(style.marginBottom || "0"));
  }
  return bottom;                                                     // the content's end
}

/**
 * The room the shown sections share: the height inside the bar's own padding (a peek has some above and below its
 * sections, peek.css; the bar shown has none) less the dividers drawn, in whole pixels.
 * @param {object[]} shown the shown sections
 * @returns {number} px
 */
function roomOf(shown) {
  const lines = dividers.filter((d) => !d.hidden).reduce((sum, d) => sum + d.getBoundingClientRect().height, 0);
  const { paddingTop: above, paddingBottom: under } = getComputedStyle(bar);  // in px, at any zoom
  const inner = bar.getBoundingClientRect().height - parseFloat(above) - parseFloat(under);  // where they may stand
  return Math.max(0, Math.floor(inner - lines));                     // the dividers take theirs first
}

/**
 * The balance: a section whose list is not drawn takes its floor; the open ones take what they need while that is
 * no more than an equal share of what is left, the others share the rest equally; the room still left goes to the last
 * open section (none open: it stays under the last section).
 * @param {object[]} parts the shown sections
 * @param {number} room what they share, px
 * @returns {number[]} each one's size, whole pixels
 */
function balance(parts, room) {
  const sizes = parts.map((p) => (p.open ? null : p.need));          // a closed section: its head
  let left = room - sizes.reduce((sum, s) => sum + (s || 0), 0);      // what the open ones share
  const open = parts.map((p, i) => i).filter((i) => sizes[i] === null).sort((a, b) => parts[a].need - parts[b].need);
  while (open.length && parts[open[0]].need <= left / open.length) { // the smallest fits in an equal share
    const i = open.shift();                                          // it takes what it needs
    sizes[i] = parts[i].need;                                        // its whole content
    left -= sizes[i];                                                // the rest for the others
  }
  const shares = fill(open.map(() => 1), left, open.map((i) => parts[i].floor));  // equal shares of the rest
  open.forEach((i, n) => { sizes[i] = shares[n]; });                 // placed
  const last = parts.map((p) => p.open).lastIndexOf(true);           // the lowest section whose list is drawn
  const spare = room - sizes.reduce((sum, s) => sum + s, 0);         // the room every section left
  if (last >= 0 && spare > 0) sizes[last] += spare;                  // its own: what follows it stands at the bottom
  return sizes;                                                      // whole pixels
}

/**
 * A held split: a closed section takes its floor; the open ones share the rest in proportion to their held sizes.
 * @param {object[]} parts the shown sections
 * @param {number[]} weights the held sizes, one per shown section
 * @param {number} room what they share, px
 * @returns {number[]} each one's size, whole pixels
 */
function sharesOf(parts, weights, room) {
  const sizes = parts.map((p) => (p.open ? null : p.need));          // a closed section: its head
  const left = room - sizes.reduce((sum, s) => sum + (s || 0), 0);   // what the open ones share
  const open = parts.map((p, i) => i).filter((i) => sizes[i] === null);  // the open ones
  const shares = fill(open.map((i) => weights[i]), left, open.map((i) => parts[i].floor));  // in proportion
  open.forEach((i, n) => { sizes[i] = shares[n]; });                 // placed
  return sizes;                                                      // whole pixels
}

/**
 * Split `total` in proportion to `weights`, in whole pixels that sum to it, none under its floor (a floor taken is
 * left out and the rest split again among the others).
 * @param {number[]} weights the proportions
 * @param {number} total px to split
 * @param {number[]} floors each one's least size
 * @returns {number[]} the sizes
 */
function fill(weights, total, floors) {
  const out = weights.map(() => null), all = Math.max(0, Math.floor(total));  // none placed; whole pixels
  let left = all;                                                    // not placed yet
  for (let again = true; again;) {                                   // until no share falls under its floor
    again = false;                                                   // unless one does
    const free = out.map((v, i) => i).filter((i) => out[i] === null);  // not placed yet
    const sum = free.reduce((s, i) => s + weights[i], 0) || 1;       // their proportions
    for (const i of free) {                                          // each one's share
      if (left * weights[i] / sum < floors[i]) { out[i] = floors[i]; left -= floors[i]; again = true; }  // its floor
    }
  }
  const free = out.map((v, i) => i).filter((i) => out[i] === null);  // the ones that share what is left
  const sum = free.reduce((s, i) => s + weights[i], 0) || 1;         // their proportions
  const exact = free.map((i) => Math.max(0, left) * weights[i] / sum);  // in fractions of a pixel
  free.forEach((i, n) => { out[i] = Math.floor(exact[n]); });        // whole pixels first
  let spare = Math.max(0, left) - free.reduce((s, i) => s + out[i], 0);  // the pixels the rounding left
  const order = free.map((i, n) => n).sort((a, b) => (exact[b] % 1) - (exact[a] % 1) || a - b);  // largest rest first
  for (const n of order) { if (spare <= 0) break; out[free[n]] += 1; spare -= 1; }  // one each
  return out;                                                        // summing to the total
}

/**
 * Draw one divider: shown when its section is shown and a section above it is; it drags only between two open lists.
 * @param {HTMLElement} line the divider
 * @param {object} below the section under it
 * @param {object[]} above the sections over it
 */
function show(line, below, above) {
  const on = below.shown && above.some((p) => p.shown);              // between two shown sections
  if (line.hidden !== !on) line.hidden = !on;                        // a write only when it changes
  const over = [...above].reverse().find((p) => p.shown);            // the section right above it
  const fixed = !on || !below.open || !over.open;                    // a side with no list: nothing to move
  if (line.classList.contains("fixed") !== fixed) line.classList.toggle("fixed", fixed);  // its grip and cursor
}

/**
 * Set a section's size, only when it changes.
 * @param {HTMLElement} el the section
 * @param {number} px its height
 */
function setSize(el, px) {
  const flex = `0 0 ${px}px`;                                        // that height exactly
  if (el.style.flex !== flex) el.style.flex = flex;                  // a write only when it changes
}

/**
 * A length rounded up to a whole pixel (a fraction from the line height is never cut off).
 * @param {number} px a measured length
 * @returns {number} whole pixels
 */
function whole(px) {
  return Math.ceil(px - 0.01);                                       // a rounding error is not a pixel more
}

/**
 * One divider: the line, a grip in its middle; a press drags, a double press gives the balance back.
 * @returns {HTMLElement} the divider
 */
function divider() {
  const line = document.createElement("div");                        // the line between two sections
  line.className = "bar-divider";                                    // bar.css
  write(line, { role: "separator", "aria-orientation": "horizontal",  // read as one, between sections stacked
    "aria-label": "Room between these two sections" });              // its name; the hint after it
  line.title = "Drag to move room between these two sections; a double press balances the bar again";  // its hint
  line.append(Object.assign(document.createElement("span"), { className: "grip" }));  // the grip
  line.addEventListener("pointerdown", (ev) => start(ev, line));     // a drag begins
  line.addEventListener("pointermove", moved);                       // it follows the pointer
  line.addEventListener("pointerup", end);                           // it ends
  line.addEventListener("pointercancel", end);                       // or is taken away
  line.addEventListener("dblclick", () => { held = null; layout(); });  // the balance back
  return line;                                                       // placed by `mount`
}

/**
 * A press on a divider between two open lists: the sizes now are where the drag starts (any room left under the last
 * section counted in the last open one's, so nothing moves at the press).
 * @param {PointerEvent} ev the press
 * @param {HTMLElement} line the divider pressed
 */
function start(ev, line) {
  if (ev.button !== 0 || line.classList.contains("fixed")) return;   // the main button, between two lists
  const shown = IDS.map((id) => part(document.getElementById(id))).filter((p) => p.shown);  // as they stand
  const below = shown.findIndex((p) => p.el === line.nextElementSibling);  // the section under the line
  if (below < 1) return;                                             // none above it: nothing to move
  const sizes = shown.map((p) => Math.round(p.el.getBoundingClientRect().height));  // as drawn
  const last = shown.map((p) => p.open).lastIndexOf(true);           // the last open section
  sizes[last] += Math.max(0, roomOf(shown) - sizes.reduce((s, v) => s + v, 0));  // the room under it, its own
  drag = { line, y: ev.clientY, above: below - 1, below, sizes, key: shown.map((p) => p.el.id).join(),
    floors: shown.map((p) => p.floor), open: shown.map((p) => p.open) };  // where it starts
  ev.preventDefault();                                               // no text selected meanwhile
  line.setPointerCapture(ev.pointerId);                              // the moves come here, wherever the pointer is
  line.classList.add("dragging");                                    // the line drawn as hovered meanwhile
}

/**
 * The pointer moved while dragging: the room moves between the two sections, each kept at its floor or more; the
 * split is held from now on.
 * @param {PointerEvent} ev the move
 */
function moved(ev) {
  if (!drag) return;                                                 // no drag under way
  const { above, below, floors } = drag, sizes = drag.sizes.slice();  // the sizes at the press
  const pair = sizes[above] + sizes[below];                          // the room the two share
  const want = sizes[above] + Math.round(ev.clientY - drag.y);       // the upper one's new size
  sizes[above] = Math.max(floors[above], Math.min(pair - floors[below], want));  // within both floors
  sizes[below] = pair - sizes[above];                                // the lower one takes the rest
  held = { key: drag.key, weights: sizes.map((v, i) => (drag.open[i] ? v : null)) };  // held for the page's life;
                                                                     // a list closed now has no share yet
  layout();                                                          // drawn at once
}

/**
 * The drag ends (released or taken away): the split stays as dragged.
 */
function end() {
  if (!drag) return;                                                 // none under way
  drag.line.classList.remove("dragging");                            // drawn as at rest
  drag = null;                                                       // ended
}
