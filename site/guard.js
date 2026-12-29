// The hound of HAIDES' own start screen (`dog.js`, the app's file, whole) on the upper edge of two windows of this page. He does there what the app does:
// a session that asks lights one pair of his eyes, and he turns to it. On the first screen he watches the six (`live.js` says who asks); beside «How many
// sessions do you have open?» he does what the answer needs: with one session two of his heads sleep, with too many they look everywhere, and where one
// session leads the others he has the colour that the app gives him then. Pressed, he is happy, and says what he is. On a phone,
// where the table of the CLIs has icons for a head, he comes to the middle of the screen when one is pressed and says whose it is. Nine looks a second while he is in
// view, none out of sight; one still picture where the system asks for less motion, or once the cloud in the bar has turned the fog off. Decoration:
// nothing of it is told to a reader or takes the focus, and without the script the windows stand alone.
"use strict";
{
  const LOOK_MS = 110, HAPPY_MS = 1700, HERE_MS = 1600, WOOF_MS = 2600, NAMED_MS = 2000, GONE_MS = 660;  // between two looks; after a press; how long a hand counts as here; how long his words stand, and a name; how long he takes to go (site.css)
  const calm = matchMedia("(prefers-reduced-motion: reduce)"), fog = document.getElementById("fog");
  const tones = (all) => Object.fromEntries(Object.entries(all).map(([letter, [r, g, b]]) => [letter, ((255 << 24) | (b << 16) | (g << 8) | r) >>> 0]));
  const COAT = tones({ b: [148, 161, 161], s: [104, 116, 117], l: [219, 228, 228], t: [16, 184, 184], o: [255, 143, 63] });  // site.css; an eye that is asked for: orange
  const LEADS = tones({ b: [16, 184, 184], s: [11, 124, 124], l: [150, 226, 226], t: [219, 228, 228], o: [235, 87, 87] });  // the app's hound while a session leads: the accent, red eyes
  let hand = null, came = -HERE_MS, dog = null;                              // where the pointer is, since when; his drawing, once it is fetched

  /**
   * A hound on a window's edge.
   * @param {HTMLElement} box what holds him: the window, or what the window is the first part of
   * @param {function(number): {need?: number, at?: ?{x: number, y: number}, sleep?: number[], leads?: boolean}} sees what he sees at a moment: how many ask, where he looks (in the browser's window), which heads sleep, whether he leads
   */
  function guard(box, sees) {
    const own = document.createElement("div"), canvas = document.createElement("canvas"), says = document.createElement("span"), pen = canvas.getContext("2d");
    own.className = "guards"; own.setAttribute("aria-hidden", "true"); own.append(canvas, says); box.append(own);
    canvas.width = dog.WIDE; canvas.height = dog.HIGH; const picture = pen.createImageData(dog.WIDE, dog.HIGH), out = new Uint32Array(picture.data.buffer);
    let pose = dog.RESTING, seen = false, timer = 0, beat = 0, happy = 0, need = 0, times = 0, quiet = 0;  // how he sits; in view; his next look; the last; until when he is happy; how many asked; how often he was pressed

    /** What he looks at, in his own cells: a hand that moves near, else what `sees` says. */
    function looks(now, at) {
      const from = now - came < HERE_MS && hand ? hand : at; if (!from) return null;
      const r = canvas.getBoundingClientRect(), x = (from.x - r.left) / r.width * dog.WIDE, y = (from.y - r.top) / r.height * dog.HIGH;
      return { x, y, over: from === hand && x > 0 && y > 0 && x < dog.WIDE && y < dog.HIGH };
    }

    /** One look: how he sits, then his picture. */
    function draw(now, still) {
      const { need: asks = 0, at = null, sleep = [0, 0, 0], leads = false } = sees(now);
      if (asks < need) happy = now + HAPPY_MS; need = asks;                  // somebody has the answer
      if (still) pose = { ...dog.RESTING, shut: sleep };
      else if (now - beat >= dog.BEAT_MS) { beat = now; pose = dog.next(pose, { now, pointer: looks(now, at), happy: now < happy, chance: Math.random }); pose.shut = pose.shut.map((shut, n) => (sleep[n] && now >= happy ? 1 : shut)); }
      const paint = leads ? LEADS : COAT; out.fill(0);
      for (const [key, letter] of dog.dog(pose, leads ? 3 : asks)) { const [x, y] = dog.placeOf(key); if (paint[letter] && x < dog.WIDE && y >= 0 && y < dog.HIGH) out[y * dog.WIDE + x] = paint[letter]; }
      pen.putImageData(picture, 0, 0);
    }

    /** The next look, soon enough; none out of sight, and a single one with less motion. */
    function go() {
      clearTimeout(timer); if (!seen || document.hidden) return;
      const still = calm.matches || fog.getAttribute("aria-pressed") === "false"; draw(performance.now(), still);
      timer = setTimeout(() => requestAnimationFrame(go), still ? 400 : LOOK_MS);  // still: what he sees may change all the same
    }

    canvas.addEventListener("pointerdown", (e) => {                          // good boy: once for each head
      e.stopPropagation(); happy = performance.now() + HAPPY_MS; times = times % 3 + 1; says.textContent = Array(times).fill("Good boy.").join("\n"); says.classList.add("on");
      clearTimeout(quiet); quiet = setTimeout(() => { says.classList.remove("on"); times = 0; }, WOOF_MS);
    });
    canvas.addEventListener("click", (e) => e.stopPropagation());            // his own: nothing of the window under him is pressed
    new IntersectionObserver(([one]) => { seen = one.isIntersecting; go(); }).observe(canvas);
    document.addEventListener("visibilitychange", go);
  }

  const middle = (one) => { const r = one.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; };  // of an element
  const inside = (box, x, y) => { const r = box.getBoundingClientRect(); return { x: r.left + r.width * x / 100, y: r.top + r.height * y / 100 }; };  // a place of a window, in hundredths of it

  /** The first screen: whoever asks among the six. */
  function six() {
    const one = document.querySelector("#live [data-state=needs]"); return one ? { need: 1, at: middle(one) } : {};
  }

  /** Beside the question: what the answer that is open needs. */
  function answers(now) {
    const { way, shows = "" } = document.getElementById("stage").dataset, box = document.getElementById("shown");
    if (way === "one") return { sleep: [1, 0, 1], at: inside(box, 50, 40) };  // one session: one head is enough
    if (way === "few") return /needs-[23]/.test(shows) ? { need: 1, at: inside(box, 19, 18) } : { at: inside(box, 15, 40) };
    if (way === "many") return { at: inside(box, 50 + 62 * Math.sin(now / 420), 50 - 90 * Math.max(0, Math.sin(now / 1100))) };  // here, there, and up
    if (way === "lead") return { leads: true, at: inside(box, 12, 30) };
    return { at: inside(box, -20, 60) };                                     // where they come from
  }

  /** The table on a phone: an icon is pressed, and he comes, turns to it and says whose it is. The same one again sends him away; another one, and he stays and says that. */
  function names() {
    const table = document.querySelector("#clis .table"), box = document.createElement("div"), word = document.createElement("b"); let icon = null, gone = 0;
    box.className = "names"; box.setAttribute("aria-hidden", "true"); box.append(word); table.append(box); guard(box, () => (icon ? { at: middle(icon) } : {}));
    const go = () => { box.classList.add("gone"); gone = setTimeout(() => box.classList.remove("on"), GONE_MS); };  // cell by cell, then he is not there
    new Image().src = "media3/dissolve.png"; table.classList.add("said"); table.querySelector(".hint").textContent = "Press an icon,\nCerberus names it.";
    table.querySelector("thead").addEventListener("click", ({ target: one }) => {
      if (one.type !== "radio") return;                                      // a press on a label comes twice, the second time from its button
      const mine = one.parentNode.querySelector("svg"), here = box.classList.contains("on") && !box.classList.contains("gone"); clearTimeout(gone);
      if (here && mine === icon) { go(); return; }
      icon = mine; word.textContent = one.parentNode.querySelector("span").textContent; box.classList.remove("gone"); box.classList.add("on"); gone = setTimeout(go, NAMED_MS);
    });
  }

  /** He comes once one of the two windows is near: his drawing is fetched then. */
  async function come() {
    dog = await import("./dog.js").catch(() => null); if (!dog) return;      // the windows stand alone then
    addEventListener("pointermove", (e) => { if (e.pointerType !== "touch") { hand = { x: e.clientX, y: e.clientY }; came = performance.now(); } }, { passive: true });
    guard(document.getElementById("window"), six); guard(document.getElementById("shown").parentElement, answers); names();
  }
  come();
}
