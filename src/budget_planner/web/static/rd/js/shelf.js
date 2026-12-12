// Bakery shelf: tap (or Enter) on a loaf shows its label; tapping again, another loaf, Escape or
// anywhere else hides it. Hover and keyboard focus show it in CSS alone (components/shelf.css).
const OPEN = "rd-shelf__loaf--tip";

function closeAll(except) {
  document.querySelectorAll(`.rd-shelf__loaf.${OPEN}`).forEach((el) => {
    if (el !== except) {
      el.classList.remove(OPEN);
      el.setAttribute("aria-expanded", "false");
    }
  });
}

document.addEventListener("click", (event) => {
  const loaf = event.target.closest(".rd-shelf__loaf");
  if (!loaf) {
    closeAll(null);
    return;
  }
  closeAll(loaf);
  const open = loaf.classList.toggle(OPEN);
  loaf.setAttribute("aria-expanded", open ? "true" : "false");
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeAll(null);
});
