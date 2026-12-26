// The heading of a CLI in the session list, while the list stands by CLI (`by_cli`, `model/by_cli`): what its line has
// that a hand-made group's has not (js/group_line draws both), and its menu (js/group_menu opens it). It is a group of
// the push that names its accounts (`sources`): it folds, counts, says who waits and is moved as any other, but nobody
// gave it its name or its sessions, so it has no field, no pin and no way to end it.
import { sendCommand } from "./api.js";                              // the one way out
import { faceOf, OTHERS } from "./cli_units.js";                     // the sign the row of signs has for it
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import { begin } from "./panel_new.js";                              // New session, on an account
import { called, joined, nameOf, properName, shortName } from "./sources.js";  // what an account is called
import { ONE_LIST } from "./whole_order.js";                         // the other way the list stands

/**
 * What a heading's line shows beside a group's parts, as plain values.
 * @param {object} state `model/state.State`
 * @param {object} group the group as pushed
 * @returns {?{cli: ?object, name: string, whole: string, hint: string}} the drawing of its CLI's sign; the word beside
 *   it (`js/sources` `shortName`: the CLI's name, or the account's own where the CLI has several); both, «Claude Code ·
 *   work», for whoever does not see the sign; what a rested pointer is told, where the word does not say it all: the
 *   whole, or the CLIs that «Others» stands for; null: a group made by hand
 */
export function heading(state, group) {
  if (!group.sources) return null;                                   // made by hand
  if (group.id.endsWith(OTHERS)) {                                   // several CLIs, by one sign
    return { cli: faceOf(state, OTHERS), name: group.name, whole: group.name, hint: names(state, group).join(", ") };
  }
  const [first] = group.sources;                                     // the only one
  const name = shortName(state, first) || group.name;          // its own word; one that left: as pushed
  const whole = properName(state, first) || group.name;              // with its CLI's name always
  return { cli: faceOf(state, first), name, whole, hint: whole === name ? "" : whole };  // drawn by the line
}

/**
 * The entries of a heading's menu: a start on its CLI (under «Others» one for each of them), and the way back.
 * @param {object} state `model/state.State`
 * @param {object} group the heading as pushed
 * @returns {object[]} as `js/popup_menu` takes them
 */
export function entries(state, group) {
  const { account, number } = called(state, group.sources[0]);       // as its line says it
  const starts = group.id.endsWith(OTHERS) ? names(state, group).map((name) => [name,
    group.sources.find((id) => nameOf(state, id) === name)])         // each CLI by its first account
    : [[joined(group.name, account, number), group.sources[0]]];
  return [...starts.map(([name, source]) => ({ label: `New session with ${name}`, run: () => begin({ source }) })),
    { label: `Sessions: ${ONE_LIST}`, run: () => turn(false) }];     // as the control of the row of signs
}

/**
 * The list by CLI, or in the person's own order.
 * @param {boolean} on by CLI
 */
export function turn(on) {
  sendCommand("setting", { name: "by_cli", value: on ? "on" : "off" }).then((answer) => {  // the push draws it
    if (!answer.ok) say(refused("setting", answer.error));           // said, nothing changed
  });
}

/**
 * The CLIs under a heading, each once.
 * @param {object} state `model/state.State`
 * @param {object} group the heading as pushed
 * @returns {string[]} their names, in the accounts' order
 */
function names(state, group) {
  return [...new Set(group.sources.map((id) => nameOf(state, id)))];  // two accounts of one: once
}
