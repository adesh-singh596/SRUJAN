/*
 * Home view: first screen visitors see at the exhibition booth.
 * States what QuickBite Feedback does, explains trust labels, and offers three direct actions.
 */

import { clear, el, trustBadge } from "../ui.js";

export function render(container) {
  clear(container);

  const hero = el("section", { className: "home-hero" }, [
    el(
      "h1",
      { className: "home-title" },
      "Feedback from every source, including hallway conversations, in one place."
    ),
    el(
      "p",
      { className: "home-lead" },
      "Collect QuickBite customer exports and informal employee notes, classify each record offline, and trace every theme back to the original words."
    ),
    el("p", { className: "home-trust-note" }, [
      "Informal hallway and call notes are always marked ",
      trustBadge("employee_reported"),
      " and are never mixed into verified official counts.",
    ]),
  ]);

  const actions = el("section", { className: "action-strip", "aria-label": "Main actions" }, [
    el("div", { className: "action-column" }, [
      el("div", {}, [
        el("h2", { className: "action-heading" }, "Capture an informal note"),
        el(
          "p",
          { className: "action-copy" },
          "Log something a customer, rider, or partner told you offline and see its category, sentiment, and theme right away."
        ),
      ]),
      el("div", {}, [
        el("a", { className: "btn btn-primary", href: "#/capture" }, "Add a note"),
      ]),
    ]),
    el("div", { className: "action-column" }, [
      el("div", {}, [
        el("h2", { className: "action-heading" }, "Import official feedback"),
        el(
          "p",
          { className: "action-copy" },
          "Upload a CSV export from support or app reviews. Duplicates are skipped and failed rows are always shown."
        ),
      ]),
      el("div", {}, [
        el("a", { className: "btn btn-secondary", href: "#/import" }, "Import a CSV"),
      ]),
    ]),
    el("div", { className: "action-column" }, [
      el("div", {}, [
        el("h2", { className: "action-heading" }, "Inspect grouped themes"),
        el(
          "p",
          { className: "action-copy" },
          "Browse recurring topics, check whether independent reporters confirm a signal, and compare official and informal evidence."
        ),
      ]),
      el("div", {}, [
        el("a", { className: "btn btn-secondary", href: "#/themes" }, "See themes"),
      ]),
    ]),
  ]);

  const legend = el("section", { className: "home-provenance-key", "aria-label": "Trust labels" }, [
    el("span", {}, "Source labels used across all screens:"),
    trustBadge("official"),
    trustBadge("employee_reported"),
  ]);

  container.appendChild(el("div", {}, [hero, actions, legend]));
}
