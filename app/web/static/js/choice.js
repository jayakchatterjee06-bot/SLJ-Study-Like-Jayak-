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

export function setChoice(choice) {
  try { localStorage.setItem(KEY, JSON.stringify({ ...choice, ts: new Date().toISOString() })); } catch { /* storage blocked */ }
}

export function clearChoice() {
  try { localStorage.removeItem(KEY); } catch { /* storage blocked */ }
}
