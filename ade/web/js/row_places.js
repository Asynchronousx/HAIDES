// Where a session row, or a whole group, may stand in the list: the places, one after the other, that a drag goes
// through (js/row_drag) and that the arrows and their keys take one at a time (js/row_move). Plain values in, plain
// values out: no element, no push, nothing sent.
//
// By CLI there are two levels. A row, or a group's part, that is moved has its places under its own heading alone: that one's
// line and end and every other heading stand as they are, whole («still»). A heading that is moved goes over whole ones.
//
// The list is a run of pieces without the one that is moved: a loose row; an open group's line, its sessions and its end
// (the free step under the last of them); a folded group, its line, as one piece. A
// place is a gap between two pieces. Under a group's line and under each of its sessions the gap is inside that group;
// anywhere else it is outside every one. A group is moved whole, and has no place inside another.
//
// The pinned pieces stand first: a gap over a pinned one is a pinned place. In a group nothing is pinned by itself.
import { every, namesOf, within } from "./group_rows.js";            // both levels; what a block draws; who is in one

/**
 * The pieces of the list without what is moved, and where that one stands among them.
 * @param {object[]} blocks `group_rows.blocks`
 * @param {string} held the key of the row, or the id of the group, that is moved
 * @param {function(string[]): number} [tall] how tall the elements of these names are together; left out: 1 each piece
 * @returns {{list: object[], home: number, from: ?string, whole: boolean}} the pieces, each with the `names` of its
 *   elements; the gap it left; the group it is in, or null; whether it is a group itself, or a heading
 */
export function pieces(blocks, held, tall = () => 1) {
  const list = [], out = { list, home: -1, from: null, whole: false };  // filled from the top
  const add = (kind, key, more, names = [key]) => list.push(
    { kind, key, names, tall: tall(names), group: null, pinned: false, ...more });
  if (!blocks.some((one) => one.inner)) run(blocks, held, add, out);  // one's own order: one level
  else if (blocks.some((one) => one.group.id === held)) {            // a heading, over the others
    for (const one of blocks) {                                      // each heading
      if (one.group.id === held) Object.assign(out, { home: list.length, whole: true });  // the one that is moved
      else add("head", one.group.id, { group: one.group.id, session: one.rows[0].key }, namesOf(one));  // a whole one
    }
  } else {
    for (const one of blocks) {                                      // each heading
      const { id } = one.group, mine = one.inner.some((each) => (each.group && each.group.id === held)
        || each.shown.some((row) => row.key === held));              // the one that is moved is under it
      if (!mine) { add("still", id, {}, namesOf(one)); continue; }   // as it is
      add("still", id, { edge: "top" });                             // its line
      run(one.inner, held, add, out);                                // what is under it
      add("still", id, { edge: "end" }, [`${id}:end`]);              // the step that ends it
    }
  }
  return out;                                                        // the run, and the gap in it
}

/**
 * The pieces of one level: loose rows and groups.
 * @param {object[]} blocks as they stand there
 * @param {string} held the one that is moved
 * @param {function(string, string, object=, string[]=): void} add one more piece
 * @param {object} out `pieces`' answer: its gap, its group, whether it is one
 */
function run(blocks, held, add, out) {
  const left = () => { out.home = out.list.length; };                // the gap of the one that is moved
  for (const one of blocks) {                                        // each loose row, each group
    const { group, folded, rows, shown } = one;                      // as it stands
    if (!group) {                                                    // a loose row
      const [row] = rows;                                            // itself
      if (row.key === held) left();                                  // the one that is moved
      else add("row", row.key, { pinned: Boolean(row.pinned), session: row.key });
      continue;                                                      // the next block
    }
    if (group.id === held) { left(); out.whole = true; continue; }   // a group, moved whole
    const inside = shown.some((row) => row.key === held);            // the one that is moved is one of its own
    const session = (rows.find((row) => row.key !== held) || {}).key;  // one that names the group to the backend
    const top = { group: group.id, pinned: Boolean(group.pinned), session };  // what its line stands for
    if (folded && !inside) {                                         // folded: one piece, whatever is drawn of it
      add("fold", group.id, top, namesOf(one));                      // its line alone
      continue;                                                      // the next block
    }
    add("line", group.id, top);                                      // its line
    for (const row of shown) {                                       // its sessions
      if (row.key === held) { left(); out.from = group.id; }         // the one that is moved
      else add("in", row.key, { group: group.id, session: row.key });  // another
    }
    add("end", group.id, { group: group.id }, [`${group.id}:end`]);  // the free step under them
  }
}

/**
 * Every place, from the top.
 * @param {object[]} list the pieces
 * @param {boolean} whole a group is moved: no place inside another
 * @returns {{at: number, into: ?string, pinned: boolean, zone: boolean}[]} the gap (before the piece `at`), the group it
 *   is in, whether what stands there is pinned itself, and whether it is among what is pinned (a pinned group's too)
 */
export function places(list, whole) {
  const out = [];                                                    // in their order
  for (let at = 0; at <= list.length; at += 1) {                     // each gap
    const above = list[at - 1], under = list[at];                    // what stands over it, and under it
    if (above && above.kind === "still" && above.edge !== "top") continue;  // another heading's, or past its own end
    if (under && under.kind === "still" && under.edge !== "end") continue;  // over its own line, or over another's
    const into = above && (above.kind === "line" || above.kind === "in") ? above.group : null;  // inside, or not
    if (into && whole) continue;                                     // no group inside a group
    const pinned = !into && list.slice(at).some((one) => one.pinned);  // over a pinned one: pinned
    const zone = into ? list.some((one) => one.key === into && one.pinned) : pinned;  // on that side of the border
    out.push({ at, into, pinned, zone });                            // one place
  }
  return out;                                                        // one at least: the top
}

