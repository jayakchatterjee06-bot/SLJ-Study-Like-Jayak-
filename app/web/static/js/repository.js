// ProgressRepository: where learner progress lives. MVP1 keeps it in this browser's local
// storage, with no sign-in and no personal data. A database-backed version can replace this
// class later without touching the screens. Interface: data, save(), addAttempt(a),
// recentAttempts(n), lessonData(id), itemState(key), saveItemState(key, state), practiceSet(id), reset(),
// persistent.
import { getChoice } from "./choice.js";

// Progress is kept separately for each chapter and grade level. The first chapter at Grade 8 keeps
// the original key, so progress saved before levels existed is still there.
const choice = getChoice();
const KEY = !choice || (choice.chapter === "squares-cubes-exponents" && choice.grade === "8")
  ? "slj.progress.v1"
  : `slj.progress.v1.${choice.chapter}.${choice.grade}`;

function fresh() {
  return {
    version: 3,
    attempts: [],
    lessons: {}, // per lesson: state, explanation, reflection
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
  base.lessons = base.lessons ?? {};
  if (base.lesson && !base.lessons.squares) {
    // Version 2 had a single lesson (squares). Keep its place and map the old evidence name.
    const old = base.lesson;
    if (old.state) old.state.evidence = (old.state.evidence ?? []).map((e) => (e === "contrast_viewed" ? "interact_done" : e));
    base.lessons.squares = old;
  }
  delete base.lesson;
  // Practice sets are now one per lesson; sets from earlier versions no longer match.
  for (const key of Object.keys(base.practice.sets)) if (["warmup", "patterns", "roots"].includes(key)) delete base.practice.sets[key];
  base.version = 3;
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

  // Questions already met in practice, so a "harder question" is always a new one.
  seenItemIds() {
    return [...new Set(this.data.attempts.filter((a) => a.source === "practice").map((a) => a.item_id))].slice(-300);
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

  // What the server needs to work out mastery: answers and which lessons were opened or finished.
  progressPayload() {
    const attempts = this.data.attempts.slice(-2000).map((a) => ({
      session_id: a.session_id, item_id: a.item_id, correct: a.correct, attempt_no: a.attempt_no,
      hints_used: a.hints_used, misconception_tags: a.misconception_tags ?? [], ts: a.ts,
      source: a.source, group: a.group ?? "", time_ms: a.time_ms ?? 0, approach: a.approach ?? "",
    }));
    const lessons = this.data.lessons;
    return {
      attempts,
      started: Object.keys(lessons).filter((id) => lessons[id].state),
      completed: Object.keys(lessons).filter((id) => lessons[id].state?.completed),
    };
  }

  lessonData(id) {
    if (!this.data.lessons[id]) this.data.lessons[id] = { state: null, explanation: "", reflection: null };
    return this.data.lessons[id];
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
