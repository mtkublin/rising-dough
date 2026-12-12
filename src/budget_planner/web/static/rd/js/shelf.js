// Bakery shelf: tap (or Enter) on a loaf shows its label; tapping again, another loaf, Escape or
// anywhere else hides it. Hover and keyboard focus show it in CSS alone (components/shelf.css);
// this script only flips a tip that would leave the viewport (data-align, no inline style).
const OPEN = "rd-shelf__loaf--tip";
const EDGE = 8;

function place(loaf) {
  const tip = loaf.querySelector(".rd-shelf__tip");
  if (!tip) return;
  tip.removeAttribute("data-align");
  const box = tip.getBoundingClientRect();
  const width = document.documentElement.clientWidth;
  if (box.left < EDGE) tip.setAttribute("data-align", "start");
  else if (box.right > width - EDGE) tip.setAttribute("data-align", "end");
}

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
  if (open) place(loaf);
});

for (const type of ["mouseover", "focusin"]) {
  document.addEventListener(type, (event) => {
    const loaf = event.target.closest(".rd-shelf__loaf");
    if (loaf) place(loaf);
  });
}

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeAll(null);
});
