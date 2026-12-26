// The settings panel, in groups named after what they change and one «More»: Look (`Theme` and `Font`, one row
// each that opens its list in place; `Style`, `Text size`, `Zoom`: `js/settings_look`), Alerts (notifications with the
// browser's permission, Sound: `js/settings_alerts`), Sessions (how their list looks: `js/settings_sessions`),
// Remote typing and control (who leads the others: `js/settings_control`), Accounts (a line for each, what can be done about it, one more:
// `js/settings_accounts`), then «More» in a box of its own, closed at every opening, that opens a second
// box with the rows set once (Open on, Corners … the edge peek, the import: `js/settings_more`); then the refusal's
// line, the rule and the foot. Every row has one shape: its word
// at the left, its value or its buttons at the right; each value chosen drawn by the panels' one rule (panel.css).
// Each choice sends its command at once.
// It takes the centre pane like the new-session panel (which panel is open is local to the page). What it
// draws comes from the backend: the palettes (`themes`), the families (`fonts`), the terminal's profiles
// (`profiles`), and `state.settings` / `state.driving` as pushed; a refusal is said on its line, never hidden, and
// a settings file the start could not use is said at the top while it lasts (`state.settings.problems`).
// Its small builders are `js/settings_builders`; each group module builds and draws its rows, handed `send`, the
// values and the reads; this module keeps the panel's life, `send`, the keys, and assembles them.
import { sendCommand } from "./api.js";                              // the one way out
import { write } from "./aria.js";                                   // what a reader is told
import { refused } from "./keymenu.js";                              // a refusal's words, the command named once
import { giveBack, lend } from "./keys_here.js";                    // who had the keys gets them back
import * as accounts from "./settings_accounts.js";                  // the accounts
import * as alerts from "./settings_alerts.js";                      // notifications, Sound
import * as control from "./settings_control.js";                    // who may lead the others
import * as fontGone from "./settings_font_gone.js";                 // the font set is not installed
import * as lookGroup from "./settings_look.js";                     // Theme, Style, Font, Text size, Zoom
import * as more from "./settings_more.js";                          // «More» and the rows set once
import * as sessions from "./settings_sessions.js";                  // how the list of sessions looks
import { box as group, button, div, head, said } from "./settings_builders.js";  // its small builders
import { span } from "./look.js";                                    // the look's small builders
import { tell } from "./told.js";                                    // the line a screen reader hears

let region = null;                                                   // `#panel`, while this panel is open
let parts = null;                                                    // the panel's elements
let last = null;                                                     // the last pushed state
let reads = {};                                                      // the answers of `themes`, `fonts`, `profiles`
let kindAtOpen = null;                                               // the palette's kind when the panel opened

document.addEventListener("ade:panel-shown", (event) => {            // another panel took the centre
  if (!region || event.detail === null || event.detail === "settings") return;  // not open, or this one
  region = parts = null;                                             // this one is gone
  accounts.close();                                                  // and what it had half done
});

/**
 * Show the panel over the centre pane (which panel is open is local to the page).
 * @param {HTMLElement} el the `#panel` region
 */
export function open(el) {
  lend();                                                            // who has the keys gets them back
  region = el;                                                       // the panel's place
  reads = {};                                                        // asked again at each opening
  kindAtOpen = last ? last.settings.kind : null;                     // to say when a change of kind needs restarts
  parts = build();                                                   // its elements
  region.replaceChildren(parts.box);                                 // drawn
  region.hidden = false;                                             // shown
  showTitle("settings", "Settings");                                 // it takes the centre and names it
  parts.box.focus({ preventScroll: true }); region.scrollTop = 0;    // Esc closes it; from its top
  for (const name of ["themes", "fonts", "profiles"]) ask(name);     // the three reads
  draw();                                                            // what is known now
}

/**
 * Hide the panel and give the centre pane back. Its own Esc and buttons give the keys back where they were as it opened;
 * an action that leaves for something else (`js/panels`) closes it without moving them.
 * @param {boolean} [focus] give the keys back (left out: yes)
 * @returns {boolean} whether it was open
 */
export function close(focus = true) {
  if (!region) return false;                                         // not open
  region.hidden = true;                                              // gone
  region.replaceChildren();                                          // nothing left behind
  showTitle(null, "");                                               // the centre comes back
  region = parts = null;                                             // closed
  accounts.close();                                                  // nothing of it goes on
  if (focus) giveBack();                                             // where they were
  return true;                                                       // it was open
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  last = state;                                                      // the settings and who is driving
  if (region) draw();                                                // only while open
}

/**
 * Send one read and draw its answer when it comes.
 * @param {string} name `themes`, `fonts` or `profiles`
 */
