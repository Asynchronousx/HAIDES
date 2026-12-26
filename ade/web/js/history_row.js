// One row of a list of conversations, as the history panel draws its hidden sessions (`js/panel_history`) and the
// new-session panel its folder's past conversations (`js/panel_resume`): `name · folder · since` on the first line (the
// name strong, the rest dim, a dim word such as `hidden` after them when the backend gives one), under it the first
// prompt's opening words (or the caller's words in their place), at the right what the caller puts there; before the
// name its CLI's sign, when the caller gives one, in a column of its own. Two lines high, in a grid (`edit.css`); the
// chosen one by the panels' one rule (`panel.css`). It decides nothing: every word is the backend's or the caller's. A
// screen reader hears it as any session is heard (`js/row_said`), its second line after it.
import { aloud } from "./aloud.js";                                  // its second line, heard
import { signEl } from "./cli_sign.js";                              // a CLI's sign, in a column of its own
import { write } from "./aria.js";                                   // what a reader is told
import { span } from "./look.js";                                    // the look's small builders
import { entrySaid } from "./row_said.js";                           // the row, heard
import { getState } from "./store.js";                               // the accounts, as last pushed

/**
 * One row.
 * @param {{session_id: string, name: string, folder: string, since: string, prompt: (string|null), mark: (string|undefined)}} e
 *   a hidden session (`model/history_state.HiddenState`) or a past conversation (`model/resumable.ResumableState`)
 * @param {boolean} chosen drawn as the panels' chosen value
 * @param {HTMLElement} acts what stands at the right, over both lines
 * @param {string|null} [sub] the second line's words in place of the prompt (a pending press's)
 * @param {{sign: (string|null), letter: string}|null} [cli] whose sign stands before the name, over both lines' start
 * @returns {HTMLElement} the row
 */
export function historyRow(e, chosen, acts, sub = null, cli = null) {
  const el = div(`history-row${chosen ? " chosen" : ""}`);           // highlighted: the panels' chosen rule
  el.dataset.sid = e.session_id;                                     // read by the checks
  const first = div("history-line");                                 // line 1
  const where = [e.folder, e.since, e.mark].filter((w) => w);        // the dim words, each once, none empty
  first.append(span("name", e.name), span("where", ` · ${where.join(" · ")}`));  // strong, then dim
  write(first, { "aria-label": aloud(first.textContent) });          // where a row is read cell by cell
  const second = div("history-sub");                                 // line 2: the prompt, or the caller's words
  second.textContent = sub !== null ? sub : (e.prompt || "");        // as given
  acts.classList.add("history-acts");                                // at the right, over both lines (edit.css)
  el.append(first, acts, second);                                    // the grid's order (edit.css)
  if (cli) { el.classList.add("signed"); el.prepend(signEl(cli)); }  // the names one under the other, signs before them
  write(el, { "aria-label": entrySaid(getState(), e), "aria-description": aloud(second.textContent) });  // heard
  return el;                                                         // placed by the list
}

/**
 * A block.
 * @param {string} cls its classes
 * @returns {HTMLElement} a div
 */
function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by `edit.css` and `panel.css`
  return el;                                                         // placed by the caller
}
