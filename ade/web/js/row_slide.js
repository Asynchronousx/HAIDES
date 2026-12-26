// The picture of the session list while a row, or a whole group, is held (js/row_drag): the held one lifted and carried
// up or down, the others sliding out of its way. Nothing here listens, decides or sends. No row changes place in the
// page meanwhile: the picture is made of transforms alone, so that a push goes on patching the rows' words and dots
// under it, and letting go is one drawing of the real order. How long each slide takes: js/drag_motion.
//
// With groups in the list the places are not all as far apart as the rows are tall (js/row_places). A group is carried
// as its line alone, the list closed up under it, and opens again as it settles; so is a CLI's heading, with all that is
// under it. What stands still (another heading) slides too when what is over it closes up.
import { every, namesOf } from "./group_rows.js";                    // both levels; what a block draws, by name
import { calm, CURVE, opens, own, TIMES } from "./drag_motion.js";      // the times, the curve, how far a box opens
import { drawnIn, stepping } from "./drag_landing.js";               // the rows, the lines, their ends; what steps
import { pieces, places, tops } from "./row_places.js";              // the places, and how the list stands at each

/**
 * Lift a row or a group: everything measured in one layout, the held one's look changed.
 * @param {HTMLElement} body the list's `.list-body`, scrolled or not
 * @param {object[]} blocks `group_rows.blocks`: the rows and the groups as drawn
 * @param {string} key the row's key, or the group's id
 * @returns {object} the picture: `list`, `home`, `from`, `whole` (`row_places.pieces`), `all` (every place), `now` (the
 *   index of its place), `own` (of the one it was lifted from), `tops` (each place's), `tall` (its height), `el` (it)
 */
export function lift(body, blocks, key) {
  const box = body.getBoundingClientRect(), origin = box.top - body.scrollTop;  // the rows' own coordinates
  const parts = measured(body, origin), of = (one) => parts.get(one).tall;  // each element, read before any writing
  const all = (names) => names.reduce((sum, each) => sum + of(each), 0);  // several, one under the other
  const kept = every(blocks).find((one) => one.group && one.group.id === key);  // the group that is held, or none
  const cut = pieces(blocks, key, all);                              // each piece as tall as what it draws
  const held = kept ? namesOf(kept) : [key], tall = all(held);       // what is lifted, from its top; all of it
  const [first] = namesOf(blocks[0]);                                // the list's first element
  const p = { ...cut, body, blocks, parts, held, whole: Boolean(kept), root: body.closest("#sessions"), base: parts.get(first).top,
    el: parts.get(key).el, tall: of(key), full: tall, all: places(cut.list, Boolean(kept)), open: false,
    high: parts.get(key).el.offsetHeight, wide: parts.get(key).el.offsetWidth, into: cut.from !== null, step: 0, steps: [],
    most: body.scrollHeight - body.clientHeight };                   // how far the list can be scrolled, at rest
  p.room = roomOf(p);                                                // how far the list goes with it
  p.own = p.now = p.all.findIndex((one) => one.at === p.home);       // where it was
  p.tops = tops(p.list, p.list.length, 0);                           // each piece's top without it: its top there
  p.tops = p.all.map(({ at }) => p.base + p.tops[at]);               // each place's
  if (!p.whole) p.step = stepOf(p.el);                               // before its look changes
  p.opens = opens(p.root, p.tall);                                   // how far a box opens (order.css)
  grown(p, key);                                                     // its own
  p.root.classList.add("ordering");                                  // the slides
  p.el.classList.add("held");                                        // its look
  held.slice(1).forEach((one) => parts.get(one).el.classList.add("away"));  // a group's sessions: closed up
  if (p.whole) give(p, p.now);                                       // the list closed up under its line
  return p;                                                          // held by `js/row_drag`
}

/**
 * Every element of the rows and the groups, by its name: where it stands and how much of the list it takes.
 * @param {HTMLElement} body the list's `.list-body`
 * @param {number} origin the top of the rows' own coordinates, on the screen
 * @returns {Map<string, {el: HTMLElement, top: number, tall: number, inside: boolean}>} each one
 */
function measured(body, origin) {
  return new Map(drawnIn(body).map((el) => {                         // all in one layout
    const at = el.getBoundingClientRect();                           // on the screen
    const inside = el.classList.contains("in-group");                // under a group's line as the list is drawn
    return [el.dataset.key, { el, top: at.top - origin, tall: at.height, inside }];  // in the rows' coordinates
  }));
}

/**
 * How far to the right a session's words begin under a group's line: read at the lift, for a step that is seen to glide.
 * @param {HTMLElement} el the session's row
 * @returns {number} px
 */
function stepOf(el) {
  const inside = el.classList.contains("in-group"), read = (on) => {  // as it is, and the other way
    el.classList.toggle("in-group", on);                             // written and read once each
    return parseFloat(getComputedStyle(el).paddingLeft);             // where its words begin
  };
  const step = read(true) - read(false);                             // the difference
  el.classList.toggle("in-group", inside);                           // as it was, before anything is drawn
  return step;                                                       // the sheet's (groups.css)
}

/**
 * How the box of a row, or of a group's line, opens beyond it, given to the sheet.
 * @param {object} p the picture
 * @param {string} name the element's
 */
