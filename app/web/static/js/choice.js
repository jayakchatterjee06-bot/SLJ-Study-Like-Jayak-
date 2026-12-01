// What the learner picked on the home page: subject, chapter and grade level. Kept on this device.
const KEY = "slj.choice";

export function getChoice() {
  try {
    const value = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return value && value.chapter && value.grade ? value : null;
  } catch {
    return null;
  }
}

// The server reads the picked chapter and level from a cookie, so every page and every request
// teaches the right one. The cookie holds only "chapter:grade", no personal data.
const COOKIE = "slj_choice";

export function syncCookie(choice) {
  const value = choice ? `${choice.chapter}:${choice.grade}` : "";
  document.cookie = `${COOKIE}=${value}; path=/; SameSite=Lax; max-age=${choice ? 31536000 : 0}`;
}

export function setChoice(choice) {
  try { localStorage.setItem(KEY, JSON.stringify({ ...choice, ts: new Date().toISOString() })); } catch { /* storage blocked */ }
  syncCookie(choice);
}

export function clearChoice() {
  try { localStorage.removeItem(KEY); } catch { /* storage blocked */ }
  syncCookie(null);
}
