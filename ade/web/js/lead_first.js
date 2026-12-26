// The menu under Cerberus (`js/lead`) while the person has not said yet that one session may lead the others (the
// setting `control` off): one sentence on what leading means, then one line that is pressed twice. The first press says
// what the second one does, in yellow, for five seconds; the second one turns the setting on and lets the session in
// front lead. A closed menu forgets the first press. Nothing else changes the setting but Settings
// (`js/settings_control`), and both only by a person's press in the window: no session can (`ade/model/may`).
import { sendCommand } from "./api.js";                              // the one way out
import { mayLead } from "./lead_words.js";                            // whether one may already
import { getState } from "./store.js";                               // the setting, as pushed last
import { tell } from "./told.js";                                    // the line a screen reader hears
import { WAIT_MS } from "./twice.js";                                // a second press's five seconds

export const OFFER = "Let this session lead the others";             // the sign's hint at rest, and the line's words
const MEANS = "The session that leads does here what you do: it starts other sessions, gives them work and reads their "
  + "answers, stops and moves them; it deletes nothing.";            // the one sentence
const AGAIN = "again: this session leads the others";                // what the second press does
let timer = 0;                                                       // a first press waits; 0: none

/**
 * The menu's lines (`js/popup_menu`).
 * @param {string} session the row's key of the session in front
 * @param {{close: function(): void, refused: function(string, string): void, begins: function(string): void}} at
 *   closes the menu; says a refusal, by the command's name; what follows once it leads
 * @returns {Array<?object>} its entries; null: a rule
 */
export function entries(session, at) {
  return [{ label: MEANS, plain: true }, null,                       // words, then what is pressed
    { id: "first", label: OFFER, said: `${MEANS} ${OFFER}`, room: AGAIN, stay: true,
      run: (relabel) => press(session, relabel, at) }];
}

/**
 * A press on the line: the first says what the second does.
 * @param {string} session the row's key
 * @param {function(string): void} relabel gives the line other words, while the menu is open
 * @param {object} at as `entries` takes it
 */
function press(session, relabel, at) {
  if (timer) { forget(); at.close(); return void allow(session, at); }  // its second press
  timer = setTimeout(() => { forget(); relabel(OFFER); }, WAIT_MS);  // left alone: as before
  relabel(AGAIN); tell(AGAIN);                                       // seen, and heard
}

/**
 * The setting on, then the session leads; the first refusal is said and ends it.
 * @param {string} session the row's key
 * @param {{refused: function(string, string): void, begins: function(string): void}} at as `entries` takes it
 */
async function allow(session, { refused, begins }) {
  if (!mayLead(getState().settings.values)) {                        // changed meanwhile in another window: never lowered here
    const on = await sendCommand("setting", { name: "control", value: "on" });
    if (!on.ok) return refused("setting", on.error);                 // nothing is allowed, and nobody leads
  }
  const led = await sendCommand("lead-on", { session });
  if (!led.ok) return refused("lead-on", led.error);                 // allowed: the next press on the sign is enough
  begins(session);                                                   // its first words, as after any other press
}

/**
 * A first press forgotten: its menu closed.
 */
export function forget() {
  clearTimeout(timer);
  timer = 0;
}
