// The window's title, the one writer of `document.title`: the page's own name (the document's first title, «HAIDES»
// in index.html, read once when this module loads: `NAME`) while no session needs you, else that name, a comma, the
// number and the Sessions head's own words: «HAIDES, 1 needs you», «HAIDES, 2 need you». The number is the backend's
// (`state.need_you`). The host window shows the title in the desktop's task list; the page's own words that name the
// product (`js/main`'s banner, `js/topbar`'s name) take `NAME`, never the title as it stands. Nothing is decided here.

export const NAME = document.title;                                  // the page's own name, before any push
let written = NAME;                                                  // the title as last written

/**
 * How many sessions need you, in the Sessions head's own words.
 * @param {number} n how many, more than none
 * @returns {string} «1 needs you», «2 need you»
 */
export function needWords(n) {
  return `${n} ${n === 1 ? "needs" : "need"} you`;                   // one word more for one
}

/**
 * Draw the pushed state; called at every push.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const n = Number(state.need_you) || 0;                             // the sessions that need you, as pushed
  const title = n > 0 ? `${NAME}, ${needWords(n)}` : NAME;              // the Sessions head's words
  if (title === written) return;                                     // unchanged: nothing written
  written = title;                                                   // remembered
  document.title = title;                                            // the window's title
}
