// The hound of HAIDES' own start screen, over the downloads: he sits between the two words of the headline, his feet on the cards, a fire at each
// end (`dog.js`, `gate.js` and `mist.js` are the app's files, whole; the first two are fetched when he is near). Three heads, a system for each: they
// look at the pointer; point at a system and its head nods and stays up; take a file, or press him, and he is happy, and the fires flare. Ten looks a
// second while he is in view, none out of sight; one still picture where the system asks for less motion, or once the cloud in the bar has turned
// the fog off. Decoration: nothing of it is told to a reader or takes the focus, and without the script the words stand alone.
"use strict";
{
  const LOOK_MS = 100, HAPPY_MS = 2200, NOD_MS = 900;                        // between two looks; after a file; how long a head nods
  const ROWS = 42, FEET = 26, SIDE = 15, EDGE = 9;                           // cells: the picture's height; his; the fires' light beyond the cards; a fire's middle from their end
  const GROUND = [11, 14, 15], ACCENT = [16, 184, 184], WHITE = [255, 255, 255];  // site.css
  const mix = (from, to, share) => from.map((one, i) => Math.round(one + (to[i] - one) * share));  // so much of the other
  const TONES = new Uint32Array([[0, 0, 0, 0], ...[0.06, 0.11, 0.24, 0.42, 0.8].map((share) => [...mix(GROUND, ACCENT, share), 255]),  // stone, light and flame
    [...mix(ACCENT, WHITE, 0.6), 255], [148, 161, 161, 255], [104, 116, 117, 255], [219, 228, 228, 255], [...ACCENT, 255]]  // a flame's heart; his coat, its shade, its light; the lit square
    .map(([r, g, b, a]) => ((a << 24) | (b << 16) | (g << 8) | r) >>> 0));
  const TONE = { b: 7, s: 8, l: 9, o: 9, t: 10, k: 0 };                      // a letter of his drawing
  const words = document.getElementById("download-h"), cards = [...document.querySelectorAll("#download .columns > div")];
  const calm = matchMedia("(prefers-reduced-motion: reduce)"), fog = document.getElementById("fog"), box = document.createElement("div"), canvas = document.createElement("canvas"), pen = canvas.getContext("2d");
  let dog = null, gate = null, pose = null, cols = 0, cell = 5, picture = null;  // the app's drawings; how he sits; the room
  let at = null, called = -1, since = 0, happy = 0, beat = 0, seen = false, timer = 0;  // the pointer; the head that is meant, from when; until when he is happy; his last look; in view

  box.className = "hound"; box.setAttribute("aria-hidden", "true"); box.append(canvas);  // its place is the style sheet's

  /** The room, in cells of whole pixels of the screen. */
  function place() {
    const fine = devicePixelRatio || 1; cell = Math.max(2, Math.floor(box.clientHeight * fine / (FEET + 1))) / fine;
    cols = 2 * (Math.round(box.clientWidth / cell / 2) + SIDE); canvas.width = cols; canvas.height = ROWS;
    canvas.style.width = `${cols * cell}px`; canvas.style.height = `${ROWS * cell}px`; words.style.setProperty("--dog", `${dog.WIDE * cell}px`); picture = pen.createImageData(cols, ROWS);
  }

  /** Where the pointer is on his own stage, in cells; none: null. */
  function look() {
    if (!at) return null;
    const r = canvas.getBoundingClientRect(), x = (at.x - r.left) / cell - cols / 2 + dog.WIDE / 2, y = (at.y - r.top) / cell - ROWS + FEET;
    return { x, y, over: x > 0 && y > 0 && x < dog.WIDE && y < FEET };
  }

  /** How he sits at the next look: the app's own way, and the head that is meant nods, then stays up. */
  function sit(now) {
    if (now - beat < dog.BEAT_MS) return;
    pose = dog.next(pose, { now, pointer: look(), happy: now < happy, chance: Math.random }); beat = now;
    if (called >= 0 && now >= happy) { pose.lift[called] = now - since < NOD_MS ? 1 - Math.floor((now - since) / 150) % 2 : 1; pose.shut[called] = 0; }
  }

  /** One look: the fires with their light, then the hound. */
  function draw(now) {
    const out = new Uint32Array(picture.data.buffer), lit = 1 + 0.7 * Math.max(0, 1 - Math.max(0, now - happy + HAPPY_MS) / gate.FLARE_MS); out.fill(0);
    const put = (x, y, step) => { const i = x + cols / 2, j = y + ROWS; if (i >= 0 && i < cols && j >= 0 && j < ROWS) out[j * cols + i] = TONES[step]; };
    const ends = [-1, 1].map((way) => way * (cols / 2 - SIDE - EDGE));       // the cards' two ends
    for (const x of ends) gate.glow(put, x, -14, lit);
    for (const x of ends) gate.fire(put, x, -5, 0, now / 1000, lit);
    for (const [key, letter] of dog.dog(pose, 0)) { const [i, j] = dog.placeOf(key); put(i - dog.WIDE / 2, j - FEET, TONE[letter]); }
    pen.putImageData(picture, 0, 0);
  }

  /** The next look, soon enough; none out of sight, and a single one with less motion. */
  function go() {
    clearTimeout(timer); if (!dog || !seen || document.hidden) return;
    if (calm.matches || fog.getAttribute("aria-pressed") === "false") { pose = dog.RESTING; happy = 0; draw(1300 + HAPPY_MS); return; }
    const now = performance.now(); sit(now); draw(now); timer = setTimeout(() => requestAnimationFrame(go), LOOK_MS);
  }

  /** A system is meant, or none; a file is taken. */
  function call(n) { if (n !== called) { called = n; since = performance.now(); } }
  function cheer() { happy = performance.now() + HAPPY_MS; }

  /** He comes: his drawing is fetched, the words make room. */
  async function come() {
    const got = await Promise.all([import("./dog.js"), import("./gate.js")]).catch(() => null); if (!got) return;  // the words stand alone then
    dog = got[0]; gate = globalThis.startGate; pose = dog.RESTING; words.append(box); place();
    new IntersectionObserver(([one]) => { seen = one.isIntersecting; go(); }).observe(words);
    cards.forEach((card, n) => {
      card.addEventListener("pointerenter", () => call(n)); card.addEventListener("pointerleave", () => call(-1));
      card.addEventListener("focusin", () => call(n)); card.addEventListener("focusout", () => call(-1));
      card.addEventListener("click", (e) => { if (e.target.closest("a")) cheer(); });
    });
    addEventListener("pointermove", (e) => { if (e.pointerType !== "touch") at = { x: e.clientX, y: e.clientY }; }, { passive: true });
    addEventListener("pointerdown", (e) => { at = { x: e.clientX, y: e.clientY }; }, { passive: true, capture: true });
    words.addEventListener("pointerdown", (e) => { if (look().over) { cheer(); e.stopPropagation(); } });  // his own: no ring in the fog
    words.addEventListener("mousedown", (e) => { if (look()?.over) e.preventDefault(); });  // no word is marked by it
    addEventListener("resize", () => { place(); go(); }); document.addEventListener("visibilitychange", go); calm.addEventListener("change", go); fog.addEventListener("click", go);
  }
  const near = new IntersectionObserver((all) => { if (all.some((one) => one.isIntersecting)) { near.disconnect(); come(); } }, { rootMargin: "900px" }); near.observe(words);
}
