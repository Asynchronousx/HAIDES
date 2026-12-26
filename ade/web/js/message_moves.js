// How what is said to the person comes and goes, everywhere the same (the owner, 26 December: one movement for every
// message, both ways, «just like the quick command does»): from under the window's edge it stands at, and back the way it
// came, in the time and with the curve of the quick commands (`js/quick_bar`): what is said at the foot (`js/keymenu`) and
// the way back of a hidden session (`js/hidden_said`) from the lower edge, the line of a session that needs you
// (`js/notice`) from the upper one. What stands at no edge, the notice of an outside command (`js/marks`) and the question
// of a closing window (`js/closing`), fades in its place, as long.
// A message is gone for the page, for a reader and for a press the moment its owner takes it away; what still moves is a
// picture of it. So nobody waits for a movement, a new message is never held up by the last one, and what lay under it is
// back already. With less motion asked for, and in a window nobody sees, there is no movement and no picture.

const MOTION_MS = 150, MARGIN_MS = 250;                              // as the quick commands'; how late its end may come
const AWAY = {                                                       // where it is while it is not there
  bottom: { transform: "translateY(100%)" },                         // under the lower edge
  top: { transform: "translateY(-150%)" },                           // over the upper one, from which it stands off a little
  place: { opacity: 0 },                                             // nowhere: it has no edge
};
const LAYER = { bottom: 19, top: 21, place: 40 };                    // a picture goes under what comes there meanwhile
const CLEAR = "rgba(0, 0, 0, 0)";                                    // the ground of what has none, as the browser says it

/**
 * A message that was just drawn comes in.
 * @param {HTMLElement} el what is drawn of it
 * @param {string} way a key of `AWAY`
 */
export function comes(el, way) {
  if (still()) return;                                               // it is there
  el.animate([AWAY[way], {}], { duration: MOTION_MS, easing: "ease-out" });  // to its own place and look
}

/**
 * A message is about to be taken away: a picture of it goes out from where it is.
 * @param {HTMLElement} el what is still drawn of it
 * @param {string} way a key of `AWAY`, the one it came by
 */
export function goes(el, way) {
  const at = el.getBoundingClientRect();                             // on its way in too
  if (!at.width || still()) return;                                  // not drawn: nothing to see
  const out = picture(el);
  Object.assign(out.style, { position: "fixed", inset: `${at.top}px auto auto ${at.left}px`, boxSizing: "border-box",
    width: `${at.width}px`, height: `${at.height}px`, minWidth: "0", minHeight: "0", maxWidth: "none", maxHeight: "none",
    margin: "0", transform: "none", zIndex: LAYER[way], pointerEvents: "none" });
  if (out.style.backgroundColor === CLEAR) out.style.backgroundColor = "var(--ground)";  // over what is back under it
  Object.assign(out, { inert: true, ariaHidden: "true" });           // nobody reads it, nothing reaches it
  document.body.append(out);
  const end = () => out.remove();
  out.animate([{}, AWAY[way]], { duration: MOTION_MS, easing: "ease-in", fill: "forwards" }).onfinish = end;
  setTimeout(end, MOTION_MS + MARGIN_MS);                            // a window that draws no frame has no end
}

/**
 * Whether nothing moves now.
 * @returns {boolean} less motion asked for, or a window that nobody sees
 */
function still() {
  return document.hidden || matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/**
 * An element as it is drawn at this moment, with no name, no class and no part in the page: its look is written on it.
 * @param {Element} el the element
 * @returns {Element} the picture
 */
function picture(el) {
  const out = el.cloneNode(false);
  const drawing = out instanceof SVGElement;                         // its attributes are its shape
  for (const name of out.getAttributeNames()) if (!drawing || name === "class") out.removeAttribute(name);
  looks(out, getComputedStyle(el));
  out.append(...beside(el, "::before"));
  for (const child of el.childNodes) {
    if (child instanceof Text) out.append(child.data);
    else if (child instanceof Element && getComputedStyle(child).display !== "none") out.append(picture(child));
  }
  out.append(...beside(el, "::after"));
  return out;
}

/**
 * What a style sheet draws before or after an element's content, a dot's halo or the empty letter that keeps a cut word
 * out of sight (control.css), as an element of the picture.
 * @param {Element} el the element
 * @param {string} which `::before` or `::after`
 * @returns {HTMLElement[]} it, or nothing
 */
function beside(el, which) {
  const look = getComputedStyle(el, which);
  if (!look.content.startsWith('"')) return [];                       // there is none
  const out = document.createElement("span");
  looks(out, look);
  out.textContent = look.content.slice(1, -1);                       // its words, without their quotes
  return [out];
}

/**
 * A look written on an element of the picture, and held as it is.
 * @param {HTMLElement|SVGElement} out the element
 * @param {CSSStyleDeclaration} look what the browser draws now
 */
function looks(out, look) {
  for (const name of look) out.style.setProperty(name, look.getPropertyValue(name));  // every one, in pixels
  Object.assign(out.style, { animation: "none", transition: "none" });
}
