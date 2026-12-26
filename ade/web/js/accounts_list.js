// The first view of the box under the person icon (`js/account_box`) with several accounts: every account of every CLI
// in sight at once. A CLI with several has a dim line, its sign, its name and `add`, and a line for each account under
// it; a CLI with one is one line. At the right of an account stands what is out of the ordinary, else «default» and the
// plan its CLI tells (`js/account_acts` `aside`), then the three dots that lead to its own view. The tick stands at the
// account of the session in front. The last line adds a CLI, and under it one line, always there, says what a press
// would do where the pointer or the keys are.
// A press on another account of the CLI in front takes the open session along, as at the session's own name
// (`js/change_account`: the same act, the same second press; the first one says under the account's own line what will
// happen to the session). One of another CLI, or where no session is in front or it
// cannot be moved, opens New session with that account chosen; one that is signed out opens its sign-in; the ticked one
// closes the box; one that nothing starts on opens its own view, which says why.
import * as acts from "./account_acts.js";                           // the accounts, and what each is without
import * as box from "./account_box.js";                             // the box, and what its lines are made with
import { openLogin } from "./account_login.js";                      // a CLI's own login, in the pane
import { choices, disarm, goOn } from "./change_account.js";         // a session goes on with another account
import { signEl } from "./cli_sign.js";                              // a CLI's sign
import { icon, span } from "./look.js";                              // the tick; a line's pieces; the three dots
import { begin } from "./panel_new.js";                              // New session, on an account
import * as panels from "./panels.js";                               // an open panel closes first
import { properName } from "./sources.js";                           // what an account is called in full
import { forgetUnder, sayUnder } from "./said_under.js";             // what a first press says, under its line
import { getState } from "./store.js";                               // the last push

const EACH = "each session keeps its own account";                   // at rest: what a press is not for
const ADD = "Add a CLI…";                                            // the last line
const s = { armed: null, rows: new Map() };                          // a first press, what it says, the second one; the
                                                                     // accounts' lines as drawn

/**
 * The lines of the list.
 * @param {{own: function(object, boolean): void, add: function(string, string, boolean): void}} to opens an account's
 *   own view; opens the form for a CLI («» for any), told the stop it comes back to; both told whether by the keys
 * @returns {HTMLElement[]} each CLI with its accounts, then what stays at the lower edge
 */
export function lines(to) {
  const all = acts.there(), groups = [...new Set(all.map((one) => one.of))];  // each CLI once, in the accounts' order
  return [...groups.flatMap((of) => group(all.filter((one) => one.of === of), to)),
    box.foot(box.rule(), adder(to), box.hint(EACH))];
}

/**
 * The last line: the form.
 * @param {object} to as `lines` takes it
 * @returns {HTMLElement} the line
 */
export function adder(to) {
  return box.row({ main: { faces: [span("tb-menu-col"), span("tb-menu-words", ADD)],
    run: (keys) => to.add("", "add", keys), at: "add", says: "another coding CLI beside these", name: ADD } });
}

/**
 * The box opens anew: no first press waits for its second.
 */
export function fresh() {
  disarm();                                                          // wherever it was made
  s.armed = null;
}

/**
 * The account whose line the keys begin at.
 * @returns {string} its stop: the one of the session in front, else the first one
 */
export function start() {
  const all = acts.there(), row = front(), now = row && all.find((one) => one.id === (row.source ?? ""));
  return `own ${(now || all[0]).id}`;                                // as `account` names it
}

/**
 * What of a push the list is drawn from beside the accounts: the session in front, and whether it can move.
 * @returns {Array} plain values
 */
export function drawnFrom() {
  const row = front();                                               // or none
  return row ? [row.key, row.source, row.kind, row.actions] : [];
}

/**
 * The session in front.
 * @returns {object|undefined} its row, as last pushed
 */
function front() {
  const { rows, view } = getState();
  return rows.find((row) => row.key === view.selected);
}

/**
 * One CLI: a line for it and one for each account, or one line for its only account.
 * @param {object[]} all its accounts, of `acts.there`
 * @param {object} to as `lines` takes it
 * @returns {HTMLElement[]} in order
 */
function group(all, to) {
  const [first] = all;
  if (all.length === 1 || !first.cli) {                              // or nobody here has its CLI any more: no sign
    return all.flatMap((one) => account(one, one.cli ? signEl(one.cli) : span("tb-menu-col"), to));
  }
  const name = first.cli.name, faces = [signEl(first.cli), span("tb-menu-words", name)];
  return [box.row({ tone: "dim", faces, parts: [...more(first, to), null] }),
    ...all.flatMap((one) => account(one, null, to))];
}

