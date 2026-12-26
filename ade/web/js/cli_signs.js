// A row of signs that says whose sessions a list draws: one sign for each CLI, in the text's colour while its sessions
// are listed, grey with a thin stroke across it while they are left out (never told by the colour alone), and with an
// orange dot when one of those left out needs the person. The CLIs that nobody drew a sign for share one
// (`js/cli_units`). The sign says it all, with one CLI as with five: the name is its hint, and what a reader hears. A
// press turns it, or what the caller makes of it: this module decides nothing, it draws what it is given and says which
// was pressed. After them stand the CLIs that are not in the app (`away`), fainter and with no stroke; at the row's other
// end the caller's own buttons (`more`), always on its first line, however many signs there are (cli_row.css).
// Two lists have one: the sessions' (`js/cli_row`) and the history's (`js/panel_history`).
// For a reader it is a toolbar of pressed buttons: one stop for Tab, and one more at a button of the caller's that asks
// for its own (`data-stop`); ← → over them all, ↵ or space presses, Esc gives the keys back; no other key leaves it but
// the window's chords, so none acts on a session meanwhile. A press with the pointer never takes the keys. Each button is kept while its CLI is there, so a push patches it under the keys.
import { write } from "./aria.js";                                   // what a reader is told
import { signEl } from "./cli_sign.js";                              // a CLI's sign
import { units } from "./cli_units.js";                              // what there is one sign for
import { chordOf } from "./keys.js";                                 // a key's name in the key map
import { span } from "./look.js";                                    // the small builders
import { getState } from "./store.js";                               // the window's chords

export const CLASS = "cli-signs";                                    // clis' own sheet (cli_row.css); the key menu's

/**
 * Build an empty row of signs.
 * @param {{name: string, press: function(object): void, leave: function(): void, chord: (function(string): boolean|undefined)}} its
 *   its name to a reader; told the sign pressed (`js/cli_units`); told that Esc gives the keys back; whether it takes a chord itself
 * @returns {{el: HTMLElement, draw: function(object, object[], object=): void, focus: function(): void,
 *   has: function(): boolean}}
 *   its element, placed by the caller; `draw(state, accounts, {away, more})`: the CLIs not in the app, as `patched`
 *   takes them, and the caller's own buttons after them; the keys to its first sign; whether it has them
 */
export function signs({ name, press, leave, chord = () => false }) {
  const el = document.createElement("div"), kept = new Map();        // the row; a sign's id → its button
  const those = span("cli-those"), ends = span("cli-ends");          // the signs; the caller's own, at the other end
  el.className = CLASS; el.append(those, ends);                      // cli_row.css
  write(el, { role: "toolbar", "aria-label": name });                // buttons, one stop for Tab
  el.addEventListener("keydown", (event) => onKey(event, el, leave, chord));  // its own keys
  const draw = (state, accounts, { away = [], more = [] } = {}) => {  // as pushed, or as chosen
    const all = [...units(state, accounts), ...away];                // the signs, in the row's order
    for (const id of [...kept.keys()]) if (!all.some((one) => one.id === id)) kept.delete(id);  // gone
    const lost = has(el);                                            // the keys are in it
    fill(those, all.map((one) => {                                   // each sign
      if (!kept.has(one.id)) kept.set(one.id, button(press));        // a new one
      return patched(kept.get(one.id), one);                         // as it stands now
    }));
    fill(ends, more);                                                // the caller's
    stop(el, buttons(el).find((one) => one.tabIndex === 0 && !own(one)));  // one stop among the signs, always
    if (lost && !has(el)) focus(el);                                 // the one that had the keys left
  };
  return { el, draw, focus: () => focus(el), has: () => has(el) };   // for the list that has it
}

/**
 * What stands in one of the row's two parts, written only when it is another: a button that stays keeps the keys.
 * @param {HTMLElement} part it
 * @param {HTMLElement[]} drawn its buttons, in order
 */
function fill(part, drawn) {
  if (drawn.length !== part.children.length || drawn.some((one, i) => part.children[i] !== one)) part.replaceChildren(...drawn);
}

/**
 * A sign's button, still without its look.
 * @param {function(object): void} onPress a press on it: the sign as drawn last
 * @returns {HTMLElement} the button
 */
function button(onPress) {
  const el = document.createElement("button");                       // pressed by the pointer, ↵ or space
  el.type = "button"; el.className = "cli-tog"; el.tabIndex = -1;    // `stop` gives one of them the stop
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay where they are
  el.addEventListener("click", () => onPress(el.unit));              // the caller's
  return el;                                                         // kept by its sign
}

/**
 * A sign's button as it stands: the drawing, lit, left out or not in the app, its dot, its hint.
 * @param {HTMLElement} el the button
 * @param {object} unit the sign (`js/cli_units`), or `{id, cli, full, away}` of a CLI that is not in the app, `away`
 *   where it is and what a press does about it, in words
 * @returns {HTMLElement} the same button
 */
