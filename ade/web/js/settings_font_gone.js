// Settings' line under «Font» while the family that is set is not on this computer: it says so, and which one is drawn
// in its place (`js/panel_settings` puts it there and hands in what it knows). Whether a family is there is asked of the
// page itself: the browser never says it, but one that is not there is drawn in the one after it. So some letters are
// measured in it with three others behind it; where each time they are as wide as in that other one alone, it is not
// there.
import { changedIn } from "./same.js";                               // measured again only when something is new
import { div } from "./settings_builders.js";                        // the panel's builders

const LETTERS = "mmmwwwWWiillI1jf@0Oo", BEHIND = ["monospace", "serif", "sans-serif"];  // of very different widths
const GENERIC = new Set([...BEHIND, "mono", "sans", "system-ui", "ui-monospace"]);  // names that no file carries
let brush = null;                                                    // one canvas, never drawn

/**
 * The rows of the group with the line in its place, right under «Font».
 * @param {HTMLElement[]} rows the group's, in order (`js/settings_look`)
 * @returns {{rows: HTMLElement[], el: HTMLElement}} the rows; the line, empty: no height
 */
export function withLine(rows) {
  const el = div("settings-note settings-font-gone");                // dim, as the panel's notes
  const at = rows.findIndex((one) => one.querySelector(".settings-word")?.textContent === "Font");
  return { rows: at < 0 ? [...rows, el] : rows.toSpliced(at + 1, 0, el), el };
}

/**
 * The line as things stand: empty while the family is there.
 * @param {HTMLElement} el the line
 * @param {string} chosen `state.settings.values.font`
 * @param {object} [answer] the `fonts` answer, once it came
 */
export function draw(el, chosen, answer) {
  if (!answer || !changedIn(el, [chosen, answer])) return;           // both are known, and one is new
  const instead = answer.ok && answer.result.system ? answer.result.system : "the system's own monospace";
  el.textContent = installed(chosen) ? "" : `${chosen} is not installed: ${instead} is drawn in its place`;
}

/**
 * Whether the family is there.
 * @param {string} family as set, never a list
 * @returns {boolean} true also for a name that stands for the system's own
 */
function installed(family) {
  if (GENERIC.has(family.toLowerCase())) return true;                // drawn as the system has it
  brush ||= document.createElement("canvas").getContext("2d");
  const wide = (fonts) => { brush.font = `48px ${fonts}`; return brush.measureText(LETTERS).width; };
  const quoted = `"${family.replace(/["\\]/g, "\\$&")}"`;            // as the sheets write it
  return BEHIND.some((other) => wide(`${quoted}, ${other}`) !== wide(other));
}
