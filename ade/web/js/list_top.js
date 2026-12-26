// When the session list goes to its first row (`js/sessions` asks at every push): the person has narrowed it, or
// widened it, by the lens' words, a folder, «Working», «Leading» or a sign of the CLIs' row, or has changed how it
// stands, by CLI or in one list. The rows are others then, and the place it was scrolled to says nothing any more. Only
// what the person chose is read, never the rows: a session that starts, ends or moves by itself moves no list under the
// hand. The lens closed after a session was opened through it leaves the place alone, since that session is in sight
// there. No element and nothing sent here.
let was = null;                                                      // what was chosen at the last push

/**
 * Whether the person has changed what the list shows since the last push.
 * @param {object} state `model/state.State`
 * @returns {boolean} true: to its first row; never at the first push
 */
export function anew(state) {
  const { filter, only_folder: folder, only_working: working, only_leading: led } = state.view;  // the lens
  const { hidden_sources: out, selected } = state.view;              // the accounts left out; the session in front
  const open = filter !== null, before = was || { open, out, selected };  // the lens' line; what stood before
  const chosen = JSON.stringify([(filter || "").trim(), folder, working, led, state.settings.values.by_cli]);  // but
  const first = was === null, opens = open && !before.open;          // the accounts; the line opened now
  const from = open && !opens ? before.selected : selected;          // the session in front as the line opened
  was = { open, out, chosen, selected: open ? from : selected };     // for the next push
  if (first) return false;                                           // the list as it is found
  if (!open && before.open && before.selected !== selected) return false;  // closed over a session opened through it
  const known = new Set((state.sources || []).map((source) => source.id));  // an account that is gone changed by itself
  const turned = out.some((id) => !before.out.includes(id))          // one more left out …
    || before.out.some((id) => !out.includes(id) && known.has(id));  // … or one back
  return opens || turned || chosen !== before.chosen;                // the line opened, or another choice
}
