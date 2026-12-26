// One phase for everything that breathes. A working mark carries the class `alive`, a waiting session's dot `waits`
// (written by the module that draws it): accent.css gives its aura layer (the mark's `::after`) the animation `breath` (the layer's
// opacity), one period long (`--breath`, style.css). A
// pseudo-element's animation is not in its element's own list: the mark's list is read with its subtree, which holds
// the layer's (a mark has no child). Each such animation starts when its mark is drawn, a new row, a
// class given, a region shown again, a row selected, so two marks would breathe out of step. One listener on the
// document, for every mark at once, sets the `startTime` of each one that starts to the whole multiple of its
// own period at or before it (the period read from the animation's own timing): every mark then breathes as if it
// had started with the document. Nothing calls this module where the class is written; under reduced motion no
// animation starts and nothing happens here. Imported once, for its listener alone, by `js/sessions` (the page's one
// module graph, from `js/main`: `index.html` loads no other module; its one classic script, `js/first_paint.js`, runs
// before this graph and imports nothing).
const NAME = "breath";                                               // the animation's name (accent.css)

/**
 * An animation started: when it is the breath, its start moved back onto the document's phase.
 * @param {AnimationEvent} event the `animationstart`, bubbled to the document
 */
function align(event) {
  if (event.animationName !== NAME) return;                       // another animation
  const target = event.target;                                       // the mark that breathes, or whose layer does
  for (const anim of target.getAnimations({ subtree: true })) {      // its running animations and its layer's
    if (anim.animationName !== NAME || anim.startTime === null) continue;  // another one, or not started yet
    const period = Number(anim.effect.getTiming().duration);         // one breath, in ms
    if (!(period > 0)) continue;                                     // no period to align on
    anim.startTime = Math.floor(anim.startTime / period) * period;   // the whole period at or before it
  }
}

document.addEventListener("animationstart", align);                  // one listener for every mark
