// Tutor panel: a topic-scoped chat. Replies are checked on the server before they reach us.
import { api, ApiError } from "./api.js";
import { renderExample, renderVisual } from "./tutor-visual.js";
import { banner, clear, h } from "./ui.js";

export async function mountTutor(root, { topic, getContext, onBack, onVisual, onChallenge }) {
  let mode = "demo";
  try {
    const health = await api("/health");
    mode = health.tutor_provider === "mock" ? "demo" : "ai";
  } catch {
    // The label is corrected from the first reply.
  }

  const log = h("div", { class: "tutor-log", role: "log", "aria-live": "polite", "aria-label": "Tutor conversation" });
  // The picture for the latest explanation sits above the conversation, always fully in view.
  const visualSlot = h("div", { class: "tutor-visual-slot" });
  const badge = h("span", { class: "tag" });
  const note = h("p", { class: "small muted" });
  const input = h("input", {
    id: "tutor-input", type: "text", autocomplete: "off", maxlength: 400,
    placeholder: "Ask about this question…", "aria-label": "Ask your tutor",
  });
  const send = h("button", { type: "submit", class: "btn btn--primary" }, "Send");
  const history = [];
  const shownExamples = [];
  const shownQuestions = []; // harder questions already given in this conversation
  // The header always says what the tutor can help with on this screen.
  const topicLine = h("p", { class: "tutor-panel__topic" }, "Tutor");
  Promise.resolve(typeof topic === "function" ? topic() : topic)
    .then((name) => { topicLine.textContent = `Tutor · helps with: ${name}`; })
    .catch(() => { topicLine.textContent = "Tutor · helps with this lesson"; });

  function setMode(next) {
    mode = next;
    badge.textContent = mode === "ai" ? "AI tutor" : "Demo tutor (scripted, not AI)";
    note.textContent = mode === "ai"
      ? "You are talking to an AI. It can make mistakes. Please do not type your name or other personal details."
      : "Demo mode: these replies are scripted, not AI. It still only helps with this question.";
  }
  setMode(mode);

  function say(role, text, ...extra) {
    log.append(h("div", { class: `bubble bubble--${role} fade-in` }, h("p", {}, text), ...extra));
    log.scrollTop = log.scrollHeight;
  }

  async function ask(message) {
    const text = message.trim();
    if (!text) return;
    say("learner", text);
    input.value = "";
    send.disabled = true;
    const waiting = h("p", { class: "small muted", role: "status" }, "Thinking…");
    log.append(waiting);
    try {
      const context = getContext();
      const body = await api("/api/tutor", {
        message: text, history: history.slice(-4), recent_attempts: [], seen_example_ids: shownExamples.slice(-60), ...context,
        seen_item_ids: [...(context.seen_item_ids ?? []), ...shownQuestions].slice(-300),
      });
      waiting.remove();
      // A picture belongs to the reply it came with: never leave an earlier one beside a new answer.
      visualSlot.replaceChildren();
      setMode(body.mode);
      const privacy = body.masked
        ? [h("p", { class: "small muted" }, "No need to share personal details here. I've left that part out.")]
        : [];
      if (body.degraded) {
        log.append(banner("info", "The tutor is resting.", body.reply), ...privacy);
      } else {
        const back = body.scope === "refused" && onBack
          ? [h("button", { type: "button", class: "btn btn--quiet", onclick: onBack }, "Back to the question")]
          : [];
        say("tutor", body.reply, ...privacy, ...back);
        if (body.example) {
          shownExamples.push(body.example.id);
          const card = renderExample(body.example, { onClose: () => card.remove() });
          visualSlot.replaceChildren(card);
          card.scrollIntoView({ block: "nearest" });
        }
        if (body.challenge && onChallenge) {
          shownQuestions.push(body.challenge.id);
          const holder = h("div", { class: "card stack challenge" }, h("p", { class: "eyebrow" }, "A harder question"));
          log.append(holder);
          onChallenge(body.challenge, holder);
          holder.scrollIntoView({ block: "start" });
        }
        if (body.visual) {
          const card = renderVisual(body.visual, { onClose: () => card.remove() });
          if (onVisual?.(body.visual)) card.append(h("p", { class: "small muted" }, "The picture on the left now shows the same example."));
          visualSlot.replaceChildren(card);
          card.scrollIntoView({ block: "nearest" });
        }
      }
      history.push({ role: "learner", text: text.slice(0, 500) }, { role: "tutor", text: body.reply.slice(0, 500) });
    } catch (failure) {
      waiting.remove();
      const offline = failure instanceof ApiError && failure.kind === "offline";
      log.append(banner("info", offline ? "You are offline." : "The tutor could not be reached.",
        offline ? "Your progress is safe. Reconnect to ask the tutor." : "You can still use the hints. Try again in a moment."));
    } finally {
      send.disabled = false;
    }
  }

  const form = h("form", { class: "tutor-form", novalidate: true, onsubmit: (event) => { event.preventDefault(); ask(input.value); } },
    h("label", { for: "tutor-input", class: "visually-hidden" }, "Ask your tutor"), input, send);

  root.append(
    topicLine,
    badge, note, visualSlot, log,
    h("div", { class: "chips" },
      h("button", { type: "button", class: "chip", onclick: () => ask("Can I have a hint?") }, "Ask for a hint"),
      h("button", { type: "button", class: "chip", onclick: () => ask("Why does it work like that?") }, "Why?")),
    form,
  );
  say("tutor", "Hi! Ask me about this question and I'll help you think it through. I won't just give the answer.");
}

// Present view: the tutor is hidden until opened.
export function wireTutorToggle() {
  const panel = document.getElementById("tutor-panel");
  const toggle = document.getElementById("tutor-toggle");
  if (!panel || !toggle) return;
  toggle.addEventListener("click", () => {
    const open = panel.dataset.open !== "true";
    panel.dataset.open = String(open);
    toggle.setAttribute("aria-expanded", String(open));
  });
}