function ask(name) {
  const asked = name === "themes" ? sendCommand("themes") : name === "fonts" ? sendCommand("fonts")  // literal names
    : sendCommand("profiles");                                       // (the guard reads each)
  asked.then((answer) => { reads[name] = answer; if (parts) draw(); });  // kept, then drawn
}

/**
 * The panel's elements, built once per opening: the blocks of the column, in their drawn order.
 * @returns {object} the elements by name
 */
function build() {
  const box = div("panel-settings");                                 // one centred column
  const problems = div("settings-problems");                         // a file the start could not use
  box.tabIndex = -1;                                                 // takes the keys (Esc)
  write(box, { role: "group", "aria-labelledby": "pane-title" });    // named as the panel is
  box.addEventListener("keydown", onKey);                            // Esc closes
  const refusal = div("problem settings-said");                      // a refusal, as written
  const foot = div("settings-foot");                                 // `esc close` … the dim line
  foot.append(button("act cancel", "esc close", () => close()), span("spacer"),
    span("dim", "applies at once and is kept for the next start"));       // the panel's words
  const look = fontGone.withLine(lookGroup.build(send, () => last.settings.values, draw, kindAtOpen));
  box.append(problems, head("Look"), group("look", ...look.rows), head("Alerts"), group("alerts", ...alerts.build(send, draw)),  // the groups, in order
    ...sessions.build(send), ...control.build(send), head("Accounts"), accounts.build(box),  // each account, one more
    ...more.build(send, draw, () => ask("themes")),  // «More», closed
    refusal, div("rule rule-last"), foot);                           // the refusal's line; the foot
  return { box, problems, said: refusal, gone: look.el };                           // by name
}

/**
 * Draw what is known now: the pushed settings and the answers of the reads.
 */
function draw() {
  if (!parts || !last) return;                                       // closed, or nothing pushed yet
  const values = last.settings.values;                               // as the backend checked them
  parts.problems.replaceChildren(...last.settings.problems.map((p) => said("", p.message)));  // while they last
  lookGroup.draw(values, reads, last.settings.kind);                 // Theme, Style, Font, Text size, Zoom
  fontGone.draw(parts.gone, values.font, reads.fonts);               // under Font, while it is not there
  alerts.draw(values);                                               // notifications, Sound
  sessions.draw(values);                                             // how the list looks
  control.draw(values);                                              // who may lead
  accounts.draw();                                                   // each account, as pushed
  more.draw(values, reads.profiles);                                 // «More» and what it holds
}

/**
 * Send one change; a refusal is said on the panel's line, an acceptance clears it (the push draws the rest).
 * @param {string} name `palette`, `style`, `font`, `size`, `zoom-in`, `zoom-out`, `corners`, `edge-peek` or
 *   `setting`
 * @param {object} args its arguments
 * @returns {Promise<object>} the answer, for what a group says besides
 */
function send(name, args) {
  const sent = name === "palette" ? sendCommand("palette", args) : name === "font" ? sendCommand("font", args)
    : name === "size" ? sendCommand("size", args) : name === "zoom-in" ? sendCommand("zoom-in", args)
      : name === "zoom-out" ? sendCommand("zoom-out", args) : name === "corners" ? sendCommand("corners", args)
        : name === "edge-peek" ? sendCommand("edge-peek", args)      // the edge peek
          : name === "style" ? sendCommand("style", args)            // how the signs are drawn
            : sendCommand("setting", args);                          // literal names: the guard reads each
  sent.then((answer) => {                                            // once
    if (!parts) return;                                              // closed meanwhile
    parts.said.textContent = answer.ok ? "" : refused(name, answer.error);  // on the panel's line
    tell(parts.said.textContent);                                    // and heard
  });
  return sent;
}

/**
 * The panel's keys: Esc closes it, ↓ ↑ ↵ are the accounts'; Enter in a field is that field's own.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  event.stopPropagation();                                           // the key map is not asked
  if (accounts.key(event)) return;                                   // a walk, a name, a first press forgotten
  if (event.key === "Escape") { event.preventDefault(); close(); }   // `esc close`
}

/**
 * Say which panel takes the centre: the line over the session hides its tabs and shows the title at their place.
 * @param {string|null} name the panel, or null when it closes
 * @param {string} title the words over the panel
 */
function showTitle(name, title) {
  const pane = document.getElementById("pane");                      // the centre
  pane.classList.toggle("panel-open", name !== null);                // it takes the centre (centre.css)
  if (name) pane.dataset.panel = name; else delete pane.dataset.panel;  // read by `js/topline`
  document.getElementById("pane-title").textContent = title;         // over the panel, in the tab row
  document.dispatchEvent(new CustomEvent("ade:panel-shown", { detail: name }));  // the top line redraws
}
