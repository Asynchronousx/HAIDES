// What a row of signs has one sign for (`js/cli_signs`): each CLI, however many accounts of it there are, but those that
// nobody drew a sign for. Two of them or more stand together as one sign, three dots, at the row's end: «Others». A row
// of letters would say little and grow with every CLI that a file describes. One alone keeps its letter, and so does
// every session's row in the list. They stand as the headings of the list by CLI do (`view.cli_order`). Pure: accounts in, signs out; nothing is drawn or sent here.
import { cliOf, nameOf } from "./sources.js";                 // the accounts, and what they are called

export const OTHERS = ":others";                                     // the sign of several: the id of no account

/**
 * The signs of a row, from the accounts it is about.
 * @param {object} state `model/state.State`
 * @param {Array<{id: string, n: number, listed: boolean, needs: boolean}>} accounts in their order: how many sessions of
 *   its own, whether they are listed, whether one of them needs the person
 * @returns {Array<{id: string, of: object[], n: number, listed: boolean, lists: boolean, waits: boolean, cli: ?object,
 *   full: string}>} in the row's order: its CLI's first account, or `OTHERS`; the accounts behind the sign, how many
 *   sessions, whether any is listed, whether a press lists them all or leaves them all out, whether one left out needs
 *   the person, the drawing, the name in full
 */
export function units(state, accounts) {
  const of = new Map();                                              // a CLI's first account → those of the row
  for (const one of accounts) {                                      // in their order
    const id = (cliOf(state, one.id) || one).id;                     // one that left stands by itself
    of.set(id, [...(of.get(id) || []), one]);                        // beside the others of its CLI
  }
  const bare = [...of.keys()].filter((id) => { const cli = cliOf(state, id); return cli && !cli.sign; });  // with a letter
  const joined = bare.length > 1 ? bare : [];                        // one alone keeps its letter
  const own = [...of.keys()].filter((id) => !joined.includes(id)).map((id) => (
    { ...together(of.get(id)), id, cli: faceOf(state, id), full: nameOf(state, id) }));  // as its maker has it
  const all = joined.length ? [...own, { ...together(joined.flatMap((id) => of.get(id))), id: OTHERS, cli: faceOf(state, OTHERS),
    full: `Others: ${joined.map((id) => nameOf(state, id)).join(", ")}` }] : own;  // the last one
  const order = state.view.cli_order || [], place = (id) => (order.includes(`cli:${id}`) ? order.indexOf(`cli:${id}`) : order.length);
  const at = (one) => Math.min(...(one.id === OTHERS ? [OTHERS] : one.of.map(({ id }) => id)).map(place));  // of its headings,
  return all.sort((a, b) => at(a) - at(b));                          // the first; one that no hand moved: after them, as it was
}

/**
 * The drawing of a sign.
 * @param {object} state `model/state.State`
 * @param {string} id an account, or `OTHERS`
 * @returns {?{sign?: string, own?: string, letter?: string}} as `js/cli_sign` draws it; null: one that left
 */
export function faceOf(state, id) {
  return id === OTHERS ? { own: "dots" } : cliOf(state, id);         // three dots, or its CLI's
}

/**
 * What the accounts behind one sign are together. Some of them can be left out alone (a choice kept from before, or one
 * made elsewhere): the sign then reads as listed, and a press lists them all. An account without a session says nothing
 * here: nothing of it can be left out, so it would keep the sign lit for ever.
 * @param {object[]} of the accounts
 * @returns {{of: object[], n: number, listed: boolean, lists: boolean, waits: boolean}} as `units` has them
 */
function together(of) {
  const some = of.filter((one) => one.n), told = some.length ? some : of;  // with none at all: as they are
  return { of, n: of.reduce((sum, one) => sum + one.n, 0), listed: told.some((one) => one.listed),
    lists: told.some((one) => !one.listed), waits: of.some((one) => one.needs && !one.listed) };  // the last: the dot
}
