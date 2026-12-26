// The one step at the launch layer's going (`#launch`, launch.css: gone by CSS once a state is drawn): its lit square
// breathes, the start card's is still. Called once by `js/main`, just before the first state marks the root ready:
// with the layer on (`data-launch`, js/first_paint) and the card's mark on screen, the card's lit square takes the
// layer's opacity as it stands, then rises to 1 in 240 ms from the next frame; the inline styles go at its end.
// Under reduced motion, in a plain browser, or with no card's mark: nothing.
const RISE = "opacity 240ms ease-out";                               // the lit square's one step to still

/**
 * Hand the layer's breath to the start card's lit square.
 * @returns {boolean} true when the card's lit square took the layer's opacity
 */
export function handOver() {
  const root = document.documentElement;                             // where the layer's switch is
  if (!root.hasAttribute("data-launch") || root.dataset.state === "ready") return false;  // no layer, or gone
  if ("scene" in root.dataset) return false;                         // the picture stands there: no square breathes
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return false;  // the layer is still: nothing to hand
  const box = document.querySelector("#pane .card-mark-box");       // the start card's mark, when shown
  const lit = box && !box.hidden ? box.querySelector(".mark-lit") : null;  // its lit square
  const from = document.querySelector("#launch .launch-lit");       // the layer's lit square
  if (!lit || !from || !(box.getBoundingClientRect().width > 0)) return false;  // not on screen
  lit.style.opacity = getComputedStyle(from).opacity;               // where the breath stands now
  void getComputedStyle(lit).opacity;                                // that value styled before the step
  const done = () => { lit.style.removeProperty("transition"); lit.style.removeProperty("opacity"); };  // the sheet's
  lit.addEventListener("transitionend", done, { once: true });       // at the step's end
  lit.addEventListener("transitioncancel", done, { once: true });    // or if it is cut
  requestAnimationFrame(() => { lit.style.transition = RISE; lit.style.opacity = "1"; });  // from the next frame
  return true;                                                       // handed
}
