// The look's small builders, shared by the page's modules: a span with its classes, a small control
// (a glyph or an icon that sends one command when clicked), an icon of the one family the page draws, in cells or as
// thin lines (`js/signs`, `js/line_signs`), a file kind's glyph, a line of code in the syntax colours, a key and its
// word, and `+n,-n` coloured as added and removed lines. They build elements and decide nothing: every word and value
// comes from the caller.
import { write } from "./aria.js";                                   // what a reader is told
import { cellSign } from "./cells.js";                               // a sign on whole pixels of the screen
import { LINE_SIGNS } from "./line_signs.js";                        // the same signs as thin lines
import { SIGNS, signTable } from "./signs.js";                       // the drawings, one family

export const ICONS = SIGNS;                                          // the icons a module may name: the family's
const KIND_ICONS = {                                                 // a file's kind (`model.filekind`) → its glyph
  code: "file-code", text: "file-text", pdf: "file-type", image: "file-image", data: "file-braces",
  table: "file-spreadsheet", archive: "file-archive", binary: "file-digit",
};
const SYNTAX = new Set(["keyword", "string", "comment", "number", "name"]);  // the highlighter's five classes

/**
 * A span with its classes and a text.
 * @param {string} cls its classes
 * @param {string} [text] its text (never HTML)
 * @returns {HTMLElement} the span
 */
export function span(cls, text = "") {
  const el = document.createElement("span");                         // inline
  el.className = cls;                                                // styled by the style sheets
  el.textContent = text;                                             // never HTML
  return el;                                                         // placed by the caller
}

/**
 * An icon of `ICONS`, 16 px (`--icon`; another size: `--sign` in a sheet), in the current text colour (cells.css), in
 * the style the window has (the setting `style`).
 * @param {string} name a key of `ICONS`
 * @param {string} [cls] classes of its own
 * @param {string} [style] `retro` or `minimal`, for one that shows what that is (Settings)
 * @returns {SVGElement} the icon
 */
export function icon(name, cls = "", style = "") {
  return cellSign(signTable(name), cls ? `icon ${cls}` : "icon", name, LINE_SIGNS[name], style);  // once it has a box
}

/**
 * Draw how a helper stands, in the page's own signs: a dot that breathes, as a working session's, while it runs; the
 * family's check once it is done; another word as written. The same mark is not drawn twice.
 * @param {HTMLElement} el the mark's place
 * @param {string} mark as `model/strip` writes it: `◐`, `✓`, `ended`, or ""
 */
export function drawMark(el, mark) {
  if (el.dataset.mark === mark) return;                              // as drawn: the breath goes on
  const runs = mark === "◐", face = runs ? "●" : mark === "✓" ? icon("check") : mark;  // the dot, the sign, the word
  el.dataset.mark = mark;                                            // what it says now, read by the checks too
  el.className = `mark${runs ? " running alive" : ""}`;              // the accent, breathing, while running
  el.replaceChildren(face);                                          // files.css
}

/**
 * The glyph of a file's kind, one per kind, marked `kind-<kind>` so that diff.css colours it by the palette's role for
 * that kind (code blue, data yellow, image purple, table green, pdf red, text and other in the text colour, archive
 * and binary dim; never the state colours' orange, never the selection's accent); a kind of no table, or none, draws a
 * plain file marked `kind-other`.
 * @param {string} [kind] a kind of `model.filekind`
 * @returns {SVGElement} the icon
 */
export function kindIcon(kind) {
  const known = KIND_ICONS[kind] ? kind : "other";                   // a kind of the table, or the plain file's
  return icon(KIND_ICONS[kind] || "file", `file-icon kind-${known}`);  // the kind's drawing, marked for colour
}

/**
 * Append a line of code to `el`, each piece in the colour of its class (diff.css): a diff's lines, a file's, a block of
 * code of a Markdown file.
 * @param {HTMLElement} el the line, with what comes before its text
 * @param {Array<[string, string]>} pieces `[class, text]`: one of the five classes, or `""` for plain text
 * @returns {HTMLElement} `el`
 */
export function coloured(el, pieces) {
  for (const [cls, text] of pieces) el.append(SYNTAX.has(cls) ? span(`syn-${cls}`, text) : text);  // never HTML
  return el;                                                         // placed by the caller
}

/**
 * A key and its word, as the key menu and the empty pane show them: one inline span holding the key (`key-key`, in the
 * text colour, style.css) and the word after a space, so that its text reads `n new session` as before.
 * @param {string} key the chord as drawn (`n`, `↵`, `ctrl+q`)
 * @param {string} word what it does
 * @returns {HTMLElement} the span
 */
export function keyWord(key, word) {
  const el = span("key-word");                                       // inline: the space stays a space
  el.append(span("key-key", key), ` ${word}`);                       // the key bright, the word in its parent's tone
  return el;                                                         // placed by the caller
}

/**
 * A small control: a glyph or an icon in a 24 px box that runs `onClick`. Not focusable, like the tabs: a click
 * moves the focus as a click on any other part of the page does. Its hint is its name: a reader is told it once (an
 * empty description, else the browser gives the hint as one too).
 * @param {string|SVGElement} face the glyph, or an icon of `icon()`
 * @param {string} title its hint and accessible name
 * @param {function(): void} onClick what it does
 * @returns {HTMLElement} the control
 */
export function control(face, title, onClick) {
  const el = span("ctl");                                            // a 24 px box (style.css)
  write(el, { role: "button", "aria-label": title, "aria-description": "" });  // read as a button, by its name
  el.title = title;                                                  // its hint
  el.append(face);                                                   // the glyph or the icon
  el.addEventListener("click", onClick);                             // what it does
  return el;                                                         // placed by the caller
}

/**
 * `+n,-n` as pushed, the added count green and the removed red; a zero side is left out, as is the comma then.
 * @param {{added: number, removed: number}|null} counts the counts, or null when the state has none
 * @returns {HTMLElement} a span, empty without counts
 */
export function counts(counts) {
  const el = span("counts");                                         // at the right of its line
  if (!counts) return el;                                            // nothing pushed: nothing drawn
  if (counts.added) el.append(span("added", `+${counts.added}`));    // green
  if (counts.added && counts.removed) el.append(",");                // both sides: a comma between
  if (counts.removed) el.append(span("removed", `-${counts.removed}`));  // red
  return el;                                                         // placed by the caller
}
