// Many rows drawn as they come into sight: the first ones at once, the next ones whenever the end of what is drawn comes
// near the pane's lower edge. What is drawn stays. For the views of a file that hold thousands (`js/view_sheet`,
// `js/view_branches`).
import { div } from "./diff.js";                                     // the small builder

const NEAR = "900px 0px";                                            // how near the end is when the next ones are made

/**
 * Rows made as they come into sight.
 * @param {HTMLElement} holder where the rows go
 * @param {HTMLElement} body what scrolls them
 * @param {{count: number, step: number, make: function(number): HTMLElement}} rows how many, how many at a time, one of
 *   them by its number
 * @returns {{end: HTMLElement, reach: function(number): void, drawn: function(): number}} what stands under the rows,
 *   placed by the caller; the rows up to a number made now; how many are made
 */
export function asSeen(holder, body, { count, step, make }) {
  let made = 0;                                                      // the rows in the holder
  const end = div("rows-end");                                       // seen: more are wanted
  const more = () => {                                               // the next ones
    const part = document.createDocumentFragment(), to = Math.min(count, made + step);  // in one go
    for (; made < to; made += 1) part.append(make(made));            // in order
    holder.append(part);                                             // under the others
    if (made >= count) { watch.disconnect(); end.remove(); }         // all of them: nothing to wait for
  };
  const watch = new IntersectionObserver((seen) => {                 // its end came near, or went
    if (!seen.at(-1).isIntersecting) return;                         // out of sight
    more();                                                          // the next ones
    watch.unobserve(end);                                            // asked again from where it stands now:
    if (made < count) watch.observe(end);                            // the rows may not have filled the pane
  }, { root: body, rootMargin: NEAR });                              // before a person reaches it
  watch.observe(end);                                                // once it is in the pane
  more();                                                            // the first ones, at once
  return { end, reach: (to) => { while (made < count && made <= to) more(); }, drawn: () => made };
}
