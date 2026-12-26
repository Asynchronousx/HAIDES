// The elements of the filter's folder offer, each built once and kept (`js/filter_folders` decides what is drawn and
// which line is highlighted; this module only builds and patches): a folder's line kept by its path while its folder is
// offered, the line of the rest, and the small step before the rows. A push changes a line's label, its count or its
// highlight in place; a line is made only when its folder enters the offer and dropped when it leaves (`prune`). The
// line of the rest reads `chevron-right` `n more folders` folded and `chevron-down` `fewer folders` unfolded, in the
// Files tree's own marks. The offer has no title: the panel's head names the sessions, a folder line names itself by its
// icon and its count. The lines «Working» and «Leading» are two of these with another icon and a hover that says what each
// stands for. Heard, a folder's line says that it is one, its icon's part. Nothing here is drawn in the accent.
import { write as tell } from "./aria.js";                           // what a reader is told
import { NAME as LEAD, leadSign } from "./lead_sign.js";             // the one drawing that is not the family's
import { icon, span } from "./look.js";                              // the look's small builders, the icons

const kept = new Map();                                              // a folder's path → its line, while offered
const parts = {};                                                    // the line of the rest and the step, once

/**
 * One folder's line, kept by its path: its icon, its label (cut first), then dim ` · n sessions`, the highlight; a
 * press gives the path its line stands for at that press.
 * @param {object} folder `model.history_state.FolderOffer`; a line of another kind adds its `icon` and its
 *   `title`
 * @param {boolean} lit highlighted by the keys
 * @param {function(string): void} onPress told the folder's path at a press
 * @returns {HTMLElement} the line
 */
export function line(folder, lit, onPress) {
  let el = kept.get(folder.path);                                    // drawn since its folder was offered
  if (!el) {                                                         // it enters the offer
    el = document.createElement("div");                              // not a `.row`: never a list row's press
    el.className = "filter-folder";                                  // highlighted below
    el.dataset.path = folder.path;                                   // its key; read by the press and the harness
    const name = span("name", "");                                   // cut with `…` when long
    name.append(drawing(folder.icon ?? "folder"), document.createTextNode(""));  // first
    el.append(name, span("where", ""));                              // the count, whole
    el.addEventListener("mousedown", (event) => event.preventDefault());  // the field keeps the keys
    el.addEventListener("click", () => onPress(el.dataset.path));    // shown alone
    kept.set(folder.path, el);                                       // kept while offered
  }
  const [name, where] = el.children;                                 // its two parts
  write(name.lastChild, "data", folder.label);                       // the label, in place
  write(el, "title", folder.title ?? "");                            // what it means, where its label does not say
  const n = folder.sessions;                                         // its rows drawn
  const count = `${n} ${n === 1 ? "session" : "sessions"}`;          // in words
  write(where, "textContent", ` · ${count}`);                        // the count, in place
  tell(el, { "aria-label": `${folder.icon ? "" : "folder "}${folder.label}, ${count}` });  // the icon, in words
  el.classList.toggle("chosen", lit);                                // the highlight follows its folder
  return el;                                                         // placed by the list
}

/**
 * A line's icon: the family's, or the sign of the session that leads the others.
 * @param {string} name as the offer has it
 * @returns {SVGElement} the drawing
 */
export function drawing(name) {
  return name === LEAD ? leadSign() : icon(name);
}

/**
 * Forget the lines of the folders that left the offer (made anew if they come back).
 * @param {string[]} paths the folders drawn now
 */
export function prune(paths) {
  for (const path of [...kept.keys()]) if (!paths.includes(path)) kept.delete(path);  // left the offer
}

/**
 * The small step between the offer's last line and the first row, built once: an empty element, hidden, as high as a
 * row's padding below minus a folder line's (edit.css), so that the first row's text stands under the offer's last
 * text as far as a row's text stands under the row before it, at every zoom; not drawn when no row follows it
 * (edit.css).
 * @returns {HTMLElement} the step, kept
 */
export function gap() {
  if (!parts.gap) {                                                  // the first time the offer is drawn
    parts.gap = document.createElement("div");                       // empty, not a `.row`
    parts.gap.className = "filter-folders-gap";                      // hidden, `--s8` − `--s4` high (edit.css)
    parts.gap.setAttribute("aria-hidden", "true");                   // nothing to read
  }
  return parts.gap;                                                  // placed by the list
}

/**
 * The line of the rest, built once: `chevron-right` `n more folders` folded, `chevron-down` `fewer folders` unfolded; a
 * press folds or unfolds; highlighted as a folder line.
 * @param {number} more the folders beyond the six
 * @param {boolean} unfolded every folder drawn
 * @param {boolean} lit highlighted by the keys
 * @param {function(): void} onPress told at a press
 * @returns {HTMLElement} the line, kept
 */
export function fold(more, unfolded, lit, onPress) {
  if (!parts.more) {                                                 // the first time it is offered
    parts.more = document.createElement("div");                      // a line, not a `.row`
    parts.more.className = "filter-folders-more";                    // dim, lit under the pointer (the sheets)
    parts.more.append(icon("chevron-right"), span("name", ""));      // the chevron, then the words
    parts.more.addEventListener("mousedown", (event) => event.preventDefault());  // the field keeps the keys
    parts.more.addEventListener("click", () => onPress());           // folded or unfolded
  }
  const name = unfolded ? "chevron-down" : "chevron-right";          // the Files tree's own marks
  if (parts.more.firstChild.dataset.icon !== name) parts.more.firstChild.replaceWith(icon(name));  // turned
  write(parts.more.lastChild, "textContent", unfolded ? "fewer folders" : `${more} more folders`);  // its words
  parts.more.classList.toggle("chosen", lit);                        // the keys' highlight
  return parts.more;                                                 // placed by the list
}

/**
 * The keys' highlight drawn in place, on the line of `path` (or on the line of the rest), on none else.
 * @param {string|null} path the folder highlighted, or null
 * @param {boolean} onFold the line of the rest highlighted
 */
export function mark(path, onFold) {
  for (const [key, el] of kept) el.classList.toggle("chosen", key === path);  // its line, wherever it stands
  if (parts.more) parts.more.classList.toggle("chosen", onFold);     // or the line of the rest
}

/**
 * Set one property only when it differs (a write of the same value is still a change of the page).
 * @param {object} target an element or a text node
 * @param {string} name the property
 * @param {*} value its value
 */
function write(target, name, value) {
  if (target[name] !== value) target[name] = value;                  // only what changed
}
