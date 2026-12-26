// The small picture beside «Sessions» in Settings (`js/settings_control`): two sessions of the list as the choice in
// force draws them, their names as plain lines. «logo»: the signs of the CLIs there are; «by CLI»: a heading for each
// of two CLIs, or for the one there is, and a session under it; «numbers»: the numbers as the list writes them; «off»:
// the names alone. Its colours are the page's own (settings.css), so it fits every palette; nothing in it moves, and it
// is as tall for every choice, so that nothing under it does. A reader hears the choice's own word instead.
import { mute } from "./aria.js";                                    // seen, never read
import { signEl } from "./cli_sign.js";                              // a CLI's sign, a session's number
import { icon, span } from "./look.js";                              // the chevron of a heading; a span
import { changedIn } from "./same.js";                               // drawn again only when it changed
import { div } from "./settings_builders.js";                        // the panel's builder
import { clis } from "./sources.js";                                 // the CLIs there are

/**
 * The picture's box, still empty.
 * @returns {HTMLElement} placed by the caller
 */
export function picture() {
  return mute(div("settings-picture"));                              // settings.css
}

/**
 * Draw the picture for the choice in force.
 * @param {HTMLElement} el its box
 * @param {object|null} state `model/state.State`: the CLIs
 * @param {string} look `sessions`: `logo`, `by_cli`, `numbers` or `off`
 */
export function drawPicture(el, state, look) {
  const all = clis(state).filter((one) => one.sign || one.letter);   // those with something to draw
  if (!changedIn(el, [look, all.map((one) => [one.sign, one.letter])])) return;  // as it stands
  const [first = null, second = first] = all;                        // whose the two sessions are
  const under = all.length > 1 ? [first, second] : [first];          // one heading with one CLI
  el.replaceChildren(...(look === "by_cli" ? under.flatMap(heading)
    : [first, second].map((cli, i) => line(mark(look, cli, i), i))));  // one below the other
}

/**
 * What stands before a session's name.
 * @param {string} look the choice
 * @param {object|null} cli whose it is; null: no CLI is told yet
 * @param {number} i its place, from 0
 * @returns {HTMLElement[]} one sign or number, or none
 */
function mark(look, cli, i) {
  if (look === "numbers") return [signEl({ letter: `${i + 1}.`, number: true })];  // as `js/sources` `marked`
  return look === "logo" && cli ? [signEl(cli)] : [];                // «off»: the name alone
}

/**
 * A CLI's heading, open, and a session under it.
 * @param {object|null} cli whose
 * @param {number} i its place, from 0
 * @returns {HTMLElement[]} the two lines
 */
function heading(cli, i) {
  const name = span("picture-name head");                            // the CLI's own name, short
  const top = div("picture-line"), below = line([], i);              // the heading; its session
  top.append(icon("chevron-down"), ...(cli ? [signEl(cli)] : []), name);  // as the list has it
  below.classList.add("under");                                      // under the heading's sign
  return [top, below];                                               // in order
}

/**
 * A session's line: what stands before its name, then the name.
 * @param {HTMLElement[]} before a sign, a number, or none
 * @param {number} i its place, from 0: the second name is shorter
 * @returns {HTMLElement} the line
 */
function line(before, i) {
  const el = div("picture-line");                                    // one line of the picture
  el.append(...before, span(i ? "picture-name short" : "picture-name"));  // left to right
  return el;                                                         // placed by the caller
}
