// ProgressRepository: where learner progress lives. MVP1 keeps it in this browser's local
// storage, with no sign-in and no personal data. A database-backed version can replace this
// class later without touching the screens. Interface: data, save(), addAttempt(a),
// recentAttempts(n), itemState(key), saveItemState(key, state), practiceSet(id), reset(),
// persistent.
const KEY = "slj.progress.v1";

function fresh() {
  return {
    version: 2,
    attempts: [],
    lesson: { state: null, explanation: "", reflection: null },
    practice: { sets: {} },
    items: {}, // per question: attempts, hints, resolution (survives a reload mid-question)
  };
}

function migrate(data) {
  const base = { ...fresh(), ...data };
  if (!base.practice || !base.practice.sets) {
    // Version 1 kept one practice session. Keep it as the warm-up set.
    const old = base.practice ?? {};
    base.practice = { sets: old.sessionId ? { warmup: { sessionId: old.sessionId, index: old.index ?? 0, done: !!old.done } } : {} };
  }
  base.items = base.items ?? {};
  base.version = 2;
  return base;
}

class LocalStorageProgressRepository {
  constructor() {
    this.persistent = true;
    this.data = fresh();
    try {
      const raw = localStorage.getItem(KEY);
      if (raw) this.data = migrate(JSON.parse(raw));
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

  itemState(key) {
    return this.data.items[key] ?? null;
  }

  saveItemState(key, state) {
    this.data.items[key] = state;
    this.save();
  }

  practiceSet(id) {
    return this.data.practice.sets[id] ?? null;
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
