// The front page's film, a file of the site itself (the page's policy refuses any other): it starts by itself, silent
// and from its first picture, once more than half of it is in view, and nothing of it is fetched before that; its sound
// comes only when it is asked for, and fades as the film leaves the view; pause and play, back to the beginning, its
// position, the whole screen. Where less motion is asked for it stands still, its play button in sight. Its length is
// the `max` of its seek bar, written in the page and nowhere else. Without this file the browser's own controls are
// there. No request of its own, no storage, no cookie.
const film = document.getElementById("film"), frame = document.getElementById("frame");  // the film, its frame
const mute = document.getElementById("mute"), pause = document.getElementById("pause");  // its sound; pause and play
const again = document.getElementById("again"), seek = document.getElementById("seek");  // its beginning; its position
const grow = document.getElementById("grow");                                // the whole screen
const SHOWN_MOVE = 2000, SHOWN_TAP = 3000, CUE_SHOWN = 4000;                 // ms: after a move, a tap; the sound's cue
const HALF = 0.5, GONE = 0.03;                                               // parts of the film in view: it starts, it rests
let stopped = matchMedia("(prefers-reduced-motion: reduce)").matches;        // it waits for a press: less motion, or a pause
let started = false, tapped = false, dragging = false;                       // it has played; a finger; the seek bar held
let seen = 0, vol = 0, want = 0, ticking = false, sleep = 0;                 // its part in view; its volume, where to; timers

/** The volume moved a step towards `want` each frame: a fade, never a cut. */
function fade() {
  vol += (want - vol) * 0.12;                                                // a step
  if (Math.abs(want - vol) < 0.004) vol = want;                              // arrived
  film.volume = Math.min(1, Math.max(0, vol));                               // heard
  ticking = vol !== want; if (ticking) requestAnimationFrame(fade);          // on until arrived
}

/** The volume that belongs to the part in view: whole from 70 percent on, none under 15. */
function aim() {
  want = film.muted ? 0 : Math.min(1, Math.max(0, (seen - 0.15) / 0.55));    // its target
  if (!ticking) { ticking = true; requestAnimationFrame(fade); }             // on its way
}

/** The buttons say what is: the crossed speaker while it is silent, the triangle while it stands still. */
function draw() {
  mute.classList.toggle("pressed", film.muted);                              // the crossed speaker
  mute.setAttribute("aria-pressed", String(film.muted));                     // «Mute», pressed or not
  pause.classList.toggle("pressed", film.paused);                            // the triangle
  pause.setAttribute("aria-label", film.paused ? "Play the film" : "Pause the film");  // said
  frame.classList.toggle("playing", !film.paused);                           // while it stands still its controls stay
}

/** Played: the first time with the sound's button in sight for a moment. */
function play() {
  if (!started) {                                                            // the first time
    started = true; frame.classList.add("fresh");                            // there is a sound to ask for
    setTimeout(() => frame.classList.remove("fresh"), CUE_SHOWN);            // said long enough
  }
  film.play().catch(draw);                                                   // refused: it stands still, its controls in sight
}

/** A press: paused, or played again; what the person chose outlasts the scroll. */
function toggle() {
  stopped = !film.paused;                                                    // pausing now, or playing
  if (stopped) film.pause(); else play();                                    // done
}

/** The controls shown, then hidden once the pointer has rested. */
function wake() {
  frame.classList.add("awake"); clearTimeout(sleep);                         // shown, the old timer dropped
  sleep = setTimeout(() => frame.classList.remove("awake"), tapped ? SHOWN_TAP : SHOWN_MOVE);  // hidden again
}

/**
 * A second of the film as a time.
 * @param {number} s the seconds
 * @returns {string} «1:05»
 */
function clock(s) { return `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`; }

