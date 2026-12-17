# Guide motion spec

Source: canvas board `Ref-motion` (read only), plus the spotlight fade from boards `guide-spot-*` / `Main` § Spotlight, which Ref-motion has no row for; figures agree with `docs/design/specs/guide.md` § Motion and § Tokens.

Transform and opacity only. Under reduced motion every row is instant, apart from the fed reaction, which follows the starter's own rule (none).

| what | layer | property | keyframes | duration · easing | reduced motion |
|---|---|---|---|---|---|
| card in | `.rd-guide-card` | opacity, transform | 0 → 1 · `translateY(8px)` → 0 | 200 ms · ease-out | instant |
| next step | `.rd-guide-card__content` | opacity | 1 → 0 → 1, content swapped at 0 | 120 ms + 120 ms | instant swap |
| card aside (dialog opens, 1200 px and up) | `.rd-guide-card` | transform | `translateX` to the left edge | 250 ms · ease-in-out | jump |
| card ↔ pill (dialog, below 1200 px) | `.rd-guide-card`, `.rd-guide-pill` | opacity, transform | card fades and drops 8 px; pill fades in | 200 ms | instant |
| ring appears | `.rd-guide-target` | opacity, transform | 0 → 1 · `scale(1.06)` → 1, once | 400 ms · ease-out | opacity only, 0 ms |
| ring moves on | none | none | old ring fades out, new one fades in; it never travels | 150 ms each | instant |
| task ticked | `.g-task__mark` | opacity | ○ fades to ✓ | 150 ms | instant |
| fed line | `.rd-guide-fed` + header badge | none | the starter's fed reaction (`rd-starter.is-fed`) on both jars | 700 ms | none |
| notice on Today | `.rd-guide-notice` | opacity | 0 → 1 | 200 ms | instant |
| spotlight fade (tour steps) | overlay | opacity only, no blur | `--guide-dim` over `--ground` | 160 ms · ease-out | instant |

Spotlight dim: `--guide-dim` is 0.7 in the light theme and 0.8 in the dark theme.

No celebration on finish. Scrolling a target into view uses `scrollIntoView` with `block: center`, smooth unless reduced motion.
