// App shell behaviour: presentation view, the offline banner and the chosen chapter.
import { getChoice, syncCookie } from "./choice.js";

const root = document.documentElement;
const presentButton = document.getElementById("present-toggle");
const offlineBanner = document.getElementById("offline-banner");

function setPresent(on) {
  root.dataset.present = String(on);
  try { sessionStorage.setItem("slj.present", String(on)); } catch { /* storage blocked */ }
  presentButton.setAttribute("aria-pressed", String(on));
  presentButton.textContent = on ? "Exit present" : "Present";
}

presentButton.addEventListener("click", async () => {
  const on = root.dataset.present !== "true";
  setPresent(on);
  syncHeaderHeight();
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

// Present view stays on while moving between pages.
try {
  if (sessionStorage.getItem("slj.present") === "true") setPresent(true);
} catch { /* storage blocked */ }

// Sticky bars sit just under the header, whatever its height.
function syncHeaderHeight() {
  const header = document.querySelector(".site-header");
  if (header) root.style.setProperty("--header-h", `${header.offsetHeight}px`);
}
window.addEventListener("resize", syncHeaderHeight);
document.fonts?.ready.then(syncHeaderHeight);
syncHeaderHeight();

// The chapter and level picked on the home page, with a way to change them.
const chip = document.getElementById("choice-chip");
const choice = getChoice();
syncCookie(choice); // keeps the server's idea of the chapter in step with this device
if (chip && choice && location.pathname !== "/") {
  chip.textContent = `${choice.chapterTitle} · Grade ${choice.grade}`;
  const change = document.createElement("small");
  change.textContent = "Change";
  chip.append(change);
  chip.hidden = false;
  syncHeaderHeight();
}
