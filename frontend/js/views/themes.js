/*
 * Stub view for Member 2: Themes overview and theme detail (#/themes, #/themes/<id>).
 */

import { clear, el, themeName } from "../ui.js";

export function render(container, params = {}) {
  clear(container);

  const heading = params && params.theme ? `Theme: ${themeName(params.theme)}` : "Themes";

  container.appendChild(
    el("section", { className: "state-box state-empty" }, [
      el("h1", { className: "state-title" }, heading),
      el("p", { className: "state-message" }, "This view is being built."),
      el("div", { className: "state-actions" }, [
        el("a", { className: "btn btn-secondary", href: "#/" }, "Back to home"),
      ]),
    ])
  );
}
