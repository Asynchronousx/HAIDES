// The coding CLIs of the pushed state (`state.sources`, `model/source_state`): what each offers of what the page draws,
// and what it is called. A row and an entry of the history say whose they are (`source`, the id of a CLI on one
// account; absent: the default one's). Until a list is pushed there is one CLI and it offers all of it: the page draws
// everything. What is not offered is not drawn: no control is shown that cannot be used.
// What stands before a session's name is the person's choice, «Sessions» in Settings: its CLI's sign, with one CLI as
// with five (`signed`), its number (`marked`), or nothing. An account is called one way everywhere (`whose`). Nothing
// is sent, kept or decided here.

import { narrowed } from "./whole_order.js";                         // whether the list is a part of itself

const DEFAULT_NAME = "Claude Code";                                  // the default CLI's, while no list is pushed
const seen = { state: null, mixed: false };                          // the last push asked about, and its answer

/**
 * Whether a CLI offers one of the things the page draws by it alone.
 * @param {object|null} state `model/state.State`
 * @param {string} what `account`, `agent_view`, `delete` or `pages`
 * @param {string} [id] whose: a row's or an entry's `source` (left out: the default one)
 * @returns {boolean} true: drawn
 */
export function offers(state, what, id = "") {
  if (!state || !state.sources) return true;                         // nothing said: all of it
  const one = state.sources.find((source) => source.id === id);      // whose
  return Boolean(one) && one.can.includes(what);                     // one that left offers nothing
}

/**
 * The name of an account's CLI as its maker writes it, for a sentence about what that CLI does or calls something: the
 * same for each account of one CLI.
 * @param {object|null} state `model/state.State`
 * @param {string} [id] a row's or an entry's `source` (left out: the default one)
 * @returns {string} as a person reads it
 */
export function nameOf(state, id = "") {
  const one = ((state && state.sources) || []).find((source) => source.id === id);  // whose, when a list is pushed
  const cli = cliOf(state, id);                                      // its CLI says it for all its accounts
  return cli ? cli.name : one ? one.label : DEFAULT_NAME;            // its own
}

/**
 * Whether the page is told of more than one CLI, or of more than one account of one.
 * @param {object|null} state `model/state.State`
 * @returns {boolean} true: a word about «the CLI» must say which
 */
export function several(state) {
  return ((state && state.sources) || []).length > 1;                // one, or nothing said: no
}

/**
 * The accounts the list can show sessions of: all but one whose CLI is not on the computer and that has none in it, as
 * Claude Code's own on a computer that never had it.
 * @param {object} state `model/state.State`
 * @returns {object[]} the first account's first; [] until they are told
 */
export function listable(state) {
  const held = new Set((state.rows || []).map((row) => row.source ?? ""));  // the first account's rows name none
  return (state.sources || []).filter((one) => one.lacks !== "program" || held.has(one.id));
}

/**
 * The account whose sessions alone the list shows, the others left out.
 * @param {object} state `model/state.State`
 * @returns {string|null} its id ("" the first one's); null: none is left out, or several are listed
 */
export function onlyListed(state) {
  const out = state.view.hidden_sources;                             // those left out
  const left = new Set(state.rows.map((row) => row.source ?? "").filter((id) => !out.includes(id)));  // those listed
  return out.length && left.size === 1 ? [...left][0] : null;        // the one that stayed
}

/**
 * Accounts by their CLI: those of one CLI beside each other, the CLIs in the order of their first accounts. The one
 * order of every list of accounts.
 * @param {object[]} all accounts
 * @param {function(object): string} [of] the command of one's CLI
 * @returns {object[]} the same ones
 */
export function grouped(all, of = (one) => one.cli) {
  return [...new Set(all.map(of))].flatMap((cli) => all.filter((one) => of(one) === cli));
}

/**
 * The CLIs there are, each once, by its first account: that one says the CLI's name and its sign for all of them.
 * @param {object|null} state `model/state.State`
 * @returns {object[]} the first account's first; [] until they are told
 */
