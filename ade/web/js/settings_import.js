// The settings panel's import: the terminal's colour profiles, one click each, then a file's path with its two
// kinds (a palette in this app's own format, an editor's colour theme in JSON), and what the last import answered.
// Each sends `import-palette`; the new palette is listed, never applied. A part of `js/panel_settings`, apart so that
// the panel stays within its budget: it receives the panel's builders and imports nothing from it (one way).
import { sendCommand } from "./api.js";                              // the one way out
import { idOf, write } from "./aria.js";                             // what a reader is told
import { refused } from "./keymenu.js";                              // a refusal's words, the command named once
import { span } from "./look.js";                                    // the look's small builders
import { changedIn } from "./same.js";                               // the profiles drawn again only when they changed
import { tell } from "./told.js";                                    // the line a screen reader hears

const IMPORT_NOTE = "From your terminal's colour profiles, one click each:";  // the import's first words
const FILE_NOTE = "Or a file: a palette, or an editor's colour theme (JSON).";  // its second
const NO_PROFILES = "No terminal colour profiles found.";            // when the machine has none
const PATH = "The file's absolute path";                             // what its field is, to a reader
const KINDS = [                                                      // the file's two kinds: source, words, hint
  ["file", "palette file", "a palette in this app's own format"],
  ["vscode", "theme file", "a colour theme in JSON with a `colors` section; comments allowed"],
];

/**
 * The import's part, built once per opening of the panel: the profiles' line, the file's line, the path with the
 * two kinds' buttons, the answer's line.
 * @param {{div: Function, field: Function, button: Function, said: Function}} make the panel's builders
 * @param {function(): void} onImported called after an import was answered ok (the panel lists the palettes again)
 * @returns {object} its elements, and what an import needs
 */
export function buildImports(make, onImported) {
  const imports = { box: make.div("settings-imports"), make, onImported };  // shown while open
  imports.profiles = make.div("settings-note");                      // the profiles' line
  const note = make.div("settings-note");                            // the file's line
  note.textContent = FILE_NOTE;                                      // as worded
  imports.path = make.field("settings-path", "/absolute/path/to/a-palette.json", () => {});  // Enter alone does nothing
  imports.path.box.append(...KINDS.map(([source, words, hint]) => {  // one button per kind, with its hint
    const el = make.button("settings-btn", words, () => importFile(imports, source), hint);  // sends `import-palette`
    return write(el, { "aria-label": words });                       // named by its words, the hint after them
  }));
  imports.answer = make.div("settings-note settings-answer");        // what the last import answered
  write(imports.path.input, { "aria-label": PATH, "aria-errormessage": idOf(imports.answer) });  // tied to a refusal
  imports.box.append(imports.profiles, note, imports.path.box, imports.answer);  // in order
  return imports;                                                    // by name
}

/**
 * The import's part as known now: shown while open; the profiles one click each, or why none.
 * @param {object} imports what `buildImports` returned
 * @param {boolean} open the part is open
 * @param {object|undefined} answer the `profiles` answer, once it came
 */
export function drawImports(imports, open, answer) {
  imports.box.hidden = !open;                                        // shown while open
  const line = imports.profiles;                                     // the profiles' line
  if (!changedIn(line, answer || null)) return;                      // drawn already: a push moves none of them
  if (!answer) return line.replaceChildren(IMPORT_NOTE);             // not yet
  if (!answer.ok) return line.replaceChildren(imports.make.said("", refused("profiles", answer.error)));  // said
  if (!answer.result || !answer.result.length) return line.replaceChildren(NO_PROFILES);  // none on this machine
  const names = answer.result.map((p) => {                           // each profile
    const el = span(p.importable ? "settings-pick" : "settings-off", p.name);  // a click, or dim
    write(el, { role: "button", "aria-disabled": p.importable ? null : true });  // what it is, to a reader
    if (p.importable) el.addEventListener("click", () => importFrom(imports, "profile", p.id));  // one click
    else el.title = p.reason;                                        // why not
    return el;                                                       // in the line
  });
  line.replaceChildren(`${IMPORT_NOTE} `, ...names.flatMap((el, i) => (i ? [", ", el] : [el])), ".");  // a sentence
}

/**
 * Import the file whose path is typed, as the kind its button says.
 * @param {object} imports what `buildImports` returned
 * @param {string} source `file` or `vscode` (the command's choices, never renamed)
 */
function importFile(imports, source) {
  const value = imports.path.input.value.trim();                     // the path, as typed
  if (value) return importFrom(imports, source, value);              // sent
  answered(imports, "type the file's absolute path first", true);    // nothing to send
}

/**
 * Say what an import answered; a refusal is tied to the path's field.
 * @param {object} imports what `buildImports` returned
 * @param {string} words its words
 * @param {boolean} [failed] it is a refusal
 */
function answered(imports, words, failed = false) {
  imports.answer.textContent = words;                                // under the field
  tell(words);                                                       // and heard
  write(imports.path.input, { "aria-invalid": failed || null });     // the field, or nothing
}

/**
 * Send `import-palette`; the new palette is listed (asked again), never applied: the answer says so.
 * @param {object} imports what `buildImports` returned
 * @param {string} source `file`, `vscode` or `profile`
 * @param {string} value a path or a profile's id
 */
function importFrom(imports, source, value) {
  answered(imports, "importing…");                                   // said
  sendCommand("import-palette", { source, value }).then((answer) => {
    if (!imports.box.isConnected) return;                            // the panel closed meanwhile
    answered(imports, answer.ok ? `imported «${answer.result}»: choose it above to apply it`
      : refused("import", answer.error, "import-palette"), !answer.ok);  // the backend's words, the name once
    if (answer.ok) imports.onImported();                             // listed now
  });
}
