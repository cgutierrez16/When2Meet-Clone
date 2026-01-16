// Detect event ID from script tag attribute
const eventId = document.currentScript.getAttribute("data-event-id");

// Mouse painting state
let mouseDown = false;
document.body.onmousedown = () => (mouseDown = true);
document.body.onmouseup   = () => (mouseDown = false);

function paint(cell) {
    let mode = document.getElementById("mode").value;

    // Apply CSS class
    cell.classList.remove("available", "maybe", "unavailable");
    cell.classList.add(mode);

    // Save to server
    fetch("/event/save", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
        },
        body: JSON.stringify({
            event_id: eventId,
            date: cell.dataset.date,
            time: cell.dataset.time,
            status: mode,
        }),
    });
}

// Add event listeners to grid cells
document.querySelectorAll(".cell").forEach((cell) => {
    cell.addEventListener("mousedown", () => paint(cell));

    cell.addEventListener("mouseover", () => {
        if (mouseDown) paint(cell);
    });
});


