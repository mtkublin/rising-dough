/*
 * Levi motion, the part JavaScript plays (MOTION-SPEC.md, canvas Ref-motion). The idle loops are CSS alone
 * (starter-motion.css); this file adds the one-shot classes:
 * - [data-starter-feed="feed"]: the check-in. Levi gets the fed flash (.is-fed, 700 ms), then the page goes on to the
 *   covered state.
 * - [data-starter-feed="wake"]: wake up. The lid cells blink out left to right and the flash climbs (.is-waking, 1.1 s),
 *   then the covered state.
 * - .rd-gdialog--welcome: the dialog fades in over 240 ms (CSS), then Levi gets one fed flash (700 ms).
 * - [data-starter-toast]: the milestone toast leaves by itself after 8 s (200 ms out); a live region, so it is polite.
 * With prefers-reduced-motion the classes are not added and the page goes on at once (stills as drawn).
 * A static stand-in for the server: delete it when the templates are wired to FastAPI + HTMX.
 */
(() => {
  const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const FED_MS = 700;
  const WAKE_MS = 1100;
  const WELCOME_IN_MS = 240;
  const TOAST_LIFE_MS = 8000;
  const TOAST_OUT_MS = 200;

  function play(starters, cls, ms) {
    starters.forEach((el) => el.classList.add(cls));
    return new Promise((resolve) => window.setTimeout(resolve, ms));
  }

  document.addEventListener('click', (event) => {
    const link = event.target.closest('[data-starter-feed]');
    if (!link) return;
    if (reduced()) return; // stills: follow the link at once
    event.preventDefault();
    const wake = link.dataset.starterFeed === 'wake';
    const starters = Array.from(document.querySelectorAll('.rd-levi .rd-starter, .rd-topbar .rd-starter'));
    link.setAttribute('aria-busy', 'true');
    play(starters, wake ? 'is-waking' : 'is-fed', wake ? WAKE_MS : FED_MS).then(() => {
      window.location.href = link.href;
    });
  });

  const welcome = document.querySelector('.rd-gdialog--welcome .rd-starter');
  if (welcome && !reduced()) {
    window.setTimeout(() => welcome.classList.add('is-fed'), WELCOME_IN_MS);
  }

  const toast = document.querySelector('[data-starter-toast]');
  if (toast) {
    window.setTimeout(() => {
      toast.classList.add('is-leaving');
      window.setTimeout(() => toast.closest('.rd-gtoast-region').remove(), reduced() ? 0 : TOAST_OUT_MS);
    }, TOAST_LIFE_MS);
  }
})();
