// How the learner is doing, as worked out by the server from the answers saved on this device.
import { api } from "./api.js";
import { repo } from "./repository.js";

let cached = null;

export async function loadMastery() {
  cached = await api("/api/mastery", repo.progressPayload());
  return cached;
}

// A short summary for the tutor, so it can adjust its depth. Null until the first load.
export function learnerSummary(lessonId) {
  const entry = cached?.lessons.find((l) => l.lesson_id === lessonId);
  if (!entry) return null;
  return { state: entry.state, repeated: entry.repeated.slice(0, 3), hint_rate: entry.hint_rate, plans_wrong: 0 };
}

export async function refreshLearner() {
  try { await loadMastery(); } catch { /* the tutor simply keeps its last summary */ }
}
