// The page's fog: the mist of HAIDES' own start screen (`mist.js` is the app's file, whole), fainter, behind everything, and in the bar too. It drifts, lies the
// thicker the nearer the lower edge, parts where a mouse passes and closes behind it; a press on the bare page sends one ring through it. The
// small cloud in the bar turns it off and on: it thins out until none is left, and comes back the same way. Who presses three times in one place meets who lives in it (`dog.js`, the app's file too, fetched
// then). Ten looks a second, twenty-five while a hand moves; none out of sight, and one still picture where the system asks for less motion. It
// is decoration: nothing of it is told to a reader or takes a press. It is there at every visit: one word, «off», is kept for this
// visit alone, and only once the cloud is pressed.
"use strict";
{
  const { FADE_MS, RING_MS, chance, fill } = globalThis.startMist;           // the app's own
  const LOOK_MS = 100, QUICK_MS = 40, KEPT = "haides-fog", MOST = 14;         // between two looks; under a hand; the word's name; how many hands are kept
  const TURN_MS = 1500, LEAST = 0.34;                                        // from all of it to nothing, or back; so little of it leaves no cell
  const STAYS_MS = 5500, COMES_MS = 700, ACROSS = 380;                        // the guest: how long, how fast; about so many cells across the window
  const GROUND = [11, 14, 15], ACCENT = [16, 184, 184], WHITE = [255, 255, 255];  // site.css
  const mix = (from, to, share) => from.map((one, i) => Math.round(one + (to[i] - one) * share));  // so much of the other
  const TONES = new Uint32Array([[0, 0, 0, 0], ...[0.05, 0.09, 0.14, 0.42, 0.24].map((share) => [...mix(GROUND, ACCENT, share), 255]),  // three of the mist; the guest's body and its shade
    [...mix(ACCENT, WHITE, 0.55), 255], [...ACCENT, 255]].map(([r, g, b, a]) => ((a << 24) | (b << 16) | (g << 8) | r) >>> 0));  // its eyes, its lit square
  const TONE = { b: 4, s: 5, l: 6, o: 6, t: 7, k: 0 };                        // a letter of the guest's drawing
  const button = document.getElementById("fog"), calm = matchMedia("(prefers-reduced-motion: reduce)");  // the switch; less motion
  const canvas = document.createElement("canvas"), pen = canvas.getContext("2d"), bare = new Float32Array(0);  // one pixel a cell
  const bar = document.getElementById("bar"), over = document.createElement("span"), strip = document.createElement("canvas"), brush = strip.getContext("2d");  // the same mist on the bar, which hides what is scrolled under it
  let share = 0, from = 0, since = 0;                                        // how much of it there is, 0 to 1; how much there was when it was switched, and when
  let on = false, cols = 0, rows = 0, cell = 4, cells = null, picture = null, none = bare;  // there; its room; its cells; what is drawn; nothing is kept free
  let hands = [], presses = [], guest = null, dog = null, at = null, timer = 0, frame = 0;  // where hands were; the last presses; who is there; its drawing; the pointer

  canvas.className = "fog"; canvas.setAttribute("aria-hidden", "true");      // its place is the style sheet's
  over.className = "bar-fog"; over.setAttribute("aria-hidden", "true"); over.append(strip);  // and the bar's

  /** The room, in cells of whole pixels. */
  function place() {
    cell = Math.max(4, Math.round(innerWidth / ACROSS)); cols = Math.ceil(innerWidth / cell); rows = Math.ceil(innerHeight / cell);
    canvas.width = strip.width = cols; canvas.height = rows; strip.height = Math.ceil(bar.offsetHeight / cell);  // as many rows as the bar covers
    for (const one of [canvas, strip]) { one.style.width = `${cols * cell}px`; one.style.height = `${one.height * cell}px`; }
    picture = pen.createImageData(cols, rows); cells = new Uint8Array(cols * rows); none = new Float32Array(cols * rows);
  }

  /** Softly from what there was to all or nothing. */
  function turn(now) {
    const past = calm.matches ? 1 : Math.min(1, (now - since) / TURN_MS), goal = on ? 1 : 0;
    share = past === 1 ? goal : from + (goal - from) * past * past * (3 - 2 * past);
  }

  /** One look: the mist as it lies now, and the guest over it. */
  function draw(now) {
    turn(now); if (!share && !on) { canvas.remove(); over.remove(); hands = []; guest = null; return; }  // the last of it is gone
    hands = hands.filter((one) => now - one.at < (one.press ? RING_MS : FADE_MS));  // those that still open it
    cells.fill(0);
    if (guest) visit(now);
    fill(cells, { cols, rows, ground: rows - 4, t: now / 1000, share: LEAST + (1 - LEAST) * share, mine: none, veil: none, thin: 0,
      hands: hands.map((one) => ({ ...one, left: 1 - (now - one.at) / (one.press ? RING_MS : FADE_MS) })) });
    const out = new Uint32Array(picture.data.buffer);
    for (let i = 0; i < cells.length; i += 1) out[i] = TONES[cells[i]];
    pen.putImageData(picture, 0, 0); brush.putImageData(picture, 0, 0);       // the bar takes its upper rows, so that nothing ends at its edge
  }

  /** The guest: it comes cell by cell out of the mist, looks at the pointer, and goes the same way. */
  function visit(now) {
    const age = now - guest.came, left = guest.until - now, there = Math.min(1, age / COMES_MS, left / COMES_MS);  // how much of it is there
    if (left <= 0) { guest = null; return; }
    if (now - guest.beat >= dog.BEAT_MS) {
      const seen = at && { x: at.x - guest.x + dog.WIDE / 2, y: at.y - guest.y + dog.HIGH / 2 };  // the pointer, on its own stage
      if (seen) seen.over = seen.x > 0 && seen.y > 0 && seen.x < dog.WIDE && seen.y < dog.HIGH;
      guest.pose = dog.next(guest.pose, { now, pointer: seen, happy: now < guest.happy, chance: Math.random }); guest.beat = now;
    }
    for (const [key, letter] of dog.dog(guest.pose, 0)) {
      const [i, j] = dog.placeOf(key), x = Math.round(guest.x - dog.WIDE / 2) + i, y = Math.round(guest.y - dog.HIGH / 2) + j;
      if (x >= 0 && x < cols && y >= 0 && y < rows && chance(i, j) < there) cells[y * cols + x] = TONE[letter];
    }
  }

  /** The next look, soon enough; none out of sight. */
  function next() {
    if (!canvas.isConnected || calm.matches || document.hidden) return;
    timer = setTimeout(() => { frame = requestAnimationFrame((now) => { draw(now); next(); }); }, hands.length || guest || share !== (on ? 1 : 0) ? QUICK_MS : LOOK_MS);
  }
  function rest() { clearTimeout(timer); cancelAnimationFrame(frame); }      // nothing runs
  function again() { rest(); if (!canvas.isConnected) return; draw(performance.now()); next(); }  // from now on

  /** Turned on or off. */
  function set(wanted) {
    on = wanted; button.setAttribute("aria-pressed", String(on)); button.title = `The fog: ${on ? "on" : "off"}`;
    from = share; since = performance.now();
    if (on && !canvas.isConnected) { place(); document.body.prepend(canvas); bar.prepend(over); }
    if (!on && guest) guest.until = Math.min(guest.until, since + COMES_MS);  // it goes with the fog
    again();
  }

  addEventListener("pointermove", (e) => {
    if (!on || calm.matches || e.pointerType === "touch") return;
    at = { x: e.clientX / cell, y: e.clientY / cell };
    const last = hands.findLast((one) => !one.press), now = performance.now();
    if (last && Math.hypot(at.x - last.x, at.y - last.y) < 3) { last.at = now; return; }  // the same place still
    hands = [...hands, { ...at, at: now }].slice(-MOST);
    if (hands.length === 1) again();                                         // at once, not at the next look
  }, { passive: true });

  addEventListener("pointerdown", async (e) => {
    if (!on || calm.matches || e.button || e.target.closest("a, button, input, summary, video, table, .window, .frame, .lines, .grid, .columns, .ask")) return;
    const x = e.clientX / cell, y = e.clientY / cell, now = performance.now();
    hands = [...hands, { x, y, at: now, press: true }].slice(-MOST); again();  // a ring
    if (guest && Math.hypot(x - guest.x, y - guest.y) < 20) { Object.assign(guest, { happy: now + 1100, until: now + STAYS_MS }); return; }
    presses = [...presses, { x, y, at: now }].filter((one) => now - one.at < 2600 && Math.hypot(x - one.x, y - one.y) < 30);
    if (presses.length < 3) return;                                          // one for each head
    presses = []; dog ??= await import("./dog.js").catch(() => null);
    if (dog) { guest = { x, y, came: performance.now(), beat: 0, happy: 0, until: performance.now() + STAYS_MS, pose: dog.RESTING }; getSelection().removeAllRanges(); }
  });
  addEventListener("resize", () => { if (canvas.isConnected) { place(); again(); } });
  document.addEventListener("visibilitychange", again);
  calm.addEventListener("change", again);

  button.hidden = false;
  button.addEventListener("click", () => { set(!on); try { if (on) sessionStorage.removeItem(KEPT); else sessionStorage.setItem(KEPT, "off"); } catch { /* not kept then */ } });
  let kept = null; try { kept = sessionStorage.getItem(KEPT); } catch { /* a browser that keeps nothing */ }
  set(kept !== "off");
}
