// static/js/event.js
// Frontend grid paint logic: click / drag / touch + persist to backend
(() => {
  // read the script tag (deferred script; currentScript works)
  const scriptTag = document.currentScript;
  const GRID = document.getElementById("grid");
  if (!GRID) return;

  const EVENT_ID = GRID.dataset.eventId; // ignore currentScript
  const numDays = parseInt(GRID.dataset.days || "0", 10);

  // sizing
  const timeColumnWidth = 120;
  const cellWidth = 80;
  GRID.style.gridTemplateColumns = `${timeColumnWidth}px ${"".padEnd(0)}`;
  // build columns string
  let cols = `${timeColumnWidth}px `;
  for (let i = 0; i < numDays; i++)
    cols += `${cellWidth}px${i === numDays - 1 ? "" : " "}`;
  GRID.style.gridTemplateColumns = cols;

  // ensure rows are exact height (CSS grid-auto-rows handles)
  GRID.style.gridAutoRows = "30px";

  // mode selector + indicator
  const modeSelect = document.getElementById("mode");
  const modeIndicator = document.getElementById("mode-indicator");

  function updateModeIndicator() {
    const m = modeSelect.value;
    modeIndicator.classList.remove("available", "maybe", "unavailable");
    modeIndicator.classList.add(m);
  }
  modeSelect.addEventListener("change", updateModeIndicator);
  updateModeIndicator();

  // mouse/touch painting state
  let pointerDown = false;
  // pointer capture on the grid for robust dragging
  GRID.addEventListener("pointerdown", (ev) => {
    pointerDown = true;
    GRID.setPointerCapture(ev.pointerId);
  });
  GRID.addEventListener("pointerup", (ev) => {
    pointerDown = false;
    try {
      GRID.releasePointerCapture(ev.pointerId);
    } catch (e) {}
  });
  GRID.addEventListener("pointercancel", () => (pointerDown = false));
  window.addEventListener("mouseup", () => (pointerDown = false));
  window.addEventListener("touchend", () => (pointerDown = false));

  // helper: send to backend
  async function persistChange(cell, status) {
    // you can add CSRF header (if you use one) here
    const payload = {
      event_id: EVENT_ID,
      date: cell.dataset.date,
      time: cell.dataset.time,
      status: status,
    };

    // POST - fire-and-forget but log failures
    fetch("/event/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      keepalive: true, // helps with page-unload in supported browsers
    })
      .then((resp) => {
        if (!resp.ok) {
          console.error("Save failed", resp.status, resp.statusText);
        }
      })
      .catch((err) => console.error("Save error", err));
  }

  // painting function - idempotent (does not re-persist if same)
  async function paintCell(cell, mode) {
    if (!cell || !mode) return;

    const key = `${cell.dataset.date} ${cell.dataset.time}`;

    // remove current user’s previous class
    cell.classList.remove("available", "maybe", "unavailable");

    // toggle logic
    let newStatus = mode;
    if (cell.classList.contains(mode)) {
      newStatus = "none"; // unclicking
    } else {
      cell.classList.add(mode);
      cell.setAttribute("aria-pressed", "true");
    }

    await persistChange(cell, newStatus);

    // fetch all availability again and render heatmap
    fetch("/event/get_availability?event_id=" + EVENT_ID)
      .then((resp) => resp.json())
      .then((data) => {
        const counts = computeHeatmap(data);
        renderHeatmap(counts);
      });
  }

  // click + drag handlers
  function onCellPointerDown(e) {
    e.preventDefault();
    const mode = modeSelect.value;
    paintCell(e.currentTarget, mode);
  }

  function onCellPointerEnter(e) {
    if (!pointerDown) return;
    const mode = modeSelect.value;
    paintCell(e.currentTarget, mode);
  }

  // keyboard accessibility - space/enter toggles to current mode
  function onCellKeydown(e) {
    if (e.key === " " || e.key === "Enter") {
      e.preventDefault();
      paintCell(e.currentTarget, modeSelect.value);
    }
  }

  // add listeners to all cells
  document.querySelectorAll(".cell").forEach((cell) => {
    // pointer events (works for mouse + touch)
    cell.addEventListener("pointerdown", onCellPointerDown);
    cell.addEventListener("pointerenter", onCellPointerEnter);
    // keyboard
    cell.addEventListener("keydown", onCellKeydown);
    // allow clicking on a cell to toggle to current mode (also supports single-click)
  });

  // --------------------------------------------
  // Load saved availability on page load
  // --------------------------------------------
  const availabilityTag = document.getElementById("saved-availability");
  let savedAvailability = [];

  if (availabilityTag) {
    try {
      savedAvailability = JSON.parse(availabilityTag.textContent);
    } catch (e) {
      console.error("Error parsing saved availability JSON:", e);
    }
  }

  // Now apply colors
  const counts = computeHeatmap(savedAvailability);
  renderHeatmap(counts);
  /*
  savedAvailability.forEach((entry) => {
    const cell = document.querySelector(
      `.cell[data-date="${entry.date}"][data-time="${entry.time}"]`
    );
    if (!cell) return;

    if (entry.status && entry.status !== "none") {
      cell.classList.add(entry.status);
      cell.setAttribute("aria-pressed", "true");
    }
  });
  */

  // --------------------------------------------
  // Heatmap Related Functions
  // --------------------------------------------
  const heatmapCounts = computeHeatmap(savedAvailability);
  renderHeatmap(heatmapCounts);
  function computeHeatmap(availability) {
    // key: "YYYY-MM-DD HH:MM", value: {available: n, maybe: n, unavailable: n}
    const counts = {};

    availability.forEach(({ date, time, status }) => {
      const key = `${date} ${time}`;
      if (!counts[key])
        counts[key] = { available: 0, maybe: 0, unavailable: 0 };
      if (status && status !== "none") counts[key][status] += 1;
    });

    return counts;
  }

  function renderHeatmap(counts) {
    document.querySelectorAll(".cell").forEach((cell) => {
      const key = `${cell.dataset.date} ${cell.dataset.time}`;
      const count = counts[key] || { available: 0, maybe: 0, unavailable: 0 };

      // priority: Available > Maybe > Unavailable
      let color = "white"; // default

      if (count.available > 0) {
        // map count to intensity
        if (count.available === 1) color = "#b2fab4"; // light green
        else if (count.available === 2) color = "#66f066"; // medium green
        else color = "#009900"; // dark green
      } else if (count.maybe > 0) {
        color = "#fff176"; // yellow for maybe
      } else if (count.unavailable > 0) {
        color = "#e0e0e0"; // light grey for unavailable
      }

      cell.style.backgroundColor = color;
    });
  }
})();