/**
 * One account's line, and under it what a first press said, while it waits.
 * @param {object} one of `acts.there`
 * @param {?HTMLElement} sign its CLI's, where the line stands for the CLI too; null: under the CLI's own line
 * @param {object} to as `lines` takes it
 * @returns {HTMLElement[]} the line alone: the words come under it once it stands in the box
 */
function account(one, sign, to) {
  const row = front(), now = Boolean(row) && (row.source ?? "") === one.id, aside = acts.aside(one);
  const name = sign ? one.name : acts.under(one);                    // under its CLI's line: never that name again
  const folder = name === one.name || aside.includes(name) ? "" : name;  // heard too, where nothing else says it
  const state = aside.split(" · ").filter((word) => word !== name).join(" · ");  // a plan that is its name: once
  const press = pressed(one, now, to), whole = properName(getState(), one.id) || one.name;  // in full, for a reader
  const col = now ? span("tb-menu-col tick") : sign || span("tb-menu-col");  // one place: the tick, or the sign
  if (now) col.append(icon("check"));
  const spoken = [whole.replace(" · ", ", "), folder, now ? "in use" : "", aside.replace(" · ", ", ")]
    .filter(Boolean).join(", ");
  const el = box.row({ tone: acts.barred(one) ? "dim" : "", state,
    main: { faces: [col, span(`tb-menu-words${now ? " tb-menu-strong" : ""}`, name)], run: press.run,
      at: `own ${one.id}`, says: press.says, name: `${spoken}: ${press.says}` },
    parts: [...(sign ? more(one, to) : []),                          // `add` stands at the CLI
      { faces: [icon("dots")], run: (keys) => to.own(one, keys), at: `dots ${one.id}`, further: true,
        says: "rename, sign out and more", name: `${whole.replace(" · ", ", ")}: rename, sign out and more` }] });
  s.rows.set(one.id, el);                                            // where its first press speaks
  if (s.armed && s.armed.id === one.id) queueMicrotask(() => said(one.id));  // drawn anew: said still
  return [el];
}

/**
 * What the first press on an account says, under its line; or it is over.
 * @param {string} id the account
 */
function said(id) {
  const el = s.rows.get(id);
  if (!el || !el.parentElement) return;                              // the box closed, or shows something else
  if (s.armed && s.armed.id === id) sayUnder(el, s.armed.words, s.armed.run);
  else forgetUnder(el.parentElement);
}

/**
 * `add` beside a CLI: the form for one more account, or, where one account holds several sign-ins, the CLI's own login.
 * @param {object} one an account of it
 * @param {object} to as `lines` takes it
 * @returns {object[]} a part for `box.row`; none where it holds one account alone
 */
function more(one, to) {
  const beside = !acts.holdsMore(one) && acts.addsSignIn(one), at = `more ${one.of}`;  // in the account that is there
  if (!beside && !acts.holdsMore(one)) return [];
  const says = beside ? "one more sign-in beside its others"          // on one line of the box
    : `one more account of ${one.cli.name}`;
  const run = beside ? () => signIn(one) : (keys) => to.add(one.of, at, keys);  // nothing to name: no form
  return [{ faces: ["add"], run, at, says, name: `add: ${says}` }];
}

/**
 * The CLI's own login, in the pane; refused: its words.
 * @param {object} one of `acts.there`
 */
function signIn(one) {
  openLogin(one.id).then((said) => { if (said) box.say(said); });    // open: the box has closed
}

/**
 * What a press on an account does, as things stand now.
 * @param {object} one of `acts.there`
 * @param {boolean} now it is the one of the session in front
 * @param {object} to as `lines` takes it
 * @returns {{says: string, run: function(boolean): void}} in words, and done
 */
function pressed(one, now, to) {
  const state = getState(), row = front();
  if (now) return { says: "this session is on it", run: () => box.close(true) };  // nothing changes
  if (acts.barred(one)) return { says: "why, and what can be done", run: (keys) => to.own(one, keys) };
  if (acts.isOut(one)) {                                             // nobody is signed in to it
    return { says: `opens ${one.cli.name}'s own sign-in`,
      run: () => signIn(one) };
  }
  if (row && choices(state, row).some((other) => other.id === one.id)) {
    const run = () => goOn(row, one.id, { close: () => box.close(true),
      first: (words) => { s.armed = words ? { id: one.id, words, run } : null; said(one.id); } });  // at the account
    return { says: `this session goes on with ${one.name}`, run };
  }
  return { says: `a new session with ${one.name}`, run: () => {
    box.close(true); panels.closeOpen(false);                        // one that is open begins anew
    begin({ source: one.id });
  } };
}
