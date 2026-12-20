/*
 * Guided exhibition demo walkthrough view (#/walkthrough).
 * Provides an in-memory 5-step demo checklist and collapsible presenter notes.
 */

import { clear, el } from "../ui.js";

const DEMO_STEPS = [
  {
    id: "import-csv",
    label: "Import a messy CSV",
    href: "#/import",
    note: "Point out how rows are validated, cleaned, and analysed into one consistent format.",
  },
  {
    id: "add-note",
    label: "Add a note from a conversation",
    href: "#/capture",
    note: "Type a quick note and show that it is saved as employee-reported (unverified) and labelled right away.",
  },
  {
    id: "filter-records",
    label: "Filter the records",
    href: "#/records",
    note: "Filter by trust level, theme, or sentiment to separate official imports from employee-reported notes.",
  },
  {
    id: "open-theme",
    label: "Open a theme and see the evidence",
    href: "#/themes",
    note: "Show the official vs employee-reported split, the Strong signal rule at 3+ independent reporters, and the linked records.",
  },
  {
    id: "reimport-csv",
    label: "Import the same file again and see 0 new records",
    href: "#/import",
    note: "Highlight that duplicate detection prevents double-counting when the same file is uploaded twice.",
  },
];

// Checked state is kept in memory for the current session only.
const checkedSteps = new Set();

export function render(container) {
  clear(container);

  const list = el(
    "ul",
    { className: "walkthrough-list" },
    DEMO_STEPS.map((step) => {
      const isDone = checkedSteps.has(step.id);
      const li = el("li", { className: `walkthrough-step${isDone ? " is-done" : ""}` });

      const checkbox = el("input", {
        id: `demo-step-${step.id}`,
        type: "checkbox",
        className: "walkthrough-checkbox",
        checked: isDone,
        onChange: () => {
          if (checkbox.checked) {
            checkedSteps.add(step.id);
            li.classList.add("is-done");
          } else {
            checkedSteps.delete(step.id);
            li.classList.remove("is-done");
          }
        },
      });

      const body = el("div", { className: "walkthrough-step-body" }, [
        el("a", { className: "walkthrough-step-title", href: step.href }, step.label),
        el("p", { className: "walkthrough-step-desc" }, step.note),
      ]);

      li.appendChild(checkbox);
      li.appendChild(body);
      return li;
    })
  );

  const presenterNotes = el("details", { className: "walkthrough-notes" }, [
    el("summary", { className: "walkthrough-notes-summary" }, "Presenter notes"),
    el("div", { className: "walkthrough-notes-body" }, [
      el("div", {}, [
        el("h2", { className: "walkthrough-pitch-title" }, "30-second pitch"),
        el(
          "p",
          { className: "walkthrough-pitch-text" },
          "QuickBite Feedback brings customer feedback from CSV uploads and informal employee conversations into one offline ledger. Every note is classified with rules-based analysis and a lightweight machine-learning fallback, keeps its trust label visible so employee-reported notes are never treated as verified, and links every theme back to the original records. Summaries and suggested actions are always advisory and need human review."
        ),
      ]),
      el("div", {}, [
        el("h2", { className: "walkthrough-pitch-title" }, "3-minute pitch"),
        el(
          "p",
          { className: "walkthrough-pitch-text" },
          "1. Problem: Feedback arrives in two very different places—official CSV exports from support or app stores, and informal notes employees hear in conversations. Mixing them silently creates noisy or misleading reports. " +
            "2. Safe demo data: Everything shown here is synthetic data for the fictional food-delivery app QuickBite, and the platform runs offline. " +
            "3. Honest classification: Incoming text goes through rules-based analysis with a lightweight ML fallback. When the system is not confident, it labels the record as uncertain instead of guessing. " +
            "4. Trust labels: Official imports and employee-reported notes are visually distinct (including a dashed outline and explicit label). A theme only receives a Strong signal badge when at least three employees report it independently. " +
            "5. Traceability and review: Every theme links directly to its underlying records side by side, and summaries carry an advisory notice because humans make the final decision. " +
            "6. Deduplication: Re-importing the same CSV yields zero new records so counts stay clean."
        ),
      ]),
    ]),
  ]);

  container.appendChild(
    el("div", { className: "insights-page walkthrough-page" }, [
      el("div", { className: "page-header" }, [
        el("div", {}, [
          el("h1", { className: "page-title" }, "Demo guide"),
          el(
            "p",
            { className: "page-subtitle" },
            "Five steps to walk visitors through the QuickBite feedback prototype. Checked state resets when the page reloads."
          ),
        ]),
      ]),
      list,
      presenterNotes,
    ])
  );
}
