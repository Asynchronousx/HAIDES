// The value `model` of New session (`js/new_values` draws it and takes its keys): the model and the effort a start runs
// with («Auto» when neither is named, else the words joined by « · », with what «Auto» stands for where its CLI tells
// it). Its list: the models, then the effort where there is one, `auto` first in each, the efforts those of the model
// shown. A model taken gives the keys to the effort, the effort closes the list. Each shows the person's last choice
// (none kept: `auto`) until one is taken; that stays until the panel is built again, for the account it was made on.
// What an account offers and what was last chosen on it is `js/start_terms`'. Nothing is decided here. `js/panel_new`
// asks `chosen()` for its `start`. A start's arguments are built here once (`startArgs`), for the panel's start and for
// a session row's «New session in <folder>» (`js/start_here`: a press here belongs to the panel and is never read there).
// More than six models are a list with a field to search in the place of the boxes (`js/model_list`); a CLI that lists
// none and takes one has that field for a name; one that is given none says where the model is chosen, dim, and does
// not open. What is out of the ordinary, that a word kept is offered no more, that the CLI is being asked or could not
// be, stands in the one line under the box (`note`, `js/new_said`).
import { close, taken } from "./new_values.js";                      // what follows a model from the long list
import { AUTO, build, high as within } from "./model_list.js";       // the list of many; no value, on the wire
import { nameOf } from "./sources.js";                               // whose models they are
import { getState } from "./store.js";                               // the last push
import * as terms from "./start_terms.js";                           // what the chosen account offers

const ROWS = [                                                       // the two rows, in their order
  { name: "model", label: "Model", then: "effort" },                 // `auto` `haiku` `sonnet` `opus` `fable`
  { name: "effort", label: "Effort", head: "effort" },               // `auto` `low` … `max`
];
const BOXES = 6;                                                     // models that are boxes; more are a list
let pressed = {};                                                    // an account → its values pressed in this panel

/**
 * The value, for a panel that opens: nothing taken yet.
 * @returns {object} `js/new_values.Value`
 */
export function modelValue() {
  pressed = {};                                                      // a new panel
  const [model, effort] = ROWS.map((r) => ({ ...r, boxes: () => boxes(r.name), chosen: () => shown(r.name),
    choose: (word) => press(r.name, word) }));
  return { name: "model", word: "model", offered: () => terms.offer().known && terms.account() !== null && !terms.signedOut(),
    value, still: () => terms.offer().takes === "nothing", opened: terms.look,
    rows: [model, { name: "models", own: { ...many(), offered: long } }, effort] };
}

/**
 * The list of the value is open: where the models are many, as many lines as there is room for.
 * @param {number} spare px left, less than none where it is too high
 */
export function high(spare) {
  within(spare);
}

/**
 * The list of many models: a line taken in it is a press on a box, and then the effort has the keys, where there is one.
 * @returns {object} as `js/model_list.build` gives it
 */
function many() {
  return build({ models: () => terms.offer().all, recent: () => terms.offer().recent, chosen: () => shown("model"),
    auto: () => terms.offer().set, typed: () => terms.offer().takes === "name", asking: () => terms.offer().waiting,
    choose: (word) => { press("model", word); taken("effort"); }, leave: () => close("value") });
}

/** Whether the models are a list, or a name to type. */
function long() {
  return terms.offer().takes === "name" || terms.offer().models.length > BOXES;
}

/**
 * A value pressed, for the account it was pressed on.
 * @param {string} name `model` or `effort`
 * @param {string} word as `start` takes it
 */
function press(name, word) {
  (pressed[terms.offer().of] ||= {})[name] = word;                   // kept until the panel closes
}

/**
 * What the rows show now: what `start` is sent.
 * @returns {{model: (string|null), effort: (string|null)}} each named value, or null for `auto`
 */
export function chosen() {
  const [model, effort] = ROWS.map((r) => (shown(r.name) === AUTO ? null : shown(r.name)));  // `auto` passes nothing
  return { model, effort };                                          // a press, else the last choice
}

/**
 * A start's arguments, the one rule for every start the page sends (`start`): the folder, the first prompt when there is
 * one, and always both the model and the effort, each a named value or `auto` (no value: the CLI's own default).
 * Never `select`: a person's start in the pane is selected by the backend.
 * @param {string} where the folder, absolute
 * @param {string} prompt the first prompt, or empty for none
 * @param {{model: (string|null), effort: (string|null)}} choice each named value, or null for `auto`
 * @returns {object} the arguments: `{folder, prompt?, model, effort}`
 */
