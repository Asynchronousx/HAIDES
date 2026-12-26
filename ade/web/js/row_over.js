// Where the pointer is while a row is held: on another row, or at a gap between two (js/drag_hold, js/row_drag). The
// pointer alone says it, never how much of a row the held one covers. The inner half of a row that the held session can
// be grouped with is that row; its outer quarters belong to the gaps over and under it. Any other piece of the list is
// all gap, half to each side. In the free room that the held one has, it stands where it stands.
//
// The place is the one the list then has: what the pointer has gone past stands on the other side of the free room, so
// the room opens under the pointer and the same hand at rest never asks for another place. Plain values in and out.
import { tops } from "./row_places.js";                              // how the list stands with a gap open

const EDGE = 0.25;                                                   // of a row's height: its gap's, at each end

/**
 * Where the pointer is.
 * @param {{list: object[], all: object[], tall: number}} p the pieces, the places, the held one's height
 * @param {number} now the index of the place whose room is open
 * @param {number} y the pointer, in px from the first piece's own top
 * @param {function(object): boolean} mate whether the held one can go with a piece
 * @returns {{one: ?object, place: number}} the piece it is on, or null at a gap; the place's index, beside that piece
 *   on the side where the room is, or at that gap
 */
export function spot({ list, all, tall }, now, y, mate) {
  const at = all[now].at, stand = tops(list, at, tall);              // as the list stands
  const i = list.findIndex((one, n) => y >= stand[n] && y < stand[n] + one.tall);  // the piece under the pointer
  if (y < 0) return { one: null, place: 0 };                         // over the list: its first place
  if (y >= stand[list.length]) return { one: null, place: all.length - 1 };  // under it: its last
  if (i < 0) return { one: null, place: now };                       // the free room
  const part = (y - stand[i]) / list[i].tall;                        // how far down the piece
  if (mate(list[i]) && part >= EDGE && part <= 1 - EDGE) return { one: list[i], place: nearest(all, stand, i < at ? i + 1 : i) };
  return { one: null, place: nearest(all, stand, part < 0.5 ? i : i + 1) };  // the gap over it, or under it
}

/**
 * The place at a gap; where none is allowed (inside a group for a group, beside another CLI's heading), the nearest.
 * @param {object[]} all the places
 * @param {number[]} stand each piece's top, and the list's end
 * @param {number} gap before the piece of this index
 * @returns {number} the place's index
 */
function nearest(all, stand, gap) {
  const far = all.map(({ at }) => (at === gap ? -1 : Math.abs(stand[at] - stand[gap])));  // the gap itself first
  return far.indexOf(Math.min(...far));                              // the nearest
}
