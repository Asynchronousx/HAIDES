// Palette, font, size and corners → style variables and the widget's theme: sets every entry of
// `state.settings.vars` on the document's root (one `--<role>` per role, `--font`, `--size`, `--radius`, the one
// corner every box takes, and `--zoom`, the factor every measure takes) and hands `state.settings.ansi`, the font and
// the size as drawn (`drawn_px`: the size times the zoom) to the terminal, so a change
// applies at once to the page and to the widget. The palette's kind sets the root's `color-scheme`, so the
// browser's own parts (a field's caret, its placeholder) read on that ground. The setting `style` is written on the root
// too. The palette's ground, accent and dim and that style, as pushed, are told to `js/window_look` for the host
// window's next start. It computes nothing: no colour is written here, every value is the backend's.
import { page } from "./head_caps.js";                              // the panels' and menus' icons on their words' capitals
import { setTheme } from "./terminal.js";                            // the widget's colours, font and size
import * as windowLook from "./window_look.js";                     // what the host window keeps for its next start

let handed = "";                                                     // what the widget was last given, as text

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const settings = state.settings;                                   // values, vars, ansi, kind
  const root = document.documentElement.style;                       // the variables live on the root
  for (const [name, value] of Object.entries(settings.vars)) root.setProperty(name, value);  // each as pushed
  drawnIn(settings.values.style);                                    // how every sign is drawn
  windowLook.palette(settings.vars, settings.values.style);          // applied: told, sent only if it changed
  root.colorScheme = settings.kind || "";                            // dark or light; the sheet's until a palette
  const font = settings.vars["--font"] || null;                      // the family list, once a palette is derived
  const size = Number(settings.drawn_px) || null;                    // px as drawn: the backend multiplied it
  const given = JSON.stringify([settings.ansi, font, size]);         // what the widget would be handed now
  if (given === handed) return;                                      // unchanged: no refit at every push
  handed = given;                                                    // remembered
  if (font && size) page(font, size, parseFloat(settings.vars["--line-height"]));  // another font or size, another offset
  setTheme(settings.ansi, font, size);                               // the widget recolours and refits
}

/**
 * Say on the root how the signs are drawn: `data-style="minimal"`, thin lines, or nothing, cells («retro»). The sheets
 * and whoever draws a sign read it there (`js/cells`).
 * @param {string} style `state.settings.values.style`
 */
function drawnIn(style) {
  const data = document.documentElement.dataset;                     // the root's own words
  if (style !== "minimal") delete data.style;                        // retro, and whatever is no known word
  else if (data.style !== style) data.style = style;                 // written only when it changed
}
