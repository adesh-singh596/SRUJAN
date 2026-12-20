/*
 * Informal feedback capture view (#/capture).
 * Lets employees log notes from unofficial conversations and see them
 * analysed immediately as employee-reported (unverified).
 */

import { addInformal } from "../api.js";
import {
  categoryBadge,
  clear,
  confidenceText,
  el,
  formatDate,
  getFriendlyErrorMessage,
  sentimentBadge,
  showToast,
  themeName,
  trustBadge,
} from "../ui.js";

const MAX_NOTE_LENGTH = 1000;

// In-memory history for the current browser session (newest first).
const sessionNotes = [];

function toLocalDateTimeInputValue(date = new Date()) {
  const pad = (n) => String(n).padStart(2, "0");
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  );
}

function formatConfidenceForResult(value) {
  const num = Number(value);
  if (!Number.isFinite(num)) {
    return "Confidence unknown";
  }
  if (Math.max(0, Math.min(1, num)) < 0.4) {
    return "low confidence, labelled uncertain";
  }
  return confidenceText(num);
}

function hasUncertainLabel(record) {
  return (
    record.category === "uncertain" ||
    record.sentiment === "uncertain" ||
    record.theme === "uncertain"
  );
}

function buildResultCard(record, elapsedSeconds, onAddAnother) {
  const isUncertain = hasUncertainLabel(record);
  const confNum = Number(record.confidence);
  const isLowConf = Number.isFinite(confNum) && confNum < 0.4;

  const themeHref = `#/themes/${encodeURIComponent(record.theme || "uncertain")}`;

  const children = [
    el("div", { className: "capture-result-header" }, [
      el("h2", { className: "capture-result-title" }, "Saved and analysed"),
      el("div", { className: "capture-result-badges" }, [
        trustBadge(record.trust_level || "employee_reported"),
        el(
          "span",
          { className: "capture-timing" },
          `Analysed in ${elapsedSeconds.toFixed(2)} s`
        ),
      ]),
    ]),
    el("p", { className: "capture-result-text" }, record.text || ""),
    el("dl", { className: "capture-result-grid" }, [
      el("div", { className: "capture-result-item" }, [
        el("dt", {}, "Category"),
        el("dd", {}, categoryBadge(record.category)),
      ]),
      el("div", { className: "capture-result-item" }, [
        el("dt", {}, "Sentiment"),
        el("dd", {}, sentimentBadge(record.sentiment)),
      ]),
      el("div", { className: "capture-result-item" }, [
        el("dt", {}, "Theme"),
        el("dd", {}, el("span", { className: "capture-theme-name" }, themeName(record.theme))),
      ]),
      el("div", { className: "capture-result-item" }, [
        el("dt", {}, "Confidence"),
        el(
          "dd",
          {},
          el(
            "span",
            { className: isLowConf ? "confidence-text confidence-low" : "confidence-text" },
            formatConfidenceForResult(record.confidence)
          )
        ),
      ]),
    ]),
  ];

  if (isUncertain) {
    children.push(
      el(
        "p",
        { className: "capture-uncertain-note" },
        "The system is not sure about at least one label. Saying so is better than guessing."
      )
    );
  }

  children.push(
    el("div", { className: "capture-result-actions" }, [
      el(
        "button",
        { type: "button", className: "btn btn-primary", onClick: onAddAnother },
        "Add another note"
      ),
      el(
        "a",
        { className: "btn btn-secondary", href: "#/records?trust_level=employee_reported" },
        "See in records"
      ),
      el(
        "a",
        { className: "btn btn-secondary", href: themeHref },
        "See this theme"
      ),
    ])
  );

  return el("section", { className: "panel record-informal capture-result", "aria-live": "polite" }, children);
}

function renderSessionList(listContainer) {
  clear(listContainer);

  listContainer.appendChild(
    el("h2", { className: "capture-section-title" }, "Recent notes from this session")
  );

  if (sessionNotes.length === 0) {
    listContainer.appendChild(
      el(
        "p",
        { className: "capture-empty-session" },
        "No notes saved in this session yet. Notes you add will appear here."
      )
    );
    return;
  }

  const list = el(
    "ul",
    { className: "capture-session-list" },
    sessionNotes.map((entry) =>
      el("li", { className: "capture-session-item record-informal" }, [
        el("div", { className: "capture-session-meta" }, [
          trustBadge(entry.record.trust_level || "employee_reported"),
          categoryBadge(entry.record.category),
          sentimentBadge(entry.record.sentiment),
          el("span", { className: "capture-session-theme" }, themeName(entry.record.theme)),
          el("span", { className: "capture-session-date" }, formatDate(entry.record.created_at)),
        ]),
        el("p", { className: "capture-session-text" }, entry.record.text || ""),
      ])
    )
  );

  listContainer.appendChild(list);
}

