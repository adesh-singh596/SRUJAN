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

  const aboutPanel = el(
    "aside",
    { className: "about-demo-panel", "aria-labelledby": "about-demo-heading" },
    [
      el("div", { className: "about-demo-header" }, [
        el("h2", { id: "about-demo-heading", className: "about-demo-title" }, "About this demo"),
        el("span", { className: "field-hint" }, "Tip: press Shift+R here to reset demo data."),
      ]),
      el("div", { className: "about-demo-grid" }, [
        el("div", { className: "about-demo-item" }, [
          el("h3", { className: "about-demo-label" }, "Synthetic data"),
          el(
            "p",
            { className: "about-demo-copy" },
            "All records are fictional demo data for QuickBite, a sample food-delivery app built for the SRUJAN exhibition. No real customer feedback is used."
          ),
        ]),
        el("div", { className: "about-demo-item" }, [
          el("h3", { className: "about-demo-label" }, "What trust levels mean"),
          el(
            "p",
            { className: "about-demo-copy" },
            "Official records come from imported support or review files. Employee-reported (unverified) notes come from informal conversations and stay separate from verified counts. Themes earn a Strong signal badge only with 3 or more independent reporters."
          ),
        ]),
        el("div", { className: "about-demo-item" }, [
          el("h3", { className: "about-demo-label" }, "Advisory actions"),
          el(
            "p",
            { className: "about-demo-copy" },
            "Any suggested actions are marked Advisory, needs human review. Uncertain labels are always shown honestly so teams know when confidence is low."
          ),
        ]),
      ]),
    ]
  );

  container.appendChild(el("div", {}, [hero, actions, legend, aboutPanel]));
}
