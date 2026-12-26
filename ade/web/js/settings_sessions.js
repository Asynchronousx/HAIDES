// The settings panel's group «Session list» (part of `js/panel_settings`): how the session list looks (`sessions`), one
// of four: each row with its CLI's sign, the list under one heading for each CLI, each row with its number, or the
// names alone (`js/sources` `marked`), with a small picture of it beside the choices (`js/settings_picture`). It builds
// its line once per opening and draws it from the values the panel hands in; every change goes out through the panel's
// `send`, and nothing is imported from the panel.
import { box, choices, head, row } from "./settings_builders.js";    // the panel's small builders
import { drawPicture, picture } from "./settings_picture.js";        // the list in small, as chosen
import { getState } from "./store.js";                               // the CLIs whose signs it draws
import { BY_CLI } from "./whole_order.js";                           // the list under headings, in the one word for it

const LOOKS = ["logo", ["by_cli", BY_CLI], "numbers", "off"];        // `sessions`, and each as worded
const s = { looks: null, small: null, send: null };                  // this opening's

/**
 * The group's head and box, built once per opening of the panel.
 * @param {function(string, object): Promise} send the panel's one way out (a refusal said on its line)
 * @returns {HTMLElement[]} the head, the box
 */
export function build(send) {
  Object.assign(s, { looks: row("Sessions"), small: picture(), send });  // the looks, the one chosen in small
  s.looks.end.before(s.small);                                       // between the word and the choices
  return [head("Session list"), box("sessions", s.looks.box)];       // placed by the panel
}

/**
 * Draw the line from what is known now.
 * @param {object} values `state.settings.values`
 */
export function draw(values) {
  choices(s.looks, LOOKS, values.sessions, (value) => s.send("setting", { name: "sessions", value }));  // one of four
  drawPicture(s.small, getState(), values.sessions);                 // the same choice, drawn
}
