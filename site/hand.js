// The drawn pointer: it shows what a person does in the pictures of the site, as in the film. The page works without it.

/**
 * A pointer over an element. Places are in hundredths of that element, or of another one inside it.
 * @param {HTMLElement} box - what it moves over
 * @returns {{go: Function, at: Function, press: Function, take: Function, drop: Function, away: Function}} glide there; be there at once; press; hold, with what it carries; let go; go away
 */
function hand(box) {
  const own = document.createElement("div");                                 // the pointer and what it carries
  own.className = "hand"; own.setAttribute("aria-hidden", "true");           // it says nothing the words do not
  own.innerHTML = '<svg viewBox="0 0 16 22"><path d="M1 1v16.2l4.1-3.7 2.5 6 3-1.3-2.5-5.8H14z"/></svg>';  // a plain pointer
  box.append(own);
  const wait = (ms) => new Promise((done) => setTimeout(done, ms));          // a moment
  return {
    /** Glide to a place. */
    async go(x, y, of = box) {
      const a = box.getBoundingClientRect(), b = of.getBoundingClientRect();  // where both are now
      own.style.left = `${b.left - a.left + b.width * x / 100}px`; own.style.top = `${b.top - a.top + b.height * y / 100}px`;  // the style sheet lets it glide
      own.classList.add("on");                                               // there to be seen
      await wait(950);                                                       // until it has come
    },
    /** There at once, without a glide. */
    at(x, y) { own.style.transition = "none"; own.style.left = `${x}%`; own.style.top = `${y}%`; own.classList.add("on"); own.offsetWidth; own.style.transition = ""; },
    /** A short press. */
    async press() { own.classList.add("down"); await wait(170); own.classList.remove("down"); },
    /** Pressed and held, with a picture of what it carries. */
    take(picture) { own.classList.add("down"); if (picture) { picture.className = "held"; own.append(picture); } },
    /** Let go. */
    drop() { own.classList.remove("down"); own.querySelector(".held")?.remove(); },
    /** Gone, softly. */
    away() { own.classList.remove("on", "down"); own.querySelector(".held")?.remove(); },
  };
}