export function render(container) {
  clear(container);

  const pageHeader = el("div", { className: "page-header" }, [
    el("div", {}, [
      el("h1", { className: "page-title" }, "Add an informal note"),
      el(
        "p",
        { className: "page-subtitle" },
        "Capture feedback from a conversation, standup, or support call."
      ),
    ]),
  ]);

  const notice = el(
    "p",
    { className: "capture-trust-notice" },
    "Notes from conversations are saved as employee-reported. They are never counted as verified feedback. Nothing is scanned automatically: employees choose what to share."
  );

  // Form controls
  const noteInput = el("textarea", {
    id: "capture-text",
    className: "textarea capture-textarea",
    rows: "5",
    required: true,
    maxLength: MAX_NOTE_LENGTH + 50,
    placeholder: "Example: Two evening callers asked why live ETA jumped from 15 to 45 minutes.",
    "aria-describedby": "capture-text-hint capture-text-error",
  });

  const counterEl = el("span", { className: "capture-counter", id: "capture-text-hint" }, `0 / ${MAX_NOTE_LENGTH}`);
  const textErrorEl = el("span", { className: "field-error", id: "capture-text-error", hidden: true });

  const areaInput = el("input", {
    id: "capture-area",
    type: "text",
    className: "input",
    placeholder: "e.g. delivery, payments, refunds, app",
  });

  const customerInput = el("input", {
    id: "capture-customer",
    type: "text",
    className: "input",
    placeholder: "Optional customer name",
  });

  const dateInput = el("input", {
    id: "capture-date",
    type: "datetime-local",
    className: "input",
    value: toLocalDateTimeInputValue(),
  });

  const anonymousToggle = el("input", {
    id: "capture-anonymous",
    type: "checkbox",
  });

  const apiErrorEl = el("div", {
    className: "capture-api-error",
    role: "alert",
    hidden: true,
  });

  const submitBtn = el(
    "button",
    { type: "submit", className: "btn btn-primary" },
    "Save note"
  );

  const resultSlot = el("div", { className: "capture-result-slot" });
  const sessionSlot = el("section", { className: "capture-session-section" });

  function updateCounter() {
    const len = noteInput.value.length;
    counterEl.textContent = `${len} / ${MAX_NOTE_LENGTH}`;
    counterEl.classList.toggle("is-over-limit", len > MAX_NOTE_LENGTH);
  }

  function clearFieldError() {
    textErrorEl.hidden = true;
    textErrorEl.textContent = "";
    noteInput.removeAttribute("aria-invalid");
  }

  function showFieldError(msg) {
    textErrorEl.textContent = msg;
    textErrorEl.hidden = false;
    noteInput.setAttribute("aria-invalid", "true");
  }

  function resetFormForNextNote() {
    noteInput.value = "";
    areaInput.value = "";
    customerInput.value = "";
    dateInput.value = toLocalDateTimeInputValue();
    anonymousToggle.checked = false;
    apiErrorEl.hidden = true;
    apiErrorEl.textContent = "";
    clearFieldError();
    updateCounter();
    noteInput.focus();
  }

  noteInput.addEventListener("input", () => {
    updateCounter();
    if (!textErrorEl.hidden) {
      clearFieldError();
    }
  });

  const form = el("form", { className: "panel capture-form", noValidate: true }, [
    el("div", { className: "field" }, [
      el("div", { className: "capture-label-row" }, [
        el("label", { className: "label", htmlFor: "capture-text" }, "What did you hear?"),
        counterEl,
      ]),
      noteInput,
      textErrorEl,
    ]),
    el("div", { className: "capture-optional-grid" }, [
      el("div", { className: "field" }, [
        el("label", { className: "label", htmlFor: "capture-area" }, "Product area (optional)"),
        areaInput,
      ]),
      el("div", { className: "field" }, [
        el("label", { className: "label", htmlFor: "capture-customer" }, "Customer (optional)"),
        customerInput,
      ]),
      el("div", { className: "field" }, [
        el("label", { className: "label", htmlFor: "capture-date" }, "Date and time (optional)"),
        dateInput,
      ]),
    ]),
    el("div", { className: "field capture-toggle-field" }, [
      el("label", { className: "checkbox-row", htmlFor: "capture-anonymous" }, [
        anonymousToggle,
        el("span", {}, "Keep my name out of this"),
      ]),
      el(
        "span",
        { className: "field-hint" },
        "When checked, the reporter is saved as anonymous."
      ),
    ]),
    apiErrorEl,
    el("div", { className: "capture-form-actions" }, [submitBtn]),
  ]);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    apiErrorEl.hidden = true;
    apiErrorEl.textContent = "";
    clearFieldError();

    const rawText = noteInput.value;
    const trimmed = rawText.trim();

    if (!trimmed) {
      showFieldError("Enter a short note describing what you heard before saving.");
      noteInput.focus();
      return;
    }

    if (rawText.length > MAX_NOTE_LENGTH) {
      showFieldError(`Keep the note within ${MAX_NOTE_LENGTH} characters (currently ${rawText.length}).`);
      noteInput.focus();
      return;
    }

    const payload = {
      text: trimmed,
      anonymous: Boolean(anonymousToggle.checked),
    };

    const area = areaInput.value.trim();
    if (area) payload.product_area = area;

    const customer = customerInput.value.trim();
    if (customer) payload.customer = customer;

    if (dateInput.value) {
      const parsedDate = new Date(dateInput.value);
      if (!Number.isNaN(parsedDate.getTime())) {
        payload.created_at = parsedDate.toISOString();
      }
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Saving...";
    const startedAt = performance.now();

    try {
      const savedRecord = await addInformal(payload);
      const elapsedSeconds = Math.max(0.01, (performance.now() - startedAt) / 1000);

      sessionNotes.unshift({ record: savedRecord, elapsedSeconds });

      clear(resultSlot);
      resultSlot.appendChild(buildResultCard(savedRecord, elapsedSeconds, resetFormForNextNote));
      renderSessionList(sessionSlot);
      showToast("Note saved as employee-reported.", "success");
    } catch (err) {
      // Never clear the typed text on an error.
      const msg = getFriendlyErrorMessage(err, "Could not save the note. Check the input and try again.");
      apiErrorEl.textContent = msg;
      apiErrorEl.hidden = false;
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = "Save note";
    }
  });

  renderSessionList(sessionSlot);

  container.appendChild(
    el("div", { className: "insights-page capture-page" }, [
      pageHeader,
      notice,
      form,
      resultSlot,
      sessionSlot,
    ])
  );
}
