// The settings panel's group «Remote typing and control» (part of `js/panel_settings`): who may lead the others
// (`control`): nobody (`off`, until the person says so), one that they pick with the sign over it (`on`, `js/lead`), or
// any that its person asks, one at a time (`any`). What the right is, stands under the line, and how a session gets it.
// To allow more is asked twice: the first press says under it what it allows, the second one does it; five seconds,
// another value or a closed panel forget the first. To allow less is one press, and ends at once what a session had by
// it (`usecases/lead`): what goes on then is said. It builds its lines once per opening and draws them from the values
// the panel hands in; every change goes out through the panel's `send`, and nothing is imported from the panel.
import { write } from "./aria.js";                                   // what a reader is told
import { news } from "./keymenu.js";                                 // what goes on without the one that led
import { leadSign } from "./lead_sign.js";                           // Cerberus, as he stands over a session
import { mayLead, overWords } from "./lead_words.js";                // whether one may at all; the end in words
import { span } from "./look.js";                                    // the look's small builders
import { box, choices, div, head, row } from "./settings_builders.js";  // the panel's small builders
import { tell } from "./told.js";                                    // the line a screen reader hears
import { WAIT_MS } from "./twice.js";                                // a second press's five seconds

const HEAD = "Remote typing and control";                            // the group
const WHO = [["off", "nobody"], ["on", "one you pick"], ["any", "any, one at a time"]];  // each value as worded, the least first
const RIGHT = "The session that leads types into the others: it starts them, gives them work, reads their answers, stops "
  + "and moves them. It deletes nothing.";                           // always in sight
const ASKED = { on: "Press again: the session you pick then does here what you do: it starts other sessions, gives them "
    + "work, stops and moves them. It deletes nothing",              // what a first press says
  any: "Press again: any session can then lead the others, one at a time, also one that a page it has read talked into it." };
const s = { line: null, means: null, note: null, send: null, values: null, drawn: null,  // this opening's
  first: "", timer: 0 };                                             // the value pressed once; its end

/**
 * The group's head and box, built once per opening of the panel.
 * @param {function(string, object): Promise} send the panel's one way out (a refusal said on its line)
 * @returns {HTMLElement[]} the head, the box
 */
export function build(send) {
  forget();                                                          // a press of an opening before
  Object.assign(s, { line: row("Who leads the others"), means: div("settings-note settings-means"),
    note: div("settings-note settings-asked"), send, drawn: null });
  return [head(HEAD), box("control", s.line.box, s.means, s.note)];  // placed by the panel
}

/**
 * Draw the lines from what is known now.
 * @param {object} values `state.settings.values`
 */
export function draw(values) {
  s.values = values;                                                 // what a press is judged by
  if (!raises(s.first)) forget();                                    // it is so already: nothing is asked
  if (s.drawn !== values.control) {                                  // the sentence, once for each value
    s.drawn = values.control;
    s.means.replaceChildren(RIGHT, ...how(values.control));
  }
  s.note.textContent = s.timer ? ASKED[s.first] : "";                // while the first press waits
  choices(s.line, WHO, values.control, choose);                      // the one chosen is as it is, not as asked
}

/**
 * How a session gets the right, by the value.
 * @param {string} value `control`
 * @returns {(string|Node)[]} the sentence more, with a blank before it; none while nobody may
 */
function how(value) {
  if (!mayLead({ control: value })) return [];
  if (value === "any") return [" Say it to any session: run ", span("settings-run", "haides lead"), ", then what you want done."];
  const sign = write(span("settings-sign"), { role: "img", "aria-label": "Cerberus" });  // the drawing has no words
  sign.append(leadSign(false));                                      // grey, as over a session at rest
  return [" You pick it with ", sign, " over the session."];
}

/**
 * Whether a value allows more than the one there is.
 * @param {string} value `off`, `on`, `any`; "" for none
 * @returns {boolean} it is asked twice
 */
function raises(value) {
  const place = (one) => WHO.findIndex(([name]) => name === one);
  return place(value) > place(s.values.control);
}

/**
 * A press on a value: less at once, more at the second press.
 * @param {string} value `off`, `on` or `any`
 */
function choose(value) {
  const second = Boolean(s.timer) && s.first === value;              // the first one on this value still waits
  forget();                                                          // spent, or given up
  if (second || !raises(value)) {                                    // the value there is, too: it may stand so elsewhere
    s.send("setting", { name: "control", value }).then((answer) => {
      if (answer.ok && answer.result.over) news(overWords(answer.result));  // one led until now
    });
  } else {                                                           // the first one: nothing is sent
    s.first = value;
    s.timer = setTimeout(() => { forget(); draw(s.values); }, WAIT_MS);
    tell(ASKED[value]);                                              // and heard
  }
  draw(s.values);                                                    // the line under it, or none
}

/**
 * Forget a first press.
 */
export function forget() {
  clearTimeout(s.timer);                                             // its end too
  s.first = "";
  s.timer = 0;
}
