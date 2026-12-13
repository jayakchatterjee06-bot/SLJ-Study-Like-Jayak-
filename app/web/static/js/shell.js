// App shell behaviour: presentation view, the offline banner and the chosen chapter.
import { clearGuest, clearSession, currentSession, isGuest } from "./account-backup.js";
import { clearChoice, getChoice, syncCookie } from "./choice.js";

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

// ---- demo login: who is signed in, and where a visitor with neither an account nor a guest flag goes
const OPEN_PAGES = ["/login", "/components"];
const session = currentSession();
const slot = document.getElementById("account-slot");

async function signOut() {
  try { await fetch("/api/auth/logout", { method: "POST" }); } catch { /* offline: the cookie will lapse */ }
  clearSession();
  clearGuest();
  clearChoice(); // the next person on this device picks their own chapter
  location.assign("/login");
}

if (!session && !isGuest() && !OPEN_PAGES.includes(location.pathname)) {
  location.replace("/login");
} else if (slot && session) {
  const name = document.createElement("span");
  name.className = "account__name";
  name.textContent = session.nickname;
  const out = document.createElement("button");
  out.type = "button";
  out.className = "btn btn--quiet";
  out.textContent = "Sign out";
  out.addEventListener("click", signOut);
  slot.append(name, out);
  // If the server no longer knows this sign-in (it expired, or the database was reset), go back to
  // the login page with the nickname filled in. A network error is not a reason to sign out.
  fetch("/api/me").then((response) => {
    if (response.status === 401) {
      clearSession();
      location.replace(`/login?expired=1&nickname=${encodeURIComponent(session.nickname)}`);
    }
  }).catch(() => {});
} else if (slot && isGuest()) {
  const link = document.createElement("a");
  link.className = "btn btn--quiet";
  link.href = "/login";
  link.textContent = "Log in";
  slot.append(link);
}
