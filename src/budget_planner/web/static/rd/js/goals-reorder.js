// Goals reorder (T-GS27): drag the ≡ handle, or focus it and press Space/Enter to lift, Up/Down to
// move, Space/Enter to drop, Escape to cancel. One POST /goals/order per drop (through htmx, so the
// CSRF header is added); Escape and a drop in the original place post nothing. A polite live region
// says "Vacation, position 2 of 4". Without JS the row menu's move up / move down do the same.
// State is classes and data attributes only (no element.style: ADR-0113).
const LIFTED = "rd-goal-row--lifted";
const SPACE = " ";

let lifted = null; // { row, list, before: [rows], pointer: bool }
let focusAfter = null; // goal id whose handle gets focus once the #main reload settles
let busy = false; // true while a row is re-inserted (the browser blurs the handle)

const rowsOf = (list) => Array.from(list.children).filter((el) => el.matches("li[data-goal-id]"));
const idsOf = (list) => rowsOf(list).map((row) => row.dataset.goalId);

function announce(row, list) {
  const region = document.querySelector("[data-goals-live]");
  if (!region) return;
  const name = row.querySelector(".rd-goal-tag").textContent.trim();
  const rows = rowsOf(list);
  region.textContent = `${name}, position ${rows.indexOf(row) + 1} of ${rows.length}`;
}

function focusHandle(row) {
  busy = true;
  row.querySelector(".rd-goal-row__handle")?.focus();
  busy = false;
}

function lift(handle, pointer) {
  const row = handle.closest("li[data-goal-id]");
  const list = row.parentElement;
  lifted = { row, list, before: rowsOf(list), pointer };
  row.classList.add(LIFTED);
  handle.setAttribute("aria-pressed", "true");
  announce(row, list);
}

function release(handle) {
  lifted.row.classList.remove(LIFTED);
  (handle || lifted.row.querySelector(".rd-goal-row__handle"))?.removeAttribute("aria-pressed");
}

function drop() {
  const { row, list, before } = lifted;
  const same = before.every((r, i) => r === rowsOf(list)[i]);
  release();
  lifted = null;
  if (same) return;
  focusAfter = row.dataset.goalId;
  window.htmx.ajax("POST", "/goals/order", {
    target: list,
    swap: "none",
    values: { order: idsOf(list).join(",") },
  });
}

function cancel() {
  const { row, list, before } = lifted;
  busy = true;
  for (const r of before) list.append(r);
  busy = false;
  release();
  lifted = null;
  announce(row, list);
  focusHandle(row);
}

function step(delta) {
  const { row, list } = lifted;
  const rows = rowsOf(list);
  const at = rows.indexOf(row);
  const to = at + delta;
  if (to < 0 || to >= rows.length) return;
  busy = true;
  if (delta < 0) rows[to].before(row);
  else rows[to].after(row);
  busy = false;
  focusHandle(row);
  announce(row, list);
}

document.addEventListener("keydown", (event) => {
  const handle = event.target.closest?.(".rd-goal-row__handle");
  if (!handle) return;
  const isActivate = event.key === "Enter" || event.key === SPACE;
  if (!lifted) {
    if (isActivate) {
      event.preventDefault();
      lift(handle, false);
    }
    return;
  }
  if (event.key === "ArrowUp" || event.key === "ArrowDown") {
    event.preventDefault();
    step(event.key === "ArrowUp" ? -1 : 1);
  } else if (isActivate) {
    event.preventDefault();
    drop();
  } else if (event.key === "Escape") {
    event.preventDefault();
    cancel();
  }
});

// Leaving the handle while lifted by keyboard abandons the lift, as Escape does.
document.addEventListener("focusout", (event) => {
  if (lifted && !lifted.pointer && !busy && event.target.closest?.(".rd-goal-row__handle")) cancel();
});

document.addEventListener("pointerdown", (event) => {
  const handle = event.target.closest?.(".rd-goal-row__handle");
  if (!handle || lifted || event.button > 0) return;
  event.preventDefault();
  handle.setPointerCapture(event.pointerId);
  lift(handle, true);
});

document.addEventListener("pointermove", (event) => {
  if (!lifted || !lifted.pointer) return;
  const { row, list } = lifted;
  const rows = rowsOf(list);
  const over = rows.find((r) => {
    const box = r.getBoundingClientRect();
    return event.clientY >= box.top && event.clientY < box.bottom;
  });
  if (!over || over === row) return;
  const down = rows.indexOf(over) > rows.indexOf(row);
  if (down) over.after(row);
  else over.before(row);
  announce(row, list);
});

document.addEventListener("pointerup", () => {
  if (lifted?.pointer) drop();
});

// The today-stale reload replaces #main (and the rows); put focus back on the dropped goal's handle.
document.addEventListener("htmx:afterSettle", (event) => {
  if (focusAfter === null || event.detail.target?.id !== "main") return;
  document.querySelector(`li[data-goal-id="${focusAfter}"] .rd-goal-row__handle`)?.focus();
  focusAfter = null;
});

document.addEventListener("pointercancel", () => {
  if (lifted?.pointer) cancel();
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && lifted?.pointer) cancel();
});
