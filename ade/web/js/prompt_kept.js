// A first prompt that was typed in New session and not sent, kept until the panel opens again (`js/panel_new`): the text as it
// was, the folder and the account it was for. It goes once a session has started with it (not when it
// is sent: a start may be refused late), or once the field was left empty. In the page's memory alone: written to no file, told
// to nobody, gone with the window.
let kept = null;                                                     // `{text, folder, source}`, or none

/**
 * The panel closes: what stood in it.
 * @param {string} text the first prompt as typed; empty, or blank: nothing is kept any more
 * @param {string} folder the chosen folder: a row's path, or the field's text; empty: none was named
 * @param {?string} source the account's id ("" is one too: Claude Code's own); null: there is none
 */
export function keep(text, folder, source) {
  kept = text.trim() ? { text, folder: folder || undefined, source } : null;  // an emptied field forgets it
}

/** @returns {?{text: string, folder: (string|undefined), source: ?string}} what the panel opens with; null: nothing was left */
export function left() {
  return kept;                                                       // it stays until it is sent or emptied
}

/**
 * A session runs with this prompt; another one, typed while that start was on its way, stays.
 * @param {string} prompt as it was sent
 */
export function sent(prompt) {
  if (kept && kept.text.trim() === prompt) kept = null;              // gone
}