function patched(el, unit) {
  const { cli, listed, waits, full, away = null } = unit;            // what is drawn of it
  const face = JSON.stringify(cli && [cli.sign, cli.letter]);        // what the button is made of
  if (el.dataset.face !== face) {                                    // another drawing
    el.dataset.face = face;                                          // drawn now
    const mark = span("cli-tog-mark");                               // the sign, the stroke and the dot over it
    if (cli) mark.append(signEl(cli));                               // none of a CLI that left
    el.replaceChildren(mark);                                        // and nothing else
  }
  el.unit = unit;                                                    // what a press turns
  el.dataset.source = unit.id;                                       // whose, for the checks
  const [holds, does] = away || held(unit);                          // what there is of it; what a press does
  el.classList.toggle("off", !away && !listed);                      // grey, with the stroke
  el.classList.toggle("away", Boolean(away));                        // faint, with none
  el.classList.toggle("needs", Boolean(waits));                      // the dot
  const hint = [`${full}: ${holds}`, does].filter(Boolean).join(", ");  // whole
  if (el.title !== hint) el.title = hint;                            // written only when it changed
  write(el, { "aria-label": `${full}, ${holds}`, "aria-description": does,
    "aria-pressed": away ? null : listed });                         // the sign is the words'
  return el;                                                         // placed by `draw`
}

/**
 * What a sign of the app stands for, in words.
 * @param {{n: number, listed: boolean, lists: boolean, waits: boolean}} unit as `js/cli_units` has it
 * @returns {string[]} how many sessions, and whether one needs the person; what a press does, "" with no session
 */
function held({ n, listed, lists, waits }) {
  if (!n) return ["no session", ""];                                 // nothing to leave out
  const it = n === 1 ? "it" : "them", count = `${n} ${n === 1 ? "session" : "sessions"}`;  // in words
  return [`${count}${waits ? ", one needs you" : ""}`,
    lists ? `press to list ${it}${listed ? " all" : ""}` : `press to leave ${it} out`];  // the other way
}

/**
 * The row's keys: ← → move, ↵ and space press, Esc gives the keys back; every other key stops here but the window's
 * chords, and a chord that the caller takes.
 * @param {KeyboardEvent} event the key
 * @param {HTMLElement} el the row
 * @param {function(): void} leave Esc's
 * @param {function(string): boolean} chord takes a chord of the key map: true
 */
function onKey(event, el, leave, chord) {
  const name = chordOf(event), state = getState(), at = document.activeElement;  // its name; the button with the keys
  const tab = event.key === "Tab" ? beside(el, at, event.shiftKey) : null;  // from one stop of the row to the other
  if (tab) { event.stopPropagation(); event.preventDefault(); return void tab.focus(); }  // the key map has a Tab too
  if (event.key === "Tab" || (name && state && state.window_keys.includes(name))) return;  // as anywhere
  event.stopPropagation();                                           // the key map is not asked
  event.preventDefault();                                            // a press is made here, once
  if (event.key === "Escape") return void leave();                   // the row stays as it is
  if (event.key === "Enter" || event.key === " ") return void (event.repeat || at.click());  // one press
  if (name && chord(name)) return;                                   // the caller's own
  const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key], all = buttons(el);  // the way
  if (!step) return;                                                 // no key of the row's
  const next = all[Math.max(0, Math.min(all.length - 1, all.indexOf(at) + step))];  // held at the ends
  stop(el, next); next.focus();                                      // the keys there
}

/**
 * The row's stop beside the one with the keys.
 * @param {HTMLElement} el the row
 * @param {Element} at who has the keys
 * @param {boolean} back shift+Tab: the one before
 * @returns {(HTMLElement|undefined)} it; undefined at the row's end
 */
function beside(el, at, back) {
  const all = buttons(el).filter((one) => one === at || one.tabIndex === 0);  // one, or two with «add»
  return all[all.indexOf(at) + (back ? -1 : 1)];                     // in the drawn order
}

/**
 * Every button of the row that can be pressed, in order, the caller's own after the signs too.
 * @param {HTMLElement} el the row
 * @returns {HTMLElement[]} the buttons
 */
function buttons(el) {
  return [...el.querySelectorAll("button:not(:disabled)")];           // as drawn
}

/**
 * Whether a button is a stop of Tab by itself, whatever the row's one is.
 * @param {HTMLElement} one a button of the row
 * @returns {boolean} the caller asked for it
 */
function own(one) {
  return one.dataset.stop === "own";                                 // set where it is made
}

/**
 * The one button Tab stops at, beside those that are a stop by themselves.
 * @param {HTMLElement} el the row
 * @param {HTMLElement} [one] it; left out: the first
 */
function stop(el, one) {
  const all = buttons(el), at = one || all[0];                       // none: nothing to stop at
  for (const each of all) {                                          // each as it has to be
    const to = each === at || own(each) ? 0 : -1;                    // a stop, or none
    if (each.tabIndex !== to) each.tabIndex = to;                    // written only when it changed
  }
}

/**
 * Whether the keys are in the row.
 * @param {HTMLElement} el the row
 * @returns {boolean} on one of its buttons
 */
function has(el) {
  return el.contains(document.activeElement);                        // whatever is drawn over it
}

/**
 * The keys to the first sign.
 * @param {HTMLElement} el the row
 */
function focus(el) {
  const [first] = buttons(el);                                       // none: nothing to take them
  if (first) { stop(el, first); first.focus(); }                     // one stop
}
