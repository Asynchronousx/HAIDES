// The held row under the hand (js/row_drag): where its top goes, which place it has there, and the list's own scroll when
// the pointer is near an edge. The room is measured at the lift, after a push and after a scroll (`gauge`), never while
// the hand moves: reading the page's layout at each move is what makes a list stutter.
//
// `h` is the held one: `y` the pointer, `grab` where in the row it was taken, `view` the room, `ends` how far the list
// scrolls with it, `pull` how strongly the edge draws it, `frame` the scroll's next frame.
import * as hold from "./drag_hold.js";                              // what the pointer is on
import * as slide from "./row_slide.js";                             // the picture

const EDGE_PX = 36;                                                  // this near an edge, the list scrolls
const SPEED = 600;                                                   // px a second at the very edge

/**
 * The room of the list as it is now: read once, kept in `h.view`.
 * @param {object} h the held one
 */
export function gauge(h) {
  const { body } = h.picture, box = body.getBoundingClientRect();    // the list's box on the screen
  const more = body.parentElement.querySelector(".list-more");       // `… n more`, over the last line
  const full = Math.min(h.picture.most, body.scrollHeight - body.clientHeight);  // how far it can be scrolled: a box open
  if (body.scrollTop > full) body.scrollTop = full;                  // over the last row makes no list longer
  h.view = { more, full, top: box.top, bottom: box.bottom, tall: box.height, at: body.scrollTop,  // where it is scrolled
    line: more.hidden ? (h.view || { line: 0 }).line : more.getBoundingClientRect().height };  // the line's, once seen
}

/**
 * Put the held row under the pointer, inside the list and inside what is seen of it, and give it the place, or the
 * target, that the pointer is on; near an edge the list scrolls.
 * @param {object} h the held one
 * @param {{list: object, dress: function(object): void, carried: function(object): boolean}} hooks the list
 *   (`js/scroll_native`); the held one's look at a new place; whether it is still in the hand
 */
export function follow(h, hooks) {
  const p = h.picture, v = h.view, seen = v.tall - (v.more.hidden ? 0 : v.line);  // what is seen of the rows
  const hand = h.y - v.top + v.at;                                   // the pointer, in the rows' coordinates
  const inside = Math.max(v.at, Math.min(v.at + seen - p.tall, hand - h.grab));  // the row's top: in sight,
  const top = Math.max(p.tops[0], Math.min(p.tops[p.tops.length - 1], inside));  // and first of all in its range
  const floor = p.room ? Math.max(0, p.room.top) : 0;                // by CLI: no further than its heading's
  h.ends = [floor, p.room ? Math.max(floor, Math.min(v.full, p.room.end - seen)) : v.full];  // as far as the list goes
  slide.carry(p, top);                                               // there
  const now = hold.over(Math.max(v.at, Math.min(v.at + seen - 1, hand)) - p.base);  // a session, or a gap, in sight
  if (now !== p.now) { slide.give(p, now); hooks.dress(h); }         // the others make way; its pin, its group
  const over = h.y - v.top, under = v.bottom - h.y;                  // how far from each edge; beyond it: less than 0
  h.pull = over < EDGE_PX ? Math.max(0, over) / EDGE_PX - 1 : under < EDGE_PX ? 1 - Math.max(0, under) / EDGE_PX : 0;
  if (h.pull && !h.frame) scroll(h, performance.now(), v.at, hooks);  // the list comes to the row
}

/**
 * One frame of the list's scroll while the pointer is near an edge: faster the nearer it is, until the list's end.
 * @param {object} h the held one
 * @param {number} before the last frame's instant
 * @param {number} at where the list is scrolled to (a fraction the browser may round away is kept here)
 * @param {object} hooks as `follow`'s
 */
function scroll(h, before, at, hooks) {
  h.frame = requestAnimationFrame((now) => {                         // the next frame
    h.frame = 0;                                                     // drawn
    const [first, end] = h.ends;                                     // as far as it goes
    if (!hooks.carried(h) || !h.pull || (h.pull < 0 ? at <= first : at >= end)) return;  // let go, away from the edge,
                                                                     // or at the end: the next move asks again
    const gone = Math.max(0, Math.min(now - before, 50)) / 1000;     // seconds; a page that slept makes no leap
    const to = Math.max(first, Math.min(end, at + h.pull * SPEED * gone));  // that much further
    hooks.list.scrollTo(to);                                         // the place kept with it
    h.view.at = to;                                                  // known, not read
    scroll(h, now, to, hooks);                                       // asked before `follow`, which asks when none is
    follow(h, hooks);                                                // the row stays under the pointer
  });
}