export function clis(state) {
  return ((state && state.sources) || []).filter((source) => source.name);  // said once for each
}

/**
 * What stands before a session's name in the list and in the switcher, by the person's choice («Sessions» in Settings):
 * its CLI's sign, or its number among the sessions drawn, or nothing.
 * @param {object} state `model/state.State`
 * @param {object} row `model/state.RowState`
 * @returns {{label: string, sign: (string|null), letter: string}|{letter: string, number: boolean}|null} as
 *   `js/cli_sign` draws it; null: nothing
 */
export function marked(state, row) {
  if (!state || state.settings.values.sessions !== "numbers") return signed(state, row.source);  // a sign, or none
  const at = narrowed(state) ? state.search.keys.indexOf(row.key) + 1 : 0;  // its place in what is left of the list
  return { letter: `${at || row.number}.`, number: true };           // one that is not drawn there: its own
}

/**
 * The CLI whose sign a session carries, by the person's choice: always with «logo»; by CLI, where its heading says it
 * already, while the sessions of the list run on several.
 * @param {object|null} state `model/state.State`
 * @param {string} [id] a row's `source` (left out: the default one)
 * @returns {object|null} the CLI, as `clis` has it; null: no sign
 */
export function signed(state, id = "") {
  const all = Boolean(state) && state.settings.values.sessions === "logo";  // one CLI's too
  return drawsSigns(state) && (all || mixed(state)) ? cliOf(state, id) : null;  // else none has one
}

/**
 * Whether the person chose a look with signs.
 * @param {object|null} state `model/state.State`
 * @returns {boolean} false: no session has one
 */
function drawsSigns(state) {
  return Boolean(state) && state.settings.values.cli_icon === "several";  // `model/settings.CLI_ICON`
}

/**
 * Whether the sessions of the list, whatever its filter draws of them, run on more than one CLI. Worked out once for a
 * push: every row asks.
 * @param {object} state `model/state.State`
 * @returns {boolean} true: a sign tells them apart
 */
function mixed(state) {
  if (seen.state !== state) {                                        // another push
    const on = new Set(state.rows.map((row) => cliOf(state, row.source)).filter(Boolean));  // each CLI once
    Object.assign(seen, { state, mixed: on.size > 1 });              // until the next one
  }
  return seen.mixed;
}

/**
 * The CLI of an account.
 * @param {object|null} state `model/state.State`
 * @param {string} [id] a row's or an entry's `source` (left out: the default one)
 * @returns {object|null} as `clis` has it; null: one that left, or none told yet
 */
export function cliOf(state, id = "") {
  const one = ((state && state.sources) || []).find((source) => source.id === id);  // the account
  return (one && clis(state).find((cli) => cli.cli === one.cli)) || null;  // by its command: one CLI, one command
}

/**
 * The default account, which every start of the person's runs on unless they name another one.
 * @param {object|null} state `model/state.State`
 * @returns {string|null} its id; null: none was chosen, or there is one account alone
 */
export function defaultOf(state) {
  const one = ((state && state.sources) || []).find((source) => source.default);  // as pushed
  return one ? one.id : null;                                        // "" is an account
}

/**
 * What an account is called, in its two parts: its CLI's name where there is more than one CLI, the name its person
 * gave it where its CLI has another account beside it. One that nobody named is called as its CLI, by its number from
 * the second on. The names of CLIs are written as their makers write them, a person's as they typed it.
 * @param {object|null} state `model/state.State`
 * @param {string} [id] a row's or an entry's `source` (left out: the default one)
 * @returns {{cli: string, account: string, number: string}} `cli` or `account` is "" where the other says it all; both:
 *   one account alone; `number`: `2`, "" for the first of its CLI and for one that has a name
 */
export function called(state, id = "") {
  const own = cliOf(state, id);                                      // its CLI
  if (!own || !several(state)) return { cli: "", account: "", number: "" };  // nothing to tell apart
  const account = accountOf(state, id), number = numberOf(state, id);  // "" where its CLI has one alone
  return { cli: clis(state).length > 1 || !account ? own.name : "", account, number };
}

