// Behaviour for the component reference page only.
const toggle = document.getElementById("toggle-demo");
toggle.addEventListener("click", () => {
  toggle.setAttribute("aria-pressed", String(toggle.getAttribute("aria-pressed") !== "true"));
});
const modal = document.getElementById("demo-modal");
document.getElementById("open-modal").addEventListener("click", () => modal.showModal());