export function grown(p, name) {
  const { el, tall } = p.parts.get(name);                            // as measured at the lift
  own(el, p.wide, tall, p.opens);                                    // all are as wide
}

/**
 * The held session under a group's line, or not: its words glide the step to the right, or back.
 * @param {object} p the picture
 * @param {boolean} into in a group
 */
export function step(p, into) {
  p.el.classList.toggle("in-group", into);                           // a push may have written it over
  if (p.into === into) return;                                       // as it was: nothing moves
  p.into = into;                                                     // from now on
  const last = p.steps[0], left = last ? last.way * (1 - (last.run.effect.getComputedTiming().progress ?? 1)) : 0;
  p.steps.forEach(({ run }) => run.cancel());                        // from where the last one is seen
  const way = (into ? -p.step : p.step) + left;                      // px, from the left or the right
  p.steps = calm() ? [] : stepping(p.el).map((one) => ({ way, run: one.animate(  // its name, its words, its sign
    [{ transform: `translateX(${way}px)` }, { transform: "none" }], { duration: TIMES.gap, easing: CURVE }) }));
}

/**
 * The part of the list that what is held may go through: by CLI its own heading's, from its line to its end.
 * @param {object} p the picture, still without its places
 * @returns {?{top: number, end: number}} in the rows' coordinates; null: the whole list
 */
function roomOf(p) {
  const [line, end] = ["top", "end"].map((edge) => p.list.find((one) => one.edge === edge));  // its heading's own two
  if (!line) return null;                                            // no heading over it
  const last = p.parts.get(end.names[0]);                            // the step under its rows
  return { top: p.parts.get(line.key).top, end: last.top + last.tall };  // as the page has them
}

/**
 * Carry the held one: its top at `top` in the rows' coordinates, at once, on whole pixels of the screen: words between
 * two of them are drawn anew at each move, and shiver.
 * @param {object} p the picture
 * @param {number} top px
 */
export function carry(p, top) {
  const by = whole(top - p.parts.get(p.held[0]).top);                // from where the page has it
  for (const key of p.held) p.parts.get(key).el.style.transform = `translateY(${by}px)`;  // all of a group
}

/**
 * Give the held one the place `now`: every other piece slides to where the list would have it.
 * @param {object} p the picture
 * @param {number} now the place's index
 */
export function give(p, now) {
  p.now = now;                                                       // its place from now on
  stand(p, tops(p.list, p.all[now].at, p.open ? p.full : p.tall));   // how the list stands there
}

/**
 * Every other piece slides to where it is said to stand.
 * @param {object} p the picture
 * @param {number[]} y each one's top, from the first one's own
 */
function stand(p, y) {
  p.list.forEach((one, i) => {                                       // each other piece
    const by = whole(p.base + y[i] - p.parts.get(one.names[0]).top);  // from where the page has it
    for (const name of one.names) p.parts.get(name).el.style.transform = by ? `translateY(${by}px)` : "";  // slid there
  });
}

/**
 * Every row but the held one under a group's line, or not, as when the picture began: a push of the new order writes the
 * rows' classes before the lines are drawn.
 * @param {object} p the picture
 */
export function kept(p) {
  for (const { el, inside } of p.parts.values()) if (el !== p.el) el.classList.toggle("in-group", inside);  // as drawn
}

/**
 * Let the held one slide onto its place (order.css), from wherever it is; a group opens again as it goes.
 * @param {object} p the picture
 */
export function settle(p) {
  p.root.classList.add("settling");                                  // its slide on
  if (p.whole) {                                                     // its sessions with it
    p.open = true;                                                   // the list makes room for all of it
    p.held.slice(1).forEach((one) => p.parts.get(one).el.classList.remove("away"));  // drawn again
    give(p, p.now);                                                  // the others
  }
  carry(p, p.tops[p.now]);                                           // exactly on the place
}

/**
 * The held one goes into a folded group: it glides to that one's line and fades (order.css), the list closed up.
 * @param {object} p the picture
 * @param {object} one the group, a piece of the list
 */
export function sink(p, one) {
  p.root.classList.add("settling");                                  // its slide on
  p.el.classList.add("joining");                                     // it goes in: nothing of it stays
  stand(p, tops(p.list, 0, 0));                                      // the others as they stand without it
  carry(p, p.base + tops(p.list, 0, 0)[p.list.findIndex((each) => each.key === one.key)]);  // onto that line
}

/**
 * End the picture: every row where the page has it, with no slide.
 * @param {object} p the picture
 */
export function drop(p) {
  p.root.classList.remove("ordering", "settling");                   // no slide from here on
  p.steps.forEach(({ run }) => run.cancel());                        // its words where they are
  p.el.classList.remove("held", "joining");                                     // its look at rest
  for (const { el } of p.parts.values()) {                           // each element
    for (const name of ["transform", "--drag-own", "--drag-in"]) el.style.removeProperty(name);  // none moved, none opened
    el.classList.remove("away");                                     // none hidden
  }
}

/**
 * A length in whole pixels of the screen.
 * @param {number} px the length
 * @returns {number} the nearest one
 */
function whole(px) {
  const dots = window.devicePixelRatio || 1;                         // of the screen, in one of the page
  return Math.round(px * dots) / dots;                               // at most half of one away
}
