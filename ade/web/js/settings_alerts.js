// The settings panel's Alerts group (a part of `js/panel_settings`): desktop notifications, drawn as Corners is
// (`off` `needs you` `all`), with a dim note while the browser has not said yes (the line asks the browser's
// permission itself), and «Sound» (`on` `off`, the notice's soft tap) sent through `setting`. It builds its parts once
// per opening and draws them from the values the panel hands in; every change goes out through the panel's `send`.
// It decides nothing and imports nothing from the panel.
import { choices, div, row } from "./settings_builders.js";          // the panel's small builders

const NOTIFY = [["off", "off"], ["needs", "needs you"], ["all", "all"]];  // the setting's values and their words
const NOTIFY_NOTES = {                                               // the browser's answer, when it is not a yes
  default: "not allowed by the browser yet: a click on needs you or all asks it",
  denied: "blocked by the browser: allow notifications for this address in its site settings",
  none: "this browser has no desktop notifications",
};
let parts = null;                                                    // this opening's elements
let send = null;                                                     // the panel's one way out
let redraw = null;                                                   // the panel's draw, after the browser answered

/**
 * The group's rows, built once per opening of the panel.
 * @param {function(string, object): void} sendTo the panel's `send` (a refusal said on its line)
 * @param {function(): void} onAnswer the panel's draw, called once the browser answered a permission's question
 * @returns {HTMLElement[]} the notifications' line, its note, the line «Sound», in order
 */
export function build(sendTo, onAnswer) {
  send = sendTo;                                                     // every change goes out through it
  redraw = onAnswer;                                                 // the note follows the browser's answer
  parts = { notify: row("Notifications"), notifyNote: div("settings-note settings-notify-note"),  // its note under it
    sound: row("Sound") };                                           // the notice's soft tap
  return [parts.notify.box, parts.notifyNote, parts.sound.box];     // placed by the panel
}

/**
 * Draw the group from what is known now.
 * @param {object} values `state.settings.values`
 */
export function draw(values) {
  drawNotify(values.notify);                                         // desktop notifications
  choices(parts.sound, ["on", "off"], values.sound, (value) => send("setting", { name: "sound", value }));  // its tap
}

/**
 * The notifications' line, drawn as Corners is: its three values, the chosen one inverse; under it, while the setting
 * is not `off` and the browser has not said yes, a dim note saying so (the browser's state, read at each draw).
 * @param {string} chosen `state.settings.values.notify`
 */
function drawNotify(chosen) {
  choices(parts.notify, NOTIFY, chosen, chooseNotify);               // `off` `needs you` `all`
  const allowed = permission();                                      // what the browser lets the page do
  parts.notifyNote.textContent = chosen === "off" || allowed === "granted" ? "" : NOTIFY_NOTES[allowed] || "";
}

/**
 * A click on a value of the notifications' line, the chosen one included: `setting` sent, and for `needs` and `all`
 * the browser's permission asked in this same click while its answer is still `default` (the one way to allow it).
 * @param {string} value `off`, `needs` or `all`
 */
function chooseNotify(value) {
  send("setting", { name: "notify", value });                        // kept by the backend, pushed
  if (value === "off" || permission() !== "default") return;         // nothing to ask
  try {
    Promise.resolve(Notification.requestPermission()).then(redraw, redraw);  // the note follows the answer
  } catch (error) { redraw(); }                                      // a browser that refuses to ask
}

/**
 * The browser's permission to notify: `granted`, `default`, `denied`, or `none` with no `Notification`.
 * @returns {string} the permission
 */
function permission() {
  try { return typeof Notification === "undefined" ? "none" : Notification.permission; } catch (error) { return "none"; }
}
