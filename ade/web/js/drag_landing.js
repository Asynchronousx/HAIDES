// What is seen after a drop (js/row_drag): the list is drawn in its real order at once, and each row glides there from
// where it was seen, all of them together, on one curve (js/drag_motion): the dropped session and the one it was let go
// on into their new group, the rows under them down by its line, the line itself coming up in its place. The ground that
// the dropped one and its target had goes with them and fades (order.css). Made of `transform` and `opacity` alone.
//
// A push that comes meanwhile draws the list again: it is measured in its places (`pause`), and the movement goes on from
// the same instant; from where the rows are seen, when their places are others now.
import { calm, CURVE, TIMES } from "./drag_motion.js";               // how long, and how

const s = { runs: [], ways: new Map(), goals: new Map(), lands: [] };  // what runs; each one's way; where each one goes;
                                                                     // who has a ground

/**
 * Where each element is seen now, by name, and the ground of the one that is held and of its target.
 * @param {HTMLElement} body the list's `.list-body`
 * @param {number} [by] how far a box is open, px
 * @returns {Map<string, {top: number, left: number, ground: ?{fill: string, from: string}, held: boolean}>} on the screen
 */
export function stood(body, by = 0) {
  return new Map(drawnIn(body).map((el) => {                         // slid or carried
    return [el.dataset.key, { ...at(el), ground: groundOf(el, by), held: el.classList.contains("held") }];  // over others
  }));
}

/**
 * The ground of the held one or of its target, and how large it is beside its row.
 * @param {HTMLElement} el any element of the list
 * @param {number} by how far a box is open, px
 * @returns {?{fill: string, from: string}} its colour, its `scale`; null: it has none
 */
function groundOf(el, by) {
  if (!el.matches(".held, .to-group")) return null;                  // at rest
  const way = el.matches(".to-group") ? by : el.matches(".goes") ? -by : 0;  // open, taken in, or as the row
  const [wide, tall] = [el.offsetWidth, el.offsetHeight];            // the row's
  return { fill: getComputedStyle(el, "::before").backgroundColor, from: `${1 + 2 * way / wide} ${1 + 2 * way / tall}` };
}

/**
 * Where an element is seen, and where its words begin: under a group's line they stand a step to the right.
 * @param {HTMLElement} el a row, a group's line or its end
 * @returns {{top: number, left: number}} px on the screen
 */
function at(el) {
  const name = el.querySelector(".name");                            // a session's
  return { top: el.getBoundingClientRect().top, left: name ? name.getBoundingClientRect().left : 0 };  // a line has none
}

/**
 * Glide what is drawn from where it stood to where it stands; a group's line that was not there comes up. For a person who
 * asked for less motion only the grounds fade.
 * @param {HTMLElement} body the list's `.list-body`, drawn
 * @param {Map} from `stood`'s, or `pause`'s
 * @param {boolean} all false: a plain move, whose rows stand where they were shown, whatever another window moved
 */
export function glide(body, from, all) {
  rest();                                                            // one drop at a time
  const els = drawnIn(body), goals = new Map(els.map((el) => [el.dataset.key, at(el)]));  // read before any writing
  const same = Number.isFinite(from.past) && goals.size === from.goals.size  // a push that moved nothing
    && [...goals].every(([key, goal]) => from.goals.has(key) && Math.abs(from.goals.get(key).top - goal.top) < 0.5);
  if (!same) s.ways = new Map(els.map((el) => [el.dataset.key, way(el, from.get(el.dataset.key), goals.get(el.dataset.key), all)]));
  s.goals = goals;                                                   // for the next push
  if (!from.goals) for (const el of els) lands(el, (from.get(el.dataset.key) || {}).ground, all);  // once a drop
  for (const el of els) run(el, s.ways.get(el.dataset.key), all);    // each one
  if (same) for (const one of s.runs) one.startTime = from.past;     // begun when they were
}

/**
 * How one element goes.
 * @param {HTMLElement} el it
 * @param {object|undefined} was `stood`'s; undefined: not there before
 * @param {{top: number, left: number}} goal where it stands
 * @param {boolean} all as `glide`'s
 * @returns {object} px down and to the right that it comes from, whether it is new, or goes over the others
 */