export function startArgs(where, prompt, choice) {
  const args = { folder: where };                                    // where it runs
  if (prompt) args.prompt = prompt;                                  // optional
  args.model = choice.model || AUTO;                                 // a named model, or `auto`
  args.effort = choice.effort || AUTO;                               // the same for the effort
  return args;                                                       // sent as they are
}

/**
 * The words the account offers for a row, `auto` apart.
 * @param {string} name `model` or `effort`
 * @returns {string[]} in the CLI's own order; []: no choice of it, or none known yet
 */
function offered(name) {
  return name === "model" ? terms.offer().models : terms.offer().efforts(shown("model"));  // of that model
}

/**
 * The rows a choice is offered for, in their order: the model's always, whatever is known of it, but where the effort
 * alone can be chosen.
 * @returns {object[]} of `ROWS`
 */
function given() {
  const some = ROWS.filter((r) => offered(r.name).length > 0);       // with something to choose
  const effort = some.length === 1 && some[0].name === "effort";     // nothing else to say
  return effort ? some : ROWS.filter((r) => r.name === "model" || some.includes(r));
}

/**
 * The boxes of a row.
 * @param {string} name `model` or `effort`
 * @returns {object[]} of `js/new_values.Box`: `auto`, with what it stands for, then each word; [] with nothing to
 *   choose
 */
function boxes(name) {
  if (!given().some((r) => r.name === name) || (name === "model" && long())) return [];  // no row, or a list
  const set = name === "model" ? terms.offer().set : "";             // what `auto` is there
  const words = [...new Set([AUTO, ...offered(name), shown(name)])];  // the one shown among them, while none is known
  return (words.length > 1 ? words : [])                             // `auto` alone is no choice
    .map((word) => ({ value: word, text: called(name, word), ...(word === AUTO && set ? { dim: set } : {}) }));
}

/**
 * What a person reads for a word.
 * @param {string} name `model` or `effort`
 * @param {string} word as `start` takes it
 * @returns {string} a model's own name, or the word
 */
function called(name, word) {
  return name === "model" ? terms.offer().called(word) : word;       // an effort is its word
}

/**
 * The value a row shows: its press, else the last choice, while it is offered; else `auto`.
 * @param {string} name `model` or `effort`
 * @returns {string} the value
 */
function shown(name) {
  const last = terms.offer(), word = (pressed[last.of] || {})[name] ?? last[name];  // a push never undoes a press
  const free = name === "model" && last.takes === "name";            // nobody can say which there are
  return word === AUTO || last.waiting || free || offered(name).includes(word) ? word : AUTO;  // not known: it stays
}

/**
 * What a start runs with.
 * @returns {string} «Auto», with the model it stands for where that is told, or `opus · auto`
 */
function value() {
  const { of, set, takes } = terms.offer();
  if (takes === "nothing") return `chosen in ${nameOf(getState(), of)}`;  // it can only be read
  const words = given().map((r) => (shown(r.name) === AUTO ? AUTO : called(r.name, shown(r.name))));  // of the rows
  return words.every((word) => word === AUTO) ? ["Auto", set].filter(Boolean).join(" · ") : words.join(" · ");
}

/**
 * What is out of the ordinary about the model: what is offered no more, or how its CLI answered.
 * @returns {string} "": nothing
 */
export function note() {
  const { dropped, of, takes, waiting, why, models, known } = terms.offer(), mine = pressed[of] || {};  // kept; taken
  if (takes === "nothing" || !known || terms.signedOut()) return "";  // the value says it, or there is none
  const gone = ROWS.map((r) => (mine[r.name] === undefined ? dropped[r.name]  // kept once, or taken in this panel
    : mine[r.name] !== shown(r.name) && mine[r.name])).filter(Boolean);
  if (gone.length) return `${gone.join(" and ")} ${gone.length > 1 ? "are" : "is"} no longer offered: Auto`;
  if (why) return why;                                               // it listed none, or could not be asked
  return waiting && !models.length ? `asking ${nameOf(getState(), of)} which models it has…` : "";
}