/**
 * How far from the top each piece stands with a gap open.
 * @param {object[]} list the pieces
 * @param {number} at the gap
 * @param {number} tall how tall what stands in it is
 * @returns {number[]} px from the first piece's own top; one more at the end: where the list ends
 */
export function tops(list, at, tall) {
  const out = [];                                                    // each piece's
  let y = 0;                                                         // from the top
  list.forEach((one, i) => {                                         // each piece
    if (i === at) y += tall;                                         // the gap, before it
    out.push(y);                                                     // here
    y += one.tall;                                                   // the next one's
  });
  return [...out, at === list.length ? y + tall : y];                // and the end
}

/**
 * The pieces as the last push has them: which are pinned now, and a session still listed that names each of them.
 * @param {object[]} list the pieces, as they were when one was lifted
 * @param {object} state `model/state.State`
 * @param {string} held the key of the one that is moved
 * @returns {object[]} the same pieces; one that is gone has no `session`
 */
export function live(list, state, held) {
  const rows = new Map(state.rows.map((row) => [row.key, row])), groups = new Map((state.groups || []).map((g) => [g.id, g]));
  return list.map((one) => {                                         // each piece
    if (one.kind === "still") return one;                            // nobody is put beside it
    if (one.kind === "row" || one.kind === "in") {                   // a session
      const row = rows.get(one.key);                                 // as listed
      return { ...one, session: row && row.key, pinned: Boolean(one.kind === "row" && row && row.pinned) };
    }
    const group = groups.get(one.group), mine = within(state, one.group);  // who is in it
    const own = state.rows.find((row) => mine(row) && row.key !== held);  // the first of them
    return { ...one, session: own && own.key, pinned: Boolean(one.kind !== "end" && group && group.pinned) };  // a group
  });
}

/**
 * How a place is said to the backend: beside whom, on which side, and in which group. Outside a group the nearest piece
 * of the place's own kind (pinned or not) is named, over it first; none of its kind: any other, which is the border.
 * @param {object[]} list the pieces
 * @param {{at: number, into: ?string, pinned: boolean}} place the place
 * @param {boolean} [up] name the one under it first (a step up goes past that one)
 * @returns {?object} `after` or `before` a session, `into` a group (or `none`, where a group's session is named);
 *   null: nobody to name
 */
export function beside(list, place, up = false) {
  const above = list.slice(0, place.at).reverse(), under = list.slice(place.at);  // the nearest first
  if (place.into) {                                                  // in a group: beside one of its sessions
    const mate = (run) => run.find((one) => one.kind === "in" && one.group === place.into && one.session);  // still there
    const [over, first] = [mate(above), mate(under)];                // the nearest on each side
    return { ...(over ? { after: over.session } : first ? { before: first.session } : {}), into: place.into };  // or alone
  }
  const named = (run) => run.filter((one) => one.session && one.kind !== "in");  // rows and groups, each by a session
  const sides = [["after", named(above)], ["before", named(under)]];  // the two ways to say it
  if (up) sides.reverse();                                           // the one it goes past
  for (const kin of [true, false]) {                                 // its own kind, then any
    for (const [side, run] of sides) {                               // the nearest on each side
      const one = run.find((each) => !kin || each.pinned === place.pinned);  // pinned as the place is
      if (one) return { [kin ? side : "after"]: one.session, ...(one.group ? { into: "none" } : {}) };  // beside it
    }
  }
  return null;                                                       // it is alone
}

/**
 * What one step up or down asks: the place next to the one it has, the same that a drag goes through. It stops at the
 * border between the pinned ones and the others, whichever way and from whichever group.
 * @param {object[]} blocks `group_rows.blocks` of the whole order
 * @param {string} key a row's key, or a group's id
 * @param {number} delta -1 up, +1 down
 * @returns {?object} `beside`'s, and `pinned` outside a group; null: it leads nowhere
 */
export function oneStep(blocks, key, delta) {
  const { list, home, from, whole } = pieces(blocks, key);           // what it stands among
  if (home < 0) return null;                                         // not drawn: it has no neighbours
  const all = places(list, whole), to = all[all.findIndex((one) => one.at === home) + delta];  // the next one
  if (!to) return null;                                              // an end of the list
  const own = every(blocks).find((one) => (whole ? one.group && one.group.id === key : !one.inner && one.rows.some((r) => r.key === key)));
  if (to.zone !== Boolean((own.group || own.rows[0]).pinned)) return null;  // the pins' border
  return asked(list, to, from, delta < 0);                           // past the one over it, or under it
}

/**
 * What is asked for a place: `beside`'s words for it, out of the group it was in, and whether it is pinned there.
 * @param {object[]} list the pieces
 * @param {object} to the place
 * @param {?string} from the group that it is in now
 * @param {boolean} [up] as `beside`
 * @returns {?object} the arguments; null: nobody to name
 */
export function asked(list, to, from, up = false) {
  const said = beside(list, to, up);                                 // whom it stands beside
  if (!said || to.into) return said;                                 // in a group: nothing is pinned by itself
  return { ...(from ? { into: "none" } : {}), ...said, pinned: to.pinned };  // out of its group, when in one
}
