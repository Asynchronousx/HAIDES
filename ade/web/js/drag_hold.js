// A session held over another, to put the two in a group. The whole box of the other row is the target: it lights at
// once, as one box, and does not move while the pointer is on it; letting go there makes the group, with no waiting. The
// order changes only at the gap between two rows (js/row_over). A folded group's line, an open one's and the sessions
// under it are targets too: the way into that group. A group that is held is never put in another.
import { spot } from "./row_over.js";                                // where the pointer is
import * as slide from "./row_slide.js";                             // the picture
import { getState } from "./store.js";                               // the names, and who can be grouped
import { tell } from "./told.js";                                    // the line a screen reader hears

const s = { p: null, one: null, words: null, named: new Set() };     // the picture; its target, and what is said of it

/**
 * A row was lifted.
 * @param {object} picture `row_slide.lift`'s
 * @returns {boolean} whether there is anybody it can be grouped with
 */
export function begin(picture) {
  end();                                                             // nothing of the one before
  s.p = picture;                                                     // what is held
  s.named = new Set(getState().rows.filter((row) => row.session_id).map((row) => row.key));  // those a group can hold
  return picture.list.some(mate);                                    // none: nothing to say
}

/**
 * It is let go, or put back: no target, nothing lit.
 */
export function end() {
  dark();                                                            // the target at rest
  s.p = null;                                                        // nothing held
}

/**
 * The pointer moved, or the list under it: the target lit, or the place the held one has from now on.
 * @param {number} y the pointer, in px from the first piece's own top
 * @returns {number} the index of the place whose room is open
 */
export function over(y) {
  const { one, place } = spot(s.p, s.p.now, y, mate);                // a row, or a gap
  if (!one) dark();                                                  // no target at a gap: the rows make way at once
  else if (!s.one || s.one.key !== one.key) { dark(); light(one); }  // another session, or a group: that one, at once
  return place;                                                      // beside a target the rows stand still
}

/**
 * What letting go here does, when it makes or joins a group.
 * @returns {?object} the piece of the list the held row goes with, or null: a move
 */
export function ready() {
  return s.one;                                                      // lit: ready
}

/**
 * The looks put back after a push wrote the rows' classes.
 */
export function dress() {
  if (!s.one) return;                                                // nothing lit
  s.p.parts.get(s.one.names[0]).el.classList.add("to-group");        // the target
  s.p.el.classList.add("goes");                                      // its second line gives way to what will be done
}

/**
 * Whether the held session can go with a piece: a loose session that names a conversation, or a group that is not its own.
 * @param {object} one the piece
 * @returns {boolean} it is a target
 */
function mate(one) {
  if (s.p.whole) return false;                                       // a group is never put in another
  if (one.kind === "row") return s.named.has(one.key);               // a loose session
  return ["fold", "line", "in"].includes(one.kind) && one.group !== s.p.from;  // a group's line, or one of its sessions
}

/**
 * A target: lit, and the held row says what letting go does.
 * @param {object} one the piece
 */
function light(one) {
  const { rows, groups = [] } = getState(), lone = one.kind === "row";  // as listed now
  const it = lone ? rows.find((row) => row.key === one.key) : groups.find((group) => group.id === one.group);  // who
  if (!it) return;                                                   // gone meanwhile
  s.one = one;                                                       // lit
  slide.grown(s.p, one.names[0]);                                    // how its box opens
  s.words = document.createElement("span");                         // in place of the second line
  s.words.className = "goes-words";                                  // order.css
  s.words.textContent = `${lone ? "group with" : "into"} «${it.name}»`;  // what letting go does
  s.p.el.lastElementChild.append(s.words);                           // the row's second line
  dress();                                                           // both of them
  tell(s.words.textContent);                                         // heard
}

/**
 * No target: its look and the held row's as at rest.
 */
function dark() {
  if (!s.one) return;                                                // none was lit
  s.p.parts.get(s.one.names[0]).el.classList.remove("to-group");     // the target
  s.words.remove();                                                  // the held row's own second line
  s.p.el.classList.remove("goes");                                   // as lifted
  Object.assign(s, { one: null, words: null });                      // none
}