/**
 * What an account's person calls it, where its CLI has another beside it.
 * @param {object} state `model/state.State`
 * @param {string} id an account that is there
 * @returns {string} "" for the only one of its CLI, or one that nobody named
 */
function accountOf(state, id) {
  const one = state.sources.find((source) => source.id === id);      // the account
  return state.sources.filter((source) => source.cli === one.cli).length > 1 ? one.account : "";  // one alone: no name
}

/**
 * The number of an account that nobody named, where its CLI has others.
 * @param {object} state `model/state.State`
 * @param {string} id an account that is there
 * @returns {string} `2`; "" where a name, or its CLI's, is enough
 */
function numberOf(state, id) {
  const one = state.sources.find((source) => source.id === id);      // the account
  return one.number ? String(one.number) : "";                       // told only where it is needed
}

/**
 * The words of an account that go after a name of its CLI: its number close to it, or its own name after a dot.
 * @param {string} cli the CLI's name, "" where it is not said
 * @param {string} account the name its person gave it, or ""
 * @param {string} number `2`, or ""
 * @returns {string} `Claude Code · work`, `Claude Code 2`, `work`
 */
export function joined(cli, account, number) {
  return [[cli, number].filter(Boolean).join(" "), account].filter(Boolean).join(" · ");  // one of the two, at most
}

/**
 * What an account is called in full, where one looks it up or a sentence names it: its CLI's name always, as its maker
 * writes it, then its own where that CLI has several.
 * @param {object|null} state `model/state.State`
 * @param {string} [id] the account (left out: the default one)
 * @returns {string} `Claude Code`, `Claude Code · work`, `Claude Code 2`; "" for one that left, or with none told yet
 */
export function properName(state, id = "") {
  const own = cliOf(state, id);                                      // its CLI
  return own ? joined(own.name, accountOf(state, id), numberOf(state, id)) : "";  // as `whose` joins them
}

/**
 * What an account is called, in one line: in a hint, a menu, New session.
 * @param {object|null} state `model/state.State`
 * @param {string} [id] a row's or an entry's `source` (left out: the default one)
 * @returns {string} `Claude Code · work`; `work` with one CLI alone; `Claude Code 2`, which nobody named; `Codex` with
 *   one account; "" for one alone
 */
export function whose(state, id) {
  const { cli, account, number } = called(state, id);                // its parts
  return joined(cli, account, number);                               // as every list of the window joins them
}

/**
 * The one rule of what an account is called where its CLI's sign stands before the word: the sign says which CLI, the
 * word which account. Headings, the line over a session, New session: one CLI's accounts are never worded two ways.
 * Where no sign stands there, `whose`; where one looks it up, `properName`.
 * @param {object|null} state `model/state.State`
 * @param {string} [id] the account (left out: the default one)
 * @returns {string} `work`, its own name, where its CLI has several; else its CLI's: `Codex`, `Claude Code 2` for one
 *   that nobody named; "" for one that left
 */
export function shortName(state, id = "") {
  const own = cliOf(state, id);                                      // its CLI
  if (!own) return "";                                               // it left
  return accountOf(state, id) || joined(own.name, "", numberOf(state, id));  // one of the two
}

/**
 * Whose the selected session is.
 * @param {object} state `model/state.State`
 * @returns {string|undefined} its row's `source`; undefined: the default one's, or no such row
 */
export function selectedSource(state) {
  const row = state.rows.find((r) => r.key === state.view.selected);  // as listed
  return row && row.source;                                          // absent on the default one's rows
}

/**
 * What starts a session on an account, as a person would type it: the launch line of New session begins with it.
 * @param {object} state `model/state.State`
 * @param {string} [id] its id (left out: the default one)
 * @returns {string} the program with what it needs, or alone; "" for one that left
 */
export function runs(state, id = "") {
  const one = state.sources.find((source) => source.id === id);      // whose
  return one ? one.runs || one.cli : "";                             // more than the command, where it says so
}
