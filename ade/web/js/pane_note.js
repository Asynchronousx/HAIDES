// The line that the pane says beside a program it shows (`state.terminal.note`), in the element that `js/terminal` keeps
// over the widget. The words are the backend's; `note_click` says what a press does. For most it is the whole line's
// (`js/terminal`, `noteClick`). Over a CLI's sign-in its last words are a control of their own, drawn as New session's
// `esc close`: `esc cancel`, or `cancel` where Esc stays with that CLI (`js/login_leave`).
import { aloud } from "./aloud.js";                                  // its signs, in words
import { write } from "./aria.js";                                   // what a reader is told
import { span } from "./look.js";                                    // the small builder
import { cancel } from "./login_leave.js";                           // the end of a sign-in

const DOT = " · ";                                                   // between the parts of the line

/**
 * Draw the line, when it is another one than the one there.
 * @param {HTMLElement} el the line's element
 * @param {object} pane `state.terminal`
 */
export function draw(el, pane) {
  const text = pane.note || "", out = ["cancel", "leave"].includes(pane.note_click);  // a way out at its end, or none
  if (el.textContent !== text) {                                     // as written, else as it stands
    const at = out ? text.lastIndexOf(DOT) + DOT.length : text.length;  // where the control begins
    const words = span("", text.slice(0, at));                       // what is said
    el.replaceChildren(words, ...(out ? [control(text.slice(at))] : []));
    const heard = aloud(out ? text.slice(0, at - DOT.length) : text);  // a comma for each dot, none at the end
    write(words, heard === words.textContent ? {} : { role: "img", "aria-label": heard });  // read so
  }
  el.hidden = !text || Boolean(pane.card);                           // silent, or a card in the pane's place
  const whole = Boolean(pane.note_click) && !out;                    // the whole line is what is pressed
  el.classList.toggle("opens", whole);                               // a click on it does something
  write(el, { role: whole ? "button" : null, "aria-label": whole ? aloud(text) : null });  // and a reader is told so
}

/**
 * The way out of a sign-in.
 * @param {string} words `esc cancel`, or `cancel`
 * @returns {HTMLElement} the control
 */
function control(words) {
  const el = span("act cancel", words);                              // as the panels' `esc close`
  write(el, { role: "button", "aria-label": "cancel" });             // the key is said by the words over it
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the keys stay where they are
  el.addEventListener("click", cancel);
  return el;
}
