// The settings panel's Look group (a part of `js/panel_settings`): `Theme`, one row with the chosen palette's name
// and its six swatches, that opens under it, in place, the palettes' list (each palette with its swatches on its own
// ground) and the note that sessions keep the kind they started with; `Style`, how the app's signs are drawn, each of
// the two choices with three of its own signs before its word; `Font`, one row with the chosen family, that
// opens the families' list (each drawn in itself) or, with no list, a field that takes any family, and its note once
// the terminal's family is known; `Text size` and `Zoom`. A choice applies at once and its list stays
// open; a second press closes it; both
// are closed at every opening of the panel. It builds its rows once per opening and draws them from the values and the
// answers the panel hands in; every change goes out through the panel's `send`. It decides nothing and imports nothing
// from the panel.
import { idOf, listed, write } from "./aria.js";                     // what a reader is told
import { refused } from "./keymenu.js";                              // a refusal's words, the command named once
import { changedIn } from "./same.js";                               // a list drawn again only when it changed
import { button, choices, div, field, fold, foldEnd, row, said } from "./settings_builders.js";  // the panel's builders
import { icon, span } from "./look.js";                              // the look's small builders
import { makeList } from "./scroll.js";                              // lists without a native scroll bar

const SIGNS = ["search", "folder", "clis"];                          // round, square, and the robot
const STYLES = ["retro", "minimal"].map((style) =>                   // `model/settings.STYLES`: each shows what it is
  [style, style, () => SIGNS.map((name) => icon(name, "", style))]);

let parts = null;                                                    // this opening's elements
let send = null;                                                     // the panel's one way out
let opened = { theme: false, font: false };                          // the rows pressed open since the panel opened

/**
 * The group's rows, built once per opening of the panel, `Theme` and `Font` closed.
 * @param {function(string, object): void} sendTo the panel's `send` (a refusal said on its line)
 * @param {function(): object} values the pushed values now (`state.settings.values`)
 * @param {function(): void} redraw the panel's draw, after a press on `Theme` or `Font`
 * @param {string|null} kindAtOpen the palette's kind when the panel opened (dark or light)
 * @returns {HTMLElement[]} the group's elements, top to bottom
 */
export function build(sendTo, values, redraw, kindAtOpen) {
  send = sendTo;                                                     // every change goes out through it
  opened = { theme: false, font: false };                            // closed at every opening
  const press = (name) => () => { opened[name] = !opened[name]; redraw(); };  // a press opens it, a second closes it
  const themes = div("settings-list settings-themes");               // the palettes
  const fonts = div("settings-list settings-fonts");                 // the families
  for (const [el, word] of [[themes, "Theme"], [fonts, "Font"]]) write(el, { role: "radiogroup", "aria-label": word });
  parts = { kindAtOpen, theme: fold("Theme", press("theme")), themes, themeList: makeList(themes),  // clipped lists
    style: row("Style"),                                             // how the signs are drawn
    kind: div("settings-note settings-kind"), font: fold("Font", press("font")), fonts, fontList: makeList(fonts),
    fontField: field("settings-font-field", "a font family", (value) => send("font", { family: value })),
    fontNote: div("settings-note settings-font-note"), size: buildSize(values), zoom: buildZoom() };  // by name
  return [parts.theme.box, themes, parts.kind, parts.style.box, parts.font.box, fonts, parts.fontField.box,
    parts.fontNote, parts.size.box, parts.zoom.box];                 // placed by the panel, in this order
}

/**
 * Draw the group from what is known now; what a closed row holds is hidden.
 * @param {object} values `state.settings.values`
 * @param {object} reads the answers of `themes` and `fonts`, once they came
 * @param {string|null} kind the palette's kind as pushed (dark or light)
 */
export function draw(values, reads, kind) {
  if (changedIn(parts.themes, [values.palette, reads.themes])) {     // a push that changed neither moves no row
  parts.themeList.setRows(themeRows(values.palette, reads.themes));  // the palettes, the chosen one inverse
  }
  parts.kind.textContent = parts.kindAtOpen && kind && kind !== parts.kindAtOpen ? "sessions started before this "
    + `change keep their ${parts.kindAtOpen} theme until they are restarted` : "";  // a session keeps its launch's
  choices(parts.style, STYLES, values.style, (value) => send("style", { value }));  // at once, in every window
  drawFonts(values.font, reads.fonts);                               // the families, or a field
  parts.size.value.textContent = `${values.size} px`;                // the size
  parts.zoom.value.textContent = `${values.zoom} %`;                 // the zoom
  const palettes = reads.themes && reads.themes.ok ? reads.themes.result : [];  // once read
  const t = palettes.find((p) => p.name === values.palette);         // the chosen one's entry
  foldEnd(parts.theme, opened.theme, span("settings-state", values.palette), ...(t && !t.problem ? [chip(t)] : []));
  foldEnd(parts.font, opened.font, span("settings-state", values.font));  // the family
  for (const el of [parts.themes, parts.kind]) el.hidden = !opened.theme;  // built, hidden while closed
  for (const el of [parts.fonts, parts.fontNote]) el.hidden = !opened.font;  // the same
  if (!opened.font) parts.fontField.box.hidden = true;               // the field too (shown only with no list)
}