function way(el, was, goal, all) {
  if (!was) return { fresh: all && el.matches(".group-line") };      // the line of the group just made
  return { down: all ? was.top - goal.top : 0, right: all && was.left ? was.left - goal.left : 0,  // a plain move: none
    held: was.held };                                                // over the others
}

/**
 * A ground that goes with its row and fades: the sheet's (order.css), so that a push meanwhile does not touch it.
 * @param {HTMLElement} el the row, or a group's line
 * @param {?{fill: string, from: string}} ground `groundOf`'s
 * @param {boolean} all with the whole movement; false: only a moment
 */
function lands(el, ground, all) {
  if (!ground) return;                                               // it had none
  el.style.setProperty("--lands-ground", ground.fill);               // its colour
  el.style.setProperty("--lands-from", ground.from);                 // its size
  el.dataset.lands = all ? "join" : "move";                          // no class: a push writes those
  s.lands.push(el);                                                  // until the next lift
}

/**
 * No ground is on its way any more.
 */
export function bare() {
  for (const el of s.lands.splice(0)) {                              // each that had one
    delete el.dataset.lands;                                         // as the list has it
    for (const name of ["--lands-ground", "--lands-from"]) el.style.removeProperty(name);
  }
}

/**
 * Start one element's movement; nothing moves for a person who asked for less motion.
 * @param {HTMLElement} el it
 * @param {object} one `way`'s
 * @param {boolean} all both glide
 */
function run(el, { down = 0, right = 0, held, fresh }, all) {
  if (calm()) return;                                                // colours only
  const go = (it, frames) => s.runs.push(it.animate(frames, { duration: TIMES.join, easing: CURVE }));  // one of them
  if (held && all) go(el, [{ zIndex: 1 }, { zIndex: 1 }]);           // over the ones it passes
  if (fresh) go(el, [{ opacity: 0 }, { opacity: 1 }]);               // it comes up where its first session leaves
  if (Math.abs(down) >= 0.5) go(el, [{ transform: `translateY(${down}px)` }, { transform: "none" }]);  // to its place
  if (Math.abs(right) >= 0.5) for (const one of stepping(el)) {      // its words and its sign, the step to the right
    go(one, [{ transform: `translateX(${right}px)` }, { transform: "none" }]);  // each of them
  }
}

/**
 * Whether the last drop's rows are still on their way.
 * @returns {boolean} true: they are seen where they do not stand
 */
export function moving() {
  return s.runs.some((one) => one.playState !== "finished");         // one of them is enough
}

/**
 * The list is about to be drawn again while they move: their places at once, and from where to go on.
 * @param {HTMLElement} body the list's `.list-body`
 * @returns {Map} `stood`'s, with when they set off (`past`; null: not yet) and the places (`goals`) they were going to
 */
export function pause(body) {
  const from = stood(body);                                          // as seen now
  from.past = (s.runs.find((one) => one.startTime !== null) || { startTime: null }).startTime;  // when they set off
  from.goals = s.goals;                                              // and where they went
  rest();                                                            // the list measures them in their places
  return from;                                                       // for `glide`
}

/**
 * The last drop's rows in their places at once: a new lift measures them there, and so does the list.
 */
export function rest() {
  s.runs.forEach((one) => one.finish());                             // over already: nothing
  s.runs = [];                                                       // none runs
}

/**
 * What of a session's row stands a step to the right under a group's line: its name, its second line's words, its CLI's
 * sign, each by itself (the sign is placed by the row, and would be by a line that moves). The dot and the counts stay.
 * @param {HTMLElement} el the row
 * @returns {HTMLElement[]} the parts
 */
export function stepping(el) {
  return [...el.querySelectorAll(":scope > .line > :is(.name, .where, .cli-sign)")];  // two or three
}

/**
 * The rows, the groups' lines and their ends.
 * @param {HTMLElement} body the list's `.list-body`
 * @returns {HTMLElement[]} from the top
 */
export function drawnIn(body) {
  return [...body.children].filter((el) => el.matches(".row[data-key], .group-line, .group-end"));  // as drawn
}
