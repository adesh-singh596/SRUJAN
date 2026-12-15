/*
 * Stub view for Member 2: Guided exhibition demo walkthrough (#/walkthrough).
 */

import { clear, el } from "../ui.js";

export function render(container) {
  clear(container);

  container.appendChild(
    el("section", { className: "state-box state-empty" }, [
      el("h1", { className: "state-title" }, "Demo walkthrough"),
      el("p", { className: "state-message" }, "This view is being built."),
      el("div", { className: "state-actions" }, [
        el("a", { className: "btn btn-secondary", href: "#/" }, "Back to home"),
      ]),
    ])
  );
}