/** The seek bar follows the film, unless it is held. */
function drawSeek() {
  if (!dragging) seek.value = film.currentTime;                              // where the film is
  seek.style.setProperty("--at", `${(seek.value / seek.max) * 100}%`);       // the played part drawn
  seek.setAttribute("aria-valuetext", `${clock(Number(seek.value))} of ${clock(Number(seek.max))}`);  // said as a time
}

/**
 * The film moved to a second of its own.
 * @param {number} s where; outside the film, its nearer end
 */
function goTo(s) {
  film.currentTime = Math.max(0, Math.min(s, Number(seek.max)));             // moved
  drawSeek(); wake();                                                        // drawn, the controls in sight
}

/**
 * What the scroll does: in view it plays, out of view it rests, unless it waits for a press; its sound follows.
 * @param {IntersectionObserverEntry[]} news the last one says the part in view
 */
function place(news) {
  seen = news[news.length - 1].intersectionRatio;                            // its part in view
  if (seen > HALF && !stopped && film.paused) play();                        // in view: by itself, silent
  if (seen < GONE && !film.paused) film.pause();                             // out of view: it rests
  aim();                                                                     // its sound with it
}

film.controls = false; film.muted = true; film.loop = true; film.volume = 0;  // the browser's controls gone; silent; on and on
frame.querySelectorAll("[hidden]").forEach((one) => { one.hidden = false; });  // the page's own controls instead
grow.hidden = !document.fullscreenEnabled;                                   // a browser that gives no whole screen
draw(); drawSeek();                                                          // as it stands

for (const kind of ["play", "pause", "volumechange"]) film.addEventListener(kind, draw);  // each change drawn
for (const kind of ["timeupdate", "seeked"]) film.addEventListener(kind, drawSeek);  // and where it is
film.addEventListener("click", () => {                                       // a press on the film itself
  if (!tapped || frame.matches(".awake, :not(.playing)")) toggle();         // paused, or played again
  wake();                                                                    // a finger's first press only shows the controls
});
pause.addEventListener("click", () => { toggle(); wake(); });                // the same as a press on the film
again.addEventListener("click", () => { stopped = false; goTo(0); play(); });  // from its first picture
mute.addEventListener("click", () => {                                       // the one way to its sound
  film.muted = !film.muted; vol = 0; film.volume = 0;                        // off at once; on from nothing
  aim(); wake();                                                             // and faded in, as much as it is in view
});
seek.addEventListener("input", () => { dragging = true; goTo(Number(seek.value)); });  // moved by the hand
seek.addEventListener("change", () => { dragging = false; drawSeek(); });    // let go
seek.addEventListener("keydown", (e) => {                                    // the arrows: five seconds a press
  const step = { ArrowLeft: -5, ArrowDown: -5, ArrowRight: 5, ArrowUp: 5 }[e.key];  // which way
  if (step) { e.preventDefault(); goTo(film.currentTime + step); }           // the bar's own small step skipped
});
grow.addEventListener("click", () => {                                       // the whole screen, or back
  (document.fullscreenElement ? document.exitFullscreen() : frame.requestFullscreen()).catch(() => {});
});
document.addEventListener("fullscreenchange", () => {                        // by the button, or by Esc
  const on = document.fullscreenElement === frame;                           // the film's own
  grow.classList.toggle("pressed", on); grow.setAttribute("aria-label", on ? "Reduce the film" : "Enlarge the film");
});

frame.addEventListener("pointerdown", (e) => { tapped = e.pointerType === "touch"; });  // a finger, or not
frame.addEventListener("pointermove", (e) => { if (e.pointerType !== "touch") wake(); });  // a mouse over it
frame.addEventListener("pointerleave", (e) => {                              // and off it
  if (e.pointerType !== "touch") { clearTimeout(sleep); frame.classList.remove("awake"); }  // hidden at once
});
new IntersectionObserver(place, { rootMargin: "-56px 0px 0px",               // the bar at the top hides that much
  threshold: [0, GONE, 0.15, 0.25, 0.35, 0.45, HALF + 0.01, 0.6, 0.7, 1] }).observe(frame);
