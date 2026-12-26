// «Easy from the first click»: HAIDES as it was recorded, from its start to the answered question, and beside it the first four steps. The line at
// their left fills as the recording goes on, and the step that it shows is lit; a press on a step goes there. It plays by itself and without sound
// while it is in view, and nothing of it is fetched before; the button under it, or a press on it, stops it. Where the system asks for less motion it
// waits for a press. Without this script the four steps stand beside the browser's own controls.
"use strict";
{
  const film = document.getElementById("opening"), box = document.getElementById("begins"), halt = document.getElementById("halt");  // the recording, its window, its button
  const steps = [...document.querySelectorAll("#steps > li")], from = steps.map((one) => Number(one.dataset.from));  // the four, and the second at which each begins
  const small = matchMedia("(max-width: 760px)");                            // a phone: a part, near enough to be read
  let halted = matchMedia("(prefers-reduced-motion: reduce)").matches, seen = false;  // it stands until a press; in view

  /** The step that is shown now is lit, and the line stands as far as the recording has come. */
  function tell() {
    const now = film.currentTime, at = from.findLastIndex((one) => one <= now + 0.05);
    steps.forEach((one, n) => {
      const long = (from[n + 1] ?? (film.duration || Infinity)) - from[n];   // s: how long this step is shown
      one.classList.toggle("on", n === at); one.style.setProperty("--far", Math.min(1, Math.max(0, (now - from[n]) / long)));
    });
    const [x, y, by] = steps[at].dataset.near.split(" "); film.style.transformOrigin = `${x}% ${y}%`; film.style.scale = small.matches ? by : "none";
  }

  /** It plays while it is in view and nobody stopped it; the button says what a press does. */
  function go() {
    halt.classList.toggle("pressed", halted); halt.setAttribute("aria-label", halted ? "Play the recording" : "Stop the recording");
    if (halted || !seen) { film.pause(); return; }
    film.play().catch((e) => { if (e.name === "NotAllowedError") { halted = true; go(); } });  // a browser that lets nothing begin by itself
  }

  /** A press on the button or on the recording: stopped, or on again. */
  function turn() { halted = !halted; go(); }

  steps.forEach((one, n) => {                                                // each step's name becomes a button
    const name = one.firstElementChild, press = document.createElement("button");
    press.type = "button"; press.append(...name.childNodes); name.append(press);  // a heading still, and a button in it
    press.addEventListener("click", () => { film.currentTime = from[n]; halted = false; tell(); go(); });
  });
  film.controls = false; halt.hidden = false;                                // its own button in place of the browser's
  halt.addEventListener("click", turn); film.addEventListener("click", turn);
  film.addEventListener("timeupdate", tell); film.addEventListener("seeked", tell); small.addEventListener("change", tell);
  new IntersectionObserver(([one]) => { seen = one.intersectionRatio > 0.5; go(); }, { threshold: [0, 0.5, 0.51, 1] }).observe(box);  // by itself, once most of it is in view
  tell();
}
