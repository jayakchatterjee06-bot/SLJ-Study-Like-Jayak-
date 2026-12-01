// ProgressRepository: where learner progress lives. MVP1 keeps it in this browser's local
// storage, with no sign-in and no personal data. A database-backed version can replace this
// class later without touching the screens. Interface: data, save(), addAttempt(a),
// recentAttempts(n), reset(), persistent.
const KEY = "slj.progress.v1";

function fresh() {
  return {
    version: 1,
    attempts: [],
    lesson: { state: null, explanation: "", reflection: null },
    practice: { sessionId: null, index: 0, done: false },
  };
}

class LocalStorageProgressRepository {
  constructor() {
    this.persistent = true;
    this.data = fresh();
    try {
      const raw = localStorage.getItem(KEY);
      if (raw) this.data = { ...fresh(), ...JSON.parse(raw) };
    } catch {
      this.persistent = false; // storage blocked or data unreadable: keep working in memory
    }
  }

  save() {
    if (!this.persistent) return;
    try {
      localStorage.setItem(KEY, JSON.stringify(this.data));
    } catch {
      this.persistent = false;
    }
  }

  addAttempt(attempt) {
    this.data.attempts.push(attempt);
    this.save();
  }

  recentAttempts(n = 5) {
    return this.data.attempts.slice(-n).map((a) => ({
      item_id: a.item_id,
      correct: a.correct,
      hints_used: a.hints_used,
      misconception_tags: a.misconception_tags,
    }));
  }

  reset() {
    this.data = fresh();
    try {
      localStorage.removeItem(KEY);
    } catch {
      // nothing to remove
    }
  }
}

export const repo = new LocalStorageProgressRepository();
