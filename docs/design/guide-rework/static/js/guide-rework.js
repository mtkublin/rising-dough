// Guide rework · package wiring (handoff only; the app wires these in guide.js / guide-spotlight.js).
// Switches and checkboxes toggle aria-checked; the point stepper moves the active point; the peek bar
// expands; "reset tours" shows its confirmation; Esc on a card goes to the board's pill page.
(function () {
  "use strict";

  function toggle(el) {
    el.setAttribute("aria-checked", el.getAttribute("aria-checked") === "true" ? "false" : "true");
  }

  function step(card, delta) {
    var items = Array.prototype.slice.call(card.querySelectorAll(".gr-pins li"));
    if (!items.length) return;
    var at = items.findIndex(function (li) { return li.getAttribute("aria-current") === "true"; });
    var next = (Math.max(at, 0) + delta + items.length) % items.length;
    items.forEach(function (li, i) { li.setAttribute("aria-current", i === next ? "true" : "false"); });
    var count = card.querySelector(".gr-stepper__count");
    if (count) count.textContent = (next + 1) + " of " + items.length;
    var peekCount = card.querySelector(".gr-peek__count[data-gr-prefix]");
    if (peekCount) peekCount.textContent = peekCount.getAttribute("data-gr-prefix") + (next + 1) + " of " + items.length;
    var peekTitle = card.querySelector(".gr-peek__title");
    if (peekTitle) peekTitle.textContent = items[next].querySelector("b").textContent;
    var badges = Array.prototype.slice.call(document.querySelectorAll(".gr-badge[data-point]"));
    badges.forEach(function (b) {
      b.classList.toggle("gr-badge--on", b.getAttribute("data-point").split(" ").indexOf(String(next + 1)) >= 0);
    });
  }

  document.addEventListener("click", function (e) {
    var t = e.target.closest("[role=switch], [role=checkbox], [data-gr-step], [data-gr-expand], [data-gr-reset]");
    if (!t) return;
    if (t.matches("[role=switch], [role=checkbox]")) { toggle(t); return; }
    if (t.hasAttribute("data-gr-step")) { step(t.closest(".g-card"), Number(t.getAttribute("data-gr-step"))); return; }
    if (t.hasAttribute("data-gr-expand")) {
      var card = t.closest(".g-card");
      var open = card.classList.toggle("gr-peek--open");
      t.setAttribute("aria-expanded", open ? "true" : "false");
      card.querySelectorAll("[data-gr-peek-body]").forEach(function (b) { b.hidden = !open; });
      return;
    }
    if (t.hasAttribute("data-gr-reset")) {
      var done = document.getElementById(t.getAttribute("data-gr-reset"));
      if (done) done.hidden = false;
    }
  });

  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    var card = document.querySelector(".g-card[data-gr-esc]");
    if (card) window.location.href = card.getAttribute("data-gr-esc");
  });
})();
