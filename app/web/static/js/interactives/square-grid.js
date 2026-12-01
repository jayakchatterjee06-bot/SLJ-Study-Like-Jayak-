// Lesson 1 interactive: the square grid (see ../squares.js).
import { h } from "../ui.js";
import { createSquareModel } from "../squares.js";

export function createSquareGrid(root, config, hooks) {
  const model = createSquareModel(root, {
    value: 4,
    onChange: ({ touched, userChange }) => { if (userChange && touched) hooks.touched(); },
  });
  return {
    enterStage(stage, slot) {
      model.setContrast(false);
      if (stage === "interact") {
        model.setN(12);
        const button = h("button", { type: "button", class: "btn btn--primary", "aria-pressed": "false" }, "Compare 12² with 12 × 2");
        button.addEventListener("click", () => {
          model.setN(12);
          model.setContrast(true);
          button.setAttribute("aria-pressed", "true");
          hooks.done();
        });
        slot.append(button);
        if (hooks.isDone()) { model.setContrast(true); button.setAttribute("aria-pressed", "true"); }
      }
      if (stage === "explain") { model.setN(12); model.setShowChange(true); }
    },
    afterPredict() { model.setN(12); model.setShowChange(true); },
    tutor: () => ({ current_n: model.getN() }),
  };
}
