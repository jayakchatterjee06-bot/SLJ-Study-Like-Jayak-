// One question with its answer field, staged hints, specific feedback and a worked solution.
// Used by the lesson (predict, apply) and by practice. Correctness always comes from the server.
import { api, ApiError } from "./api.js";
import { banner, clear, h } from "./ui.js";
import { drawSquareVsDouble } from "./squares.js";

export function mountItem(container, item, { source, getSessionId, onAttempt, onResolved } = {}) {
  const state = { attempts: 0, wrong: 0, hintsUsed: 0, resolved: null, startedAt: Date.now() };
  const feedback = h("div", { class: "item-feedback", "aria-live": "polite" });
  const hints = h("div", { class: "item-hints stack" });
  const hintButton = h("button", { type: "button", class: "btn" }, "Give me a hint");
  const solutionButton = h("button", { type: "button", class: "btn btn--quiet", hidden: true }, "Show the worked explanation");
  const submit = h("button", { type: "submit", class: "btn btn--primary" }, "Check my answer");
  const error = h("p", { class: "error", id: `err-${item.id}`, hidden: true });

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
    fieldset, error,
    h("div", { class: "row" }, submit, hintButton, solutionButton),
    feedback, hints);
  container.append(form);

  function setError(message) {
    error.hidden = !message;
    error.textContent = message ?? "";
  }

  function lock() {
    form.querySelectorAll("input, button").forEach((el) => { el.disabled = true; });
  }

  function updateButtons() {
    const allHints = state.hintsUsed >= item.hint_count;
    hintButton.disabled = allHints || state.resolved !== null;
    hintButton.textContent = allHints ? "No more hints" : `Give me a hint (${state.hintsUsed + 1} of ${item.hint_count})`;
    solutionButton.hidden = state.resolved !== null || !(state.wrong >= 2 || (allHints && state.wrong >= 1));
  }

  function networkMessage(failure) {
    return failure instanceof ApiError && failure.kind === "offline"
      ? "You are offline. Your answer is still here. Try again when you are back online."
      : "That did not go through. Nothing is lost. Please try again.";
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
      state.attempts += 1;
      const correct = result.status === "correct";
      onAttempt?.({
        session_id: getSessionId?.() ?? "lesson", item_id: item.id, correct, attempt_no: state.attempts,
        hints_used: state.hintsUsed, misconception_tags: result.misconception_tags,
        ts: new Date().toISOString(), time_ms: Date.now() - state.startedAt, source,
      });
      clear(feedback);
      if (correct) {
        state.resolved = state.attempts === 1 && state.hintsUsed === 0 ? "first_try" : "after_help";
        feedback.append(banner("correct", "Correct.", result.explanation));
        lock();
        onResolved?.({ resolution: state.resolved, attempts: state.attempts, hintsUsed: state.hintsUsed });
      } else {
        state.wrong += 1;
        const extra = result.visual === "square_vs_double" ? [h("div", { class: "feedback-visual" }, drawSquareVsDouble(item.focus_n))] : [];
        feedback.append(banner("retry", "Take another look.", result.feedback, ...extra));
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
      clear(feedback);
      feedback.append(banner("info", "Here is how it works.", body.solution));
      lock();
      updateButtons();
      onResolved?.({ resolution: "revealed", attempts: state.attempts, hintsUsed: state.hintsUsed });
    } catch (failure) {
      clear(feedback);
      feedback.append(banner("info", "Could not load the explanation.", networkMessage(failure)));
    }
  });

  updateButtons();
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
