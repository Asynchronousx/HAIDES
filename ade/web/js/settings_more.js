// The settings panel's «More» (a part of `js/panel_settings`): one row in a box of its own that says, dim, what it
// holds, and opens a second box under it: «Open on» (three buttons, «start screen» first, the
// setting `start`), Corners (`square` `round`), «Quick commands» (`when asked`, by their key, or
// `always`), «Updates» (`on` `off`, drawn only in the app's own window, `shell_bridge.has()`), the edge peek (`on`
// `off`), each drawn as Corners is; and the line `Import a palette…` with the import's part under it
// (`js/settings_import`). Closed at every opening of the panel; a second press closes it. It builds its rows once per
// opening and draws them from the values the panel hands in; every change goes out through the panel's `send`. It
// decides nothing and imports nothing from the panel.
import { write } from "./aria.js";                                   // what a reader is told
import { span } from "./look.js";                                    // the look's small builders
import { buildImports, drawImports } from "./settings_import.js";    // the import's part (it imports nothing from here)
import { box as group, button, choices, div, field, fold, foldEnd, row, said } from "./settings_builders.js";
import { has as hostWindow } from "./shell_bridge.js";               // the app's own window, or a browser

const SWITCH = ["on", "off"];                                        // a row's two values, as worded
const QUICK = [["asked", "when asked"], "always"];                   // the line at the foot: by its key, or there
const START = [["start_screen", "start screen"], ["as_left", "as I left it"],  // `Open on`: values, words, in order
  ["session_alone", "session alone"]];
const NAMES = "open on, corners, quick commands, edge peek, palettes";  // what it holds, dim
let parts = null;                                                    // this opening's elements
let send = null;                                                     // the panel's one way out
let open = false;                                                    // the second box shown
let importOpen = false;                                              // the import's part shown

/**
 * The row «More» in its box, and the second box it opens, built once per opening of the panel (both closed).
 * @param {function(string, object): void} sendTo the panel's `send` (a refusal said on its line)
 * @param {function(): void} redraw the panel's draw, after a press on «More» or on the import's line
 * @param {function(): void} onImported called after an import (the palettes are read again)
 * @returns {HTMLElement[]} the box of the row, then the second box, in order
 */
export function build(sendTo, redraw, onImported) {
  send = sendTo;                                                     // every change goes out through it
  open = importOpen = false;                                         // closed at every opening
  const toggle = div("settings-import");                             // `Import a palette…`
  toggle.textContent = "Import a palette…";                        // as worded
  toggle.addEventListener("click", () => { importOpen = !importOpen; redraw(); });  // opens or closes
  parts = { toggle, openOn: row("Open on"),                          // what the window opens on
    row: fold("More", () => { open = !open; redraw(); }), corners: row("Corners"),  // a press opens it
    quick: row("Quick commands"), updates: hostWindow() ? row("Updates") : null,
    peek: row("Edge peek"), imports: buildImports({ div, field, button, said }, onImported) };  // the import's part
  parts.box = group("more", parts.openOn.box, parts.corners.box, parts.quick.box,  // the rows set once
    ...(parts.updates ? [parts.updates.box] : []), parts.peek.box, toggle, parts.imports.box);                                              // the import last
  return [group("more-row", parts.row.box), parts.box];              // placed by the panel
}

/**
 * Draw «More» and what it holds from what is known now.
 * @param {object} values `state.settings.values`
 * @param {object} [profiles] the `profiles` answer, once it came
 */
export function draw(values, profiles) {
  foldEnd(parts.row, open, ...(open ? [] : [span("dim settings-more-names", NAMES)]));  // closed: what it holds
  parts.box.hidden = !open;                                          // the second box, built and hidden
  const person = (name) => (value) => send("setting", { name, value });  // the person's setting, pushed back
  choices(parts.openOn, START, values.start, person("start"));       // what the window opens on
  choices(parts.corners, ["square", "round"], values.corners, (value) => send("corners", { value }));  // the corners
  choices(parts.peek, SWITCH, values.edge_peek, (value) => send("edge-peek", { value }));  // the edge peek
  choices(parts.quick, QUICK, values.quick_commands, person("quick_commands"));  // the line of quick commands
  if (parts.updates) choices(parts.updates, SWITCH, values.updates, person("updates"));  // the check
  write(parts.toggle, { role: "button", "aria-expanded": importOpen });  // the import's line opens its part
  drawImports(parts.imports, importOpen, profiles);                  // the import's part
}
