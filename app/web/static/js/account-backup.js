// Demo-login state kept on this device: who is signed in, the guest flag, a backup copy of each
// account (so the server can restore it if its database is wiped) and the synced progress.
// A backup holds the PIN's salt and hash, never the PIN itself.
import { getChoice } from "./choice.js";

const ACCOUNTS = "slj.accounts.v1";
const SESSION = "slj.session.v1";
const GUEST = "slj.guest.v1";
export const DEFAULT_CHAPTER = "squares-cubes-exponents";

const read = (key) => {
  try { return JSON.parse(localStorage.getItem(key) ?? "null"); } catch { return null; }
};
const write = (key, value) => {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* storage blocked */ }
};

export const keyOf = (nickname) => nickname.trim().split(/\s+/).join(" ").toLowerCase();

// ---- who is signed in --------------------------------------------------------------------------
export const currentSession = () => {
  const value = read(SESSION);
  return value && value.nickname_key ? value : null;
};
export const setSession = (user) => write(SESSION, { nickname_key: user.key, nickname: user.nickname });
export const clearSession = () => {
  try { localStorage.removeItem(SESSION); } catch { /* storage blocked */ }
};

export const isGuest = () => {
  try { return localStorage.getItem(GUEST) === "1"; } catch { return false; }
};
export const setGuest = () => {
  try { localStorage.setItem(GUEST, "1"); } catch { /* storage blocked */ }
};
export const clearGuest = () => {
  try { localStorage.removeItem(GUEST); } catch { /* storage blocked */ }
};

// ---- the backup copy of each account -----------------------------------------------------------
export const getBackup = (key) => (read(ACCOUNTS) ?? {})[key] ?? null;

export function saveBackup(key, patch) {
  const all = read(ACCOUNTS) ?? {};
  all[key] = { ...(all[key] ?? {}), ...patch, updated_at: new Date().toISOString() };
  write(ACCOUNTS, all);
  return all[key];
}

// ---- progress: one copy per account, synced to the server --------------------------------------
export function progressKey(session = currentSession()) {
  if (!session) return null;
  const choice = getChoice();
  const chapter = choice?.chapter ?? DEFAULT_CHAPTER;
  const grade = choice?.grade ?? getBackup(session.nickname_key)?.profile?.grade ?? "8";
  return { key: `slj.u.${session.nickname_key}.progress.v1.${chapter}.${grade}`, chapter, grade };
}

let timer = null;
let pending = null;

async function push(chapter, grade, data) {
  const response = await fetch(`/api/me/progress/${chapter}/${grade}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ data, updated_at: data.updated_at }),
  });
  return response;
}

// Called after every save. Waits two seconds so a burst of answers is sent once.
export function scheduleSync(chapter, grade, getData) {
  pending = { chapter, grade, getData };
  clearTimeout(timer);
  timer = setTimeout(flush, 2000);
}

export async function flush() {
  if (!pending) return;
  const { chapter, grade, getData } = pending;
  try {
    const response = await push(chapter, grade, getData());
    if (response.ok || response.status === 413) pending = null; // too big to ever send: stop trying
  } catch {
    // Offline: the answers are safe on this device and go up when the connection returns.
  }
}
window.addEventListener("online", flush);

// After login: the newer copy wins. Returns true if the server's copy replaced the local one.
export async function pullProgress(storageKey, chapter, grade) {
  const response = await fetch(`/api/me/progress/${chapter}/${grade}`);
  if (!response.ok) return false;
  const remote = await response.json();
  let local = null;
  try { local = JSON.parse(localStorage.getItem(storageKey) ?? "null"); } catch { /* unreadable */ }
  const localStamp = local?.updated_at ?? "";
  if (remote.data && remote.updated_at && remote.updated_at > localStamp) {
    write(storageKey, remote.data);
    return true;
  }
  if (local && localStamp > (remote.updated_at ?? "")) await push(chapter, grade, local);
  return false;
}
