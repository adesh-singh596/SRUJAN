/*
 * Stub view for Member 2: Informal feedback capture and CSV import (#/capture, #/import).
 */

import { clear, el } from "../ui.js";

export function render(container, params = {}) {
  clear(container);

  const isImport = params && params.mode === "import";
  const heading = isImport ? "Import a CSV" : "Add an informal note";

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
