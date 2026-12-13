// Login page: "Log in" and "Create a demo account", plus "Continue without an account".
// Demo login only: a made-up nickname and a 4-digit PIN. The PIN never leaves this page except
// in the request that checks it, and is never stored on this device.
import {
  clearGuest, DEFAULT_CHAPTER, getBackup, keyOf, pullProgress, saveBackup, setGuest, setSession,
} from "./account-backup.js";
import { clearChoice, setChoice } from "./choice.js";
import { banner, clear, h } from "./ui.js";

const root = document.getElementById("auth-root");
const params = new URLSearchParams(location.search);
let mode = "login"; // or "signup"
let message = null; // { kind, label, text }

const MESSAGES = {
  wrong_pin: ["That PIN isn't right", "Check the 4 digits and try again."],
  too_many_tries: ["Too many tries", "Wait a few minutes, then try again."],
  invalid: ["Check your details", "Use 2 to 20 letters, numbers or spaces for the name, and exactly 4 digits for the PIN."],
  nickname_taken: ["That name is taken", "Pick another made-up name, or log in if it is yours."],
  offline: ["You're offline", "Connect to the internet and try again."],
  server: ["Something went wrong", "That did not work. Nothing is lost. Please try again."],
  expired: ["Please log in again", "Your sign-in ran out. Enter your PIN to carry on where you were."],
};

async function post(path, body) {
  try {
    const response = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = response.status === 204 ? null : await response.json().catch(() => null);
    return { status: response.status, data };
  } catch {
    return { status: 0, data: null };
  }
}

function failure(status, data) {
  const code = typeof data?.detail === "string" ? data.detail : "";
  if (status === 0) return "offline";
  if (status === 429) return "too_many_tries";
  if (status === 401) return "wrong_pin";
  if (status === 409) return "nickname_taken";
  if (status === 422 || code === "invalid") return "invalid";
  return "server";
}

// The chapter and class are kept per account: a device shared by two learners follows whoever signed in.
async function useProfileChoice(profile) {
  if (!profile?.grade || !profile?.chapter) { clearChoice(); return; }
  let title = profile.chapter;
  try {
    const catalog = await (await fetch("/api/catalog")).json();
    title = catalog.chapters.find((c) => c.id === profile.chapter)?.title ?? title;
  } catch { /* the chip just shows the id */ }
  setChoice({ subject: "maths", subjectTitle: "Maths", chapter: profile.chapter, chapterTitle: title, grade: profile.grade });
}

// After any successful sign-in: remember who, keep a backup copy, and bring the progress up to date.
async function enter(result, nextPage) {
  const user = result.data.user;
  setSession(user);
  clearGuest();
  saveBackup(user.key, { nickname: user.nickname, ...result.data.backup });
  let me = null;
  try {
    const response = await fetch("/api/me");
    if (response.ok) me = await response.json();
    if (me) {
      saveBackup(user.key, { profile: me.profile, last_plan: me.last_plan, last_assessment: me.last_assessment });
      const grade = me.profile?.grade ?? "8";
      const chapter = me.profile?.chapter ?? DEFAULT_CHAPTER;
      await useProfileChoice(me.profile);
      await pullProgress(`slj.u.${user.key}.progress.v1.${chapter}.${grade}`, chapter, grade);
    }
  } catch {
    // Offline right after login: carry on with what is on this device.
  }
  location.assign(nextPage(me));
}

const today = (iso) => iso && new Date(iso).toDateString() === new Date().toDateString();
const afterLogin = (me) => (me?.last_plan && today(me.last_plan.created_at) ? "/" : "/welcome");

async function logIn(nickname, pin) {
  const key = keyOf(nickname);
  let result = await post("/api/auth/login", { nickname, pin });
  if (result.status === 404) {
    // The server has no such account. If this device kept a backup, rebuild it from that.
    const backup = getBackup(key);
    if (!backup) return { missing: true };
    result = await post("/api/auth/restore", { nickname, pin, backup });
  }
  if (result.status === 200 || result.status === 201) {
    await enter(result, afterLogin);
    return {};
  }
  return { error: failure(result.status, result.data) };
}

async function signUp(nickname, pin) {
  const result = await post("/api/auth/signup", { nickname, pin });
  if (result.status === 201) {
    await enter(result, () => "/welcome");
    return {};
  }
  return { error: failure(result.status, result.data) };
}

function render() {
  clear(root);
  const form = h("form", { class: "auth__form stack", novalidate: true, autocomplete: "off" });
  const nick = h("input", { id: "nickname", name: "nickname", type: "text", maxlength: 20, autocomplete: "off", autocapitalize: "words", required: true, value: params.get("nickname") ?? "" });
  const pin = h("input", { id: "pin", name: "pin", type: "password", inputmode: "numeric", pattern: "[0-9]*", maxlength: 4, autocomplete: "off", required: true });
  const submit = h("button", { type: "submit", class: "btn btn--primary" }, mode === "login" ? "Log in" : "Create demo account");
  const status = h("div", { class: "auth__status", id: "auth-status", role: "status", "aria-live": "polite" });
  const show = (kind, [label, text], ...extra) => { clear(status); status.append(banner(kind, label, text, ...extra)); };
  if (message) show(message.kind, MESSAGES[message.code]);
  else if (params.get("expired")) show("info", MESSAGES.expired);

  form.append(
    h("div", { class: "field" }, h("label", { for: "nickname" }, "Nickname"), nick,
      h("span", { class: "helper" }, "A made-up name, 2 to 20 letters or numbers.")),
    h("div", { class: "field" }, h("label", { for: "pin" }, "4-digit PIN"), pin,
      h("span", { class: "helper" }, mode === "login" ? "The PIN you chose when you made your demo account." : "Choose any 4 digits you will remember.")),
    status,
    h("div", { class: "row" }, submit),
  );
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const name = nick.value;
    submit.disabled = true;
    clear(status);
    const outcome = mode === "login" ? await logIn(name, pin.value) : await signUp(name, pin.value);
    submit.disabled = false;
    if (outcome.missing) {
      show("info", ["We couldn't find that nickname", "Would you like to create a demo account with it?"],
        h("button", { type: "button", class: "btn", onclick: () => { params.set("nickname", name); mode = "signup"; message = null; render(); } }, "Create a demo account"));
    } else if (outcome.error) {
      show("retry", MESSAGES[outcome.error]);
      pin.value = "";
      (outcome.error === "nickname_taken" ? nick : pin).focus();
    }
  });

  const tabs = h("div", { class: "auth__tabs", role: "group", "aria-label": "Log in or create an account" },
    ...[["login", "Log in"], ["signup", "Create a demo account"]].map(([id, label]) =>
      h("button", { type: "button", class: "btn", "aria-pressed": String(mode === id), onclick: () => { mode = id; message = null; params.delete("expired"); render(); } }, label)));

  root.append(
    h("div", { class: "auth__card panel stack" },
      h("h1", {}, "Welcome to SLJ"),
      h("p", { class: "muted" }, "Sign in to keep your own progress. Or just look around as a guest."),
      tabs, form,
      h("p", { class: "muted auth__note" }, "Demo login. Use a made-up name, not your real full name, and a PIN you don't use anywhere else: a 4-digit PIN is not secure. Your data is kept for this demo only."),
      h("div", { class: "row" },
        h("button", { type: "button", class: "btn btn--quiet", id: "guest", onclick: () => { setGuest(); location.assign("/"); } }, "Continue without an account")),
    ),
  );
  (nick.value ? pin : nick).focus();
}

render();
