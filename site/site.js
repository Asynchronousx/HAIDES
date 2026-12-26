// The front page's own script, a file of the site itself (the page's policy refuses any other): the name in the top bar while the large one is out
// of view, and the copy button; what moves has a file of its own (`film.js`, `live.js`, `stage.js`, `fog.js`). No request, no storage, no cookie.
// Without it the page is whole: the name in the bar at all times, a prompt to select by hand.
{
  const bar = document.getElementById("bar"), logo = document.querySelector(".logo");  // the small one stands in the bar
  new IntersectionObserver(([one]) => bar.classList.toggle("first", one.isIntersecting), { rootMargin: "-20px 0px 0px" }).observe(logo);  // one name at a time
}

document.querySelectorAll("[data-copy]").forEach((button) => button.addEventListener("click", async () => {
  const words = button.textContent, from = document.getElementById(button.dataset.copy);  // its own word; what to copy
  try { await navigator.clipboard.writeText(from.textContent); button.textContent = "Copied"; }  // in the clipboard
  catch {                                                                    // refused: shown and selected instead
    from.closest("details").open = true; getSelection().selectAllChildren(from); button.textContent = "Selected";
  }
  setTimeout(() => { button.textContent = words; }, 1600);                   // back after a moment
}));