/**
 * The size row: the word, `−`, the value in 48 px, `+`.
 * @param {function(): object} values the pushed values now
 * @returns {object} its elements
 */
function buildSize(values) {
  const r = row("Text size");                                        // 40 px, the word at the left
  const value = span("settings-size");                               // `13 px`
  const step = (by) => () => send("size", { px: Number(values().size) + by });  // one px each way
  r.end.append(...steps(stepBy("minus", step(-1), "Smaller text"), value, stepBy("plus", step(1), "Larger text")));
  return { box: r.box, value };                                      // by name
}

/**
 * The zoom row: the word, `−`, the percent in 48 px, `+`; each a step of the backend's.
 * @returns {object} its elements
 */
function buildZoom() {
  const r = row("Zoom");                                             // 40 px, the word at the left
  const value = span("settings-size settings-zoom");                 // `100 %`
  r.end.append(...steps(stepBy("minus", () => send("zoom-out", {}), "Zoom out"), value,
    stepBy("plus", () => send("zoom-in", {}), "Zoom in")));          // the size row's order
  return { box: r.box, value };                                      // by name
}

/**
 * One step, a sign in its square frame.
 * @param {string} sign `minus` or `plus`
 * @param {function(): void} act what a press does
 * @param {string} name what it says: its hint, its name
 * @returns {HTMLElement} the button
 */
function stepBy(sign, act, name) {
  const el = button("settings-step", "", act, name);                 // no word: its name says it
  el.append(icon(sign));                                             // as every sign of the window is drawn
  return el;
}

/**
 * Two steps and the value between them: each step tells a reader the value it changes.
 * @param {HTMLElement} less the step down
 * @param {HTMLElement} value where the value is drawn
 * @param {HTMLElement} more the step up
 * @returns {HTMLElement[]} the three, in the drawn order
 */
function steps(less, value, more) {
  for (const el of [less, more]) write(el, { "aria-describedby": idOf(value) });  // `13 px`, read after its name
  return [less, value, more];                                        // placed by the row
}

/**
 * The palettes' rows: name, note, swatches on the palette's own ground; the chosen one inverse.
 * @param {string} chosen `state.settings.values.palette`
 * @param {object} [answer] the `themes` answer, once it came
 * @returns {HTMLElement[]} the rows
 */
function themeRows(chosen, answer) {
  if (!answer) return [];                                            // not yet
  if (!answer.ok) return [said("settings-row", refused("themes", answer.error))];  // said, never an empty list
  const rows = answer.result.map((t) => {                            // one row per palette
    const r = div(`settings-row${t.name === chosen ? " chosen" : ""}`);  // the chosen one inverse
    const failed = t.failed.length ? ` · ${t.failed.join(", ")}: the text colour` : "";  // which roles failed a limit
    r.append(span("settings-name", t.name), span("settings-sub", t.problem ? t.problem.message : t.note + failed));
    if (!t.problem) r.append(chip(t));                               // its swatches
    r.addEventListener("click", () => send("palette", { name: t.name }));  // applied at once
    return r;                                                        // in the list
  });
  listed(rows, "chosen", "radio");                                   // each one of the set, whatever is scrolled past
  return rows;                                                       // given to the list
}

/**
 * A palette's six swatches on its own ground (colours the backend gave, never written here).
 * @param {object} t one entry of `themes`
 * @returns {HTMLElement} the chip
 */
function chip(t) {
  const el = span("settings-chip");                                  // padding 4, gap 4
  el.style.background = t.ground;                                    // the palette's own ground
  for (const colour of t.swatches) {                                 // purple, blue, green, yellow, orange, red
    const sq = span("settings-swatch");                              // 12×12
    sq.style.background = colour;                                    // as derived, limits applied
    el.append(sq);                                                   // in order
  }
  return el;                                                         // at the row's right
}

/**
 * The families, each drawn in itself; with no list, a field that takes any family.
 * @param {string} chosen `state.settings.values.font`
 * @param {object} [answer] the `fonts` answer, once it came
 */
function drawFonts(chosen, answer) {
  const came = Boolean(answer && answer.ok && Array.isArray(answer.result.families));  // a list came
  parts.fontNote.textContent = came && answer.result.terminal ? "the terminal's own first" : "";  // a family read
  parts.fontField.box.hidden = !answer || came;                      // the field without a list
  if (answer && !came && !parts.fontField.input.value) parts.fontField.input.value = chosen;  // as it is now
  if (!changedIn(parts.fonts, [chosen, answer])) return;             // the rows as they are
  if (!came) return parts.fontList.setRows(answer && !answer.ok  // a refusal, said; or none yet
    ? [said("settings-row", refused("fonts", answer.error))] : []);
  const rows = answer.result.families.map((family) => {              // one row per family, the terminal's first
    const r = div(`settings-row settings-font${family === chosen ? " chosen" : ""}`);  // the chosen one inverse
    r.textContent = family;                                          // its name
    r.style.fontFamily = `"${family.replace(/["\\]/g, "\\$&")}", monospace`;  // drawn in itself
    r.addEventListener("click", () => send("font", { family }));     // applied at once
    return r;                                                        // in the list
  });
  listed(rows, "chosen", "radio");                                   // each one of the set
  parts.fontList.setRows(rows);                                      // in the backend's order
}
