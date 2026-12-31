// One question with its answer field, an optional "how are you thinking?" prompt, staged hints,
// specific feedback and an explanation. Used by the lesson and by practice. Correctness and
// explanations always come from the server (authored content), never from this file.
import { api, ApiError } from "./api.js";
import { repo } from "./repository.js";
import { banner, clear, h } from "./ui.js";
import { drawSquareVsDouble } from "./squares.js";
import { drawIllustration } from "./illustrations.js";

const VERDICT_LABEL = { sound: "A good plan.", partial: "Part of the way there.", wrong: "Take another look at that plan.", unclear: "Thanks for sharing." };
const VERDICT_KIND = { sound: "correct", partial: "info", wrong: "retry", unclear: "info" };

export function mountItem(container, item, { source, getSessionId, onAttempt, onResolved, explainOn = "resolved", memory = null } = {}) {
  const key = `${getSessionId?.() ?? "lesson"}:${item.id}`;
  const saved = repo.itemState(key) ?? {};
  const state = {
    attempts: saved.attempts ?? 0, wrong: saved.wrong ?? 0, hintsUsed: saved.hintsUsed ?? 0,
    resolved: saved.resolved ?? null, approach: saved.approach ?? "", reminded: saved.reminded ?? false, startedAt: Date.now(),
  };
  const persist = () => repo.saveItemState(key, { attempts: state.attempts, wrong: state.wrong, hintsUsed: state.hintsUsed, resolved: state.resolved, approach: state.approach, reminded: state.reminded });
  // A reminder counts as one hint, so recalling a value without help is what counts as recall.
  const helpUsed = () => state.hintsUsed + (state.reminded ? 1 : 0);

  const feedback = h("div", { class: "item-feedback", "aria-live": "polite" });
  const explanation = h("div", { class: "item-explanation" });
  const hints = h("div", { class: "item-hints stack" });
  const hintButton = h("button", { type: "button", class: "btn" }, "Give me a hint");
  const solutionButton = h("button", { type: "button", class: "btn btn--quiet", hidden: true }, "Show the worked explanation");
  const submit = h("button", { type: "submit", class: "btn btn--primary" }, "Check my answer");
  const error = h("p", { class: "error", id: `err-${item.id}`, hidden: true });
  const thinkingHolder = h("div", { class: "thinking" });
  // On every question, so its presence never gives a flawed question away.
  const flagButton = h("button", { type: "button", class: "btn btn--quiet flag-button" }, "Something's wrong with this question");
  const flagNote = h("div", { class: "item-flag", "aria-live": "polite" });
  const reveal = h("div", { class: "item-reveal", "aria-live": "polite" });
  const memoryHolder = h("div", { class: "item-memory", "aria-live": "polite" });
  const remindButton = h("button", { type: "button", class: "btn btn--quiet remind-button", hidden: memory?.role !== "reuse" }, "Remind me (a small hint mark)");
  const remindPanel = h("div", { class: "item-remind" });

  let readResponse;
  let fieldset;
  if (item.type === "multiple_choice") {
    const name = `choice-${item.id}`;
    fieldset = h(
      "fieldset", { class: "choices" },
      h("legend", { class: "item-prompt" }, item.prompt),
      item.options.map((option) =>
        h("label", { class: "choice" },
          h("input", { type: "radio", name, value: option.id }),
          h("span", { class: "choice__letter", "aria-hidden": "true" }, option.id.toUpperCase()),
          h("span", {}, option.text)),
      ),
    );
    readResponse = () => form.querySelector(`input[name="${name}"]:checked`)?.value ?? "";
  } else {
    const input = h("input", {
      id: `answer-${item.id}`, type: "text", inputmode: "numeric", autocomplete: "off",
      "aria-describedby": error.id,
    });
    fieldset = h(
      "div", { class: "field" },
      h("p", { class: "item-prompt", id: `prompt-${item.id}` }, item.prompt),
      h("label", { for: input.id }, "Your answer"),
      input,
    );
    readResponse = () => input.value;
  }

  const form = h("form", { class: "item-card", novalidate: true },
    h("div", {}, fieldset), thinkingHolder, error,
    h("div", { class: "row" }, submit, hintButton, solutionButton, remindButton, flagButton),
    remindPanel, flagNote, feedback, reveal, memoryHolder, explanation, hints);
  container.append(form);

  function setError(message) {
    error.hidden = !message;
    error.textContent = message ?? "";
  }

  function lock() {
    form.querySelectorAll("input, button[type=submit], textarea").forEach((el) => { el.disabled = true; });
    hintButton.disabled = true;
    flagButton.hidden = true;
    remindButton.hidden = true;
  }

  function updateButtons() {
    const allHints = state.hintsUsed >= item.hint_count;
    hintButton.disabled = allHints || state.resolved !== null;
    remindButton.disabled = state.reminded || state.resolved !== null;
    hintButton.textContent = allHints ? "No more hints" : `Give me a hint (${state.hintsUsed + 1} of ${item.hint_count})`;
    solutionButton.hidden = state.resolved !== null || !(state.wrong >= 2 || (allHints && state.wrong >= 1));
  }

  function networkMessage(failure) {
    return failure instanceof ApiError && failure.kind === "offline"
      ? "You are offline. Your answer is still here. Try again when you are back online."
      : "That did not go through. Nothing is lost. Please try again.";
  }

  async function showExplanation(kind) {
    try {
      const body = await api("/api/practice/explain", { item_id: item.id, kind });
      clear(explanation);
      explanation.append(h("section", { class: `explain-card fade-in explain-card--${kind}`, "aria-label": "Explanation" },
        h("p", { class: "eyebrow" }, kind === "idea" ? "Think about it this way" : "Why it works"),
        h("p", {}, body.text)));
      if (body.trap_note) {
        explanation.append(h("section", { class: "explain-card explain-card--trap fade-in", "aria-label": "A common trap" },
          h("p", { class: "eyebrow" }, "A common trap"), h("p", {}, body.trap_note)));
      }
    } catch {
      // The feedback above still stands; the explanation can be requested again on the next try.
    }
  }

  // ---- memory-linked questions (F09) ----------------------------------------------------------
  async function showRemember() {
    if (memory?.role !== "store") return;
    try {
      const body = await api("/api/practice/remember", { item_id: item.id });
      clear(memoryHolder);
      memoryHolder.append(h("section", { class: "remember-card fade-in", "aria-label": "Remember this answer" },
        h("p", { class: "eyebrow" }, "Remember this answer"),
        h("p", { class: "remember-card__value" }, `${body.label} = ${body.value}`),
        h("p", { class: "small" }, body.text)));
    } catch { /* the question itself is done; the card is a bonus */ }
  }

  function showReuseNote() {
    if (memory?.role !== "reuse" || !memoryHolder) return;
    clear(memoryHolder);
    const easy = state.reminded || state.resolved !== "first_try";
    memoryHolder.append(h("p", { class: "small muted" }, easy
      ? "A reminder or a second try is completely fine. That is what they are for, and it helps the value stick."
      : "You remembered it without any help."));
  }

  async function showReminder() {
    try {
      const body = await api("/api/practice/remind", { item_id: item.id });
      clear(remindPanel);
      remindPanel.append(h("div", { class: "hint-panel fade-in" },
        h("p", {}, h("strong", {}, "Reminder. "), body.text),
        h("p", { class: "hint-panel__mark" }, "Reminder used")));
      remindButton.disabled = true;
    } catch (failure) {
      clear(feedback);
      feedback.append(banner("info", "Could not get the reminder.", networkMessage(failure)));
    }
  }
  remindButton.addEventListener("click", async () => {
    if (state.resolved) return;
    state.reminded = true;
    persist();
    await showReminder();
    updateButtons();
  });

  // ---- flawed questions: the positive reveal of the hidden catch ----------------------------
  function showReveal(info, how, matchesNaive = false) {
    clear(reveal);
    clear(flagNote);
    const title = how === "spotted" ? "You spotted the catch!" : "Nice try! This was actually a flawed question.";
    const lead = how === "spotted"
      ? "You noticed it before answering. A quiet mark is saved in your record."
      : `It had a hidden catch, and many people miss it. ${matchesNaive ? "The sum itself works out, which is exactly why the catch is easy to miss. " : ""}Falling for it is not a mistake on your record.`;
    reveal.append(banner("correct", title, lead));
    reveal.append(h("section", { class: "explain-card explain-card--catch fade-in", "aria-label": "The hidden catch" },
      h("p", { class: "eyebrow" }, "The hidden catch"),
      h("p", {}, info.catch),
      info.illustration ? drawIllustration(info.illustration) : null,
      h("p", { class: "small" }, h("strong", {}, "What would work: "), info.repair)));
  }

  function resolveFlawed(how, info, extra = {}) {
    state.resolved = how === "spotted" ? "spotted" : "flawed";
    persist();
    onAttempt?.({
      session_id: getSessionId?.() ?? "lesson", item_id: item.id, correct: how === "spotted",
      attempt_no: Math.max(1, state.attempts), hints_used: state.hintsUsed, misconception_tags: [],
      response: extra.response ?? "", approach: state.approach, group: item.group ?? "",
      ts: new Date().toISOString(), time_ms: Date.now() - state.startedAt,
      source: how === "spotted" ? "spot" : "flawed",
    });
    thinkingHolder.hidden = true;
    clear(feedback);
    showReveal(info, how, extra.matchesNaive);
    lock();
    onResolved?.({ resolution: state.resolved, attempts: state.attempts, hintsUsed: state.hintsUsed });
  }

  flagButton.addEventListener("click", async () => {
    if (state.resolved) return;
    flagButton.disabled = true;
    try {
      const body = await api("/api/practice/flag", { item_id: item.id });
      if (body.flawed) {
        resolveFlawed("spotted", body.reveal);
      } else {
        clear(flagNote);
        flagNote.append(banner("info", body.title, body.message));
        flagButton.disabled = false;
      }
    } catch (failure) {
      clear(flagNote);
      flagNote.append(banner("info", "Could not check that.", networkMessage(failure)));
      flagButton.disabled = false;
    }
  });

  // ---- "How are you thinking about this?" (only on harder questions, always skippable) -------
  function mountThinking() {
    if (!item.thinking || state.resolved) return;
    const result = h("div", { class: "thinking__result", "aria-live": "polite" });
    const typed = h("input", { id: `plan-${item.id}`, type: "text", maxlength: 300, autocomplete: "off", placeholder: "In a few words…" });
    const choose = async (payload, label) => {
      thinkingHolder.querySelectorAll("button, input").forEach((el) => { el.disabled = true; });
      state.approach = payload.approach_id ?? "typed";
      persist();
      clear(result);
      result.append(h("p", { class: "small muted", role: "status" }, "Looking at your plan…"));
      try {
        const body = await api("/api/practice/approach", { item_id: item.id, ...payload });
        clear(result);
        if (body.spotted && body.reveal) {
          state.approach = "noticed";
          resolveFlawed("spotted", body.reveal);
          return;
        }
        const verdict = body.verdict;
        result.append(banner(VERDICT_KIND[verdict] ?? "info", VERDICT_LABEL[verdict] ?? "Thanks for sharing.", body.response,
          body.best_method && verdict !== "unclear" ? h("p", { class: "small" }, h("strong", {}, "A good way to think about it: "), body.best_method) : null,
          body.masked ? h("p", { class: "small muted" }, "No need to share personal details here. I've left that part out.") : null));
      } catch (failure) {
        clear(result);
        result.append(banner("info", "Could not look at your plan.", networkMessage(failure)));
        thinkingHolder.querySelectorAll("button, input").forEach((el) => { el.disabled = false; });
      }
      void label;
    };
    thinkingHolder.append(h("section", { class: "thinking__card", "aria-labelledby": `think-${item.id}` },
      h("p", { class: "eyebrow" }, "Optional"),
      h("h3", { id: `think-${item.id}` }, item.thinking.prompt),
      h("div", { class: "chips" },
        item.thinking.approaches.map((a) => h("button", { type: "button", class: "chip", onclick: () => choose({ approach_id: a.id }, a.text) }, a.text))),
      h("div", { class: "thinking__typed" },
        h("label", { for: typed.id, class: "small muted" }, "Or say it in your own words"),
        h("div", { class: "row" }, typed,
          h("button", { type: "button", class: "btn", onclick: () => { if (typed.value.trim()) choose({ text: typed.value.trim() }, "typed"); } }, "Send"),
          h("button", { type: "button", class: "btn btn--quiet", onclick: () => { state.approach = "skipped"; persist(); thinkingHolder.hidden = true; } }, "Skip"))),
      result));
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (state.resolved) return;
    const response = readResponse().trim();
    if (!response) {
      setError(item.type === "multiple_choice" ? "Please choose an answer." : "Please type an answer.");
      return;
    }
    setError(null);
    submit.disabled = true;
    try {
      const result = await api("/api/practice/check", { item_id: item.id, response });
      if (result.status === "invalid") {
        setError(result.feedback);
        return;
      }
      if (result.status === "flawed") {
        state.attempts += 1;
        resolveFlawed("answered", result.reveal, { response, matchesNaive: result.matches_naive });
        return;
      }
      state.attempts += 1;
      const correct = result.status === "correct";
      if (!correct) state.wrong += 1;
      if (correct) state.resolved = state.attempts === 1 && helpUsed() === 0 ? "first_try" : "after_help";
      persist();
      onAttempt?.({
        session_id: getSessionId?.() ?? "lesson", item_id: item.id, correct, attempt_no: state.attempts,
        hints_used: helpUsed(), misconception_tags: result.misconception_tags, response,
        approach: state.approach, group: item.group ?? "", ts: new Date().toISOString(),
        time_ms: Date.now() - state.startedAt, source,
      });
      clear(feedback);
      if (correct) {
        feedback.append(banner("correct", "Correct.", result.explanation));
        lock();
        await showExplanation("intuition");
        await showRemember();
        showReuseNote();
        onResolved?.({ resolution: state.resolved, attempts: state.attempts, hintsUsed: state.hintsUsed });
      } else {
        const extra = result.visual === "square_vs_double" ? [h("div", { class: "feedback-visual" }, drawSquareVsDouble(item.focus_n))] : [];
        const review = source === "practice" && item.lesson_id
          ? [h("p", { class: "small review-link" }, "Need the idea again? ", h("a", { href: `/lesson/${item.lesson_id}` }, "Review the lesson"))] : [];
        feedback.append(banner("retry", "Take another look.", result.feedback, ...extra, ...review));
        // After a wrong answer: explain the idea (without giving the answer away). In the lesson's
        // prediction step the question is not graded, so the full explanation comes straight away.
        await showExplanation(explainOn === "first-attempt" ? "intuition" : "idea");
      }
      updateButtons();
    } catch (failure) {
      clear(feedback);
      feedback.append(banner("info", "Could not check that.", networkMessage(failure)));
    } finally {
      if (!state.resolved) submit.disabled = false;
    }
  });

  hintButton.addEventListener("click", async () => {
    try {
      const body = await api("/api/practice/hint", { item_id: item.id, level: state.hintsUsed + 1 });
      state.hintsUsed += 1;
      persist();
      hints.append(h("div", { class: "hint-panel fade-in" },
        h("p", {}, h("strong", {}, `Hint ${body.level}. `), body.text),
        h("p", { class: "hint-panel__mark" }, "Hint used")));
      updateButtons();
    } catch (failure) {
      clear(feedback);
      feedback.append(banner("info", "Could not get a hint.", networkMessage(failure)));
    }
  });

  solutionButton.addEventListener("click", async () => {
    try {
      const body = await api("/api/practice/solution", { item_id: item.id });
      state.resolved = "revealed";
      persist();
      clear(feedback);
      feedback.append(banner("info", "Here is how it works.", body.solution));
      lock();
      updateButtons();
      await showExplanation("intuition");
      await showRemember();
      onResolved?.({ resolution: "revealed", attempts: state.attempts, hintsUsed: state.hintsUsed });
    } catch (failure) {
      clear(feedback);
      feedback.append(banner("info", "Could not load the explanation.", networkMessage(failure)));
    }
  });

  // Resume after a reload: show where the learner was.
  (async () => {
    if (state.hintsUsed > 0) {
      for (let level = 1; level <= state.hintsUsed; level += 1) {
        try {
          const body = await api("/api/practice/hint", { item_id: item.id, level });
          hints.append(h("div", { class: "hint-panel" }, h("p", {}, h("strong", {}, `Hint ${body.level}. `), body.text), h("p", { class: "hint-panel__mark" }, "Hint used")));
        } catch { break; }
      }
    }
    if (state.resolved === "flawed" || state.resolved === "spotted") {
      lock();
      try {
        showReveal(await api("/api/practice/reveal", { item_id: item.id }), state.resolved === "spotted" ? "spotted" : "answered");
      } catch { /* the reveal can be asked for again after a reload */ }
      onResolved?.({ resolution: state.resolved, attempts: state.attempts, hintsUsed: state.hintsUsed, resumed: true });
    } else if (state.resolved) {
      lock();
      feedback.append(banner(state.resolved === "revealed" ? "info" : "correct", state.resolved === "revealed" ? "You looked at the worked explanation." : "Correct.", ""));
      await showExplanation("intuition");
      await showRemember();
      showReuseNote();
      onResolved?.({ resolution: state.resolved, attempts: state.attempts, hintsUsed: state.hintsUsed, resumed: true });
    } else {
      if (state.reminded) await showReminder();
      if (state.attempts > 0 && explainOn !== "first-attempt") await showExplanation("idea");
      if (explainOn === "first-attempt" && state.attempts > 0) await showExplanation("intuition");
      mountThinking();
    }
    updateButtons();
  })();

  return {
    state,
    focus: () => (form.querySelector("input:not([disabled])") ?? submit).focus(),
    tutorState: () => ({
      item_id: item.id,
      hints_used: state.hintsUsed,
      item_state: state.resolved === "revealed" ? "revealed" : state.resolved ? "solved" : "open",
    }),
  };
}
