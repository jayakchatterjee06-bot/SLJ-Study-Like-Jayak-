// ProgressRepository: where learner progress lives. MVP1 keeps it in this browser's local
// storage, with no sign-in and no personal data. A database-backed version can replace this
// class later without touching the screens. Interface: data, save(), addAttempt(a),
// recentAttempts(n), lessonData(id), itemState(key), saveItemState(key, state), practiceSet(id), reset(),
// persistent.
import { getChoice } from "./choice.js";
import { progressKey, scheduleSync } from "./account-backup.js";
import { newId } from "./ui.js";

// Progress is kept separately for each chapter and grade level. A guest's first chapter at Grade 8
// keeps the original key, so progress saved before levels existed is still there. A signed-in demo
// account keeps its own copy (see account-backup.js) and syncs it to the server.
const choice = getChoice();
const account = progressKey();

function guestKey() {
  const original = !choice || (choice.chapter === "squares-cubes-exponents" && choice.grade === "8");
  return original ? "slj.progress.v1" : `slj.progress.v1.${choice.chapter}.${choice.grade}`;
}
const KEY = account ? account.key : guestKey();

function fresh() {
  return {
    version: 3,
    attempts: [],
    lessons: {}, // per lesson: state, explanation, reflection
    practice: { sets: {} },
    items: {}, // per question: attempts, hints, resolution (survives a reload mid-question)
    startingPoint: null, // the latest starting-point check result (see useStartingPoint)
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
      if (account) this.data.updated_at = new Date().toISOString();
      localStorage.setItem(KEY, JSON.stringify(this.data));
      if (account) scheduleSync(account.chapter, account.grade, () => this.data);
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

  // Keeps the starting-point result and makes sure "My problems" (the personal set) exists. A new
  // check replaces the set; the same check on another device keeps the progress already made.
  useStartingPoint(result) {
    this.data.startingPoint = result;
    const set = this.data.practice.sets["my-start"];
    if (!set || set.resultAt !== result.created_at) {
      this.data.practice.sets["my-start"] = {
        sessionId: newId(), index: 0, done: false, itemIds: result.problem_ids, reason: result.message,
        strategy: "starting-point", startLesson: result.start.lesson_id, resultAt: result.created_at,
      };
    }
    this.save();
  }

  practiceSet(id) {
    return this.data.practice.sets[id] ?? null;
  }

  reset() {
    this.data = fresh();
    if (account) {
      // Signed in: save the empty record, so the account's copy is cleared too and an old copy
      // cannot come back at the next login.
      this.save();
      return;
    }
    try {
      localStorage.removeItem(KEY);
    } catch {
      // nothing to remove
    }
  }
}

export const repo = new LocalStorageProgressRepository();
