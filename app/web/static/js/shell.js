// App shell behaviour: presentation view and the offline banner.
const root = document.documentElement;
const presentButton = document.getElementById("present-toggle");
const offlineBanner = document.getElementById("offline-banner");

function setPresent(on) {
  root.dataset.present = String(on);
  presentButton.setAttribute("aria-pressed", String(on));
  presentButton.textContent = on ? "Exit present" : "Present";
}

presentButton.addEventListener("click", async () => {
  const on = root.dataset.present !== "true";
  setPresent(on);
  try {
    if (on && !document.fullscreenElement) await root.requestFullscreen();
    if (!on && document.fullscreenElement) await document.exitFullscreen();
  } catch {
    // Full screen is optional (for example, iPad Safari blocks it). Larger type still applies.
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && root.dataset.present === "true") setPresent(false);
});

function syncOnline() {
  offlineBanner.hidden = navigator.onLine;
}
window.addEventListener("online", syncOnline);
window.addEventListener("offline", syncOnline);
syncOnline();
