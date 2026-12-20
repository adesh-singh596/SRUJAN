/*
 * Theme evidence view (#/themes/<theme_id>).
 * Shows the theme summary with clickable cited record IDs and splits
 * official vs employee-reported records side by side.
 */

import { getThemeRecords, getThemes } from "../api.js";
import {
  categoryBadge,
  clear,
  confidenceText,
  createLoadingSkeleton,
  createStateBox,
  el,
  formatDate,
  getFriendlyErrorMessage,
  sentimentBadge,
  themeName,
  trustBadge,
} from "../ui.js";

const PAGE_SIZE = 20;

const CATEGORY_OPTIONS = [
  { value: "", label: "All categories" },
  { value: "bug", label: "Bug" },
  { value: "feature_request", label: "Feature request" },
  { value: "complaint", label: "Complaint" },
  { value: "suggestion", label: "Suggestion" },
  { value: "praise", label: "Praise" },
  { value: "question", label: "Question" },
  { value: "uncertain", label: "Uncertain" },
];

function plural(count, singular, pluralWord = `${singular}s`) {
  return count === 1 ? singular : pluralWord;
}

/**
 * Render summary text as plain text nodes, turning cited IDs like "#12"
 * into buttons ONLY when that ID exists in the loaded records.
 */
function buildCitedSummary(summaryText, validIds, onCiteClick) {
  const container = el("p", { className: "evidence-summary-text" });
  const text = String(summaryText || "");
  const pattern = /#(\d+)/g;
  let lastIndex = 0;
  let match;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      container.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
    }
    const idNum = Number(match[1]);
    if (validIds.has(idNum)) {
      container.appendChild(
        el(
          "button",
          {
            type: "button",
            className: "evidence-cite-btn",
            onClick: () => onCiteClick(idNum),
          },
          `#${idNum}`
        )
      );
    } else {
      container.appendChild(document.createTextNode(match[0]));
    }
    lastIndex = pattern.lastIndex;
  }

  if (lastIndex < text.length) {
    container.appendChild(document.createTextNode(text.slice(lastIndex)));
  }

  return container;
}

function formatReporter(reporterId) {
  if (!reporterId) return "Not provided";
  if (String(reporterId).toLowerCase() === "anonymous") {
    return "Anonymous reporter";
  }
  return String(reporterId);
}

function buildRecordCard(record, themeId) {
  const isInformal = record.trust_level === "employee_reported";
  const cardId = `evidence-record-${record.feedback_id}`;
  const recordsHref = `#/records?theme=${encodeURIComponent(themeId)}&trust_level=${encodeURIComponent(
    record.trust_level || "official"
  )}`;

  const confNum = Number(record.confidence);
  const isLowConf = Number.isFinite(confNum) && confNum < 0.4;

  const footerItems = [
    isInformal
      ? el("span", {}, `Reporter: ${formatReporter(record.reporter_id)}`)
      : el("span", {}, `Source: ${record.source || "unknown"}`),
    el("a", { href: recordsHref }, "Open in records"),
  ];

  return el(
    "article",
    {
      id: cardId,
      className: `evidence-card ${isInformal ? "record-informal" : "record-official"}`,
      tabIndex: -1,
    },
    [
      el("div", { className: "evidence-card-top" }, [
        el("span", { className: "evidence-card-id" }, `#${record.feedback_id}`),
        el("span", {}, formatDate(record.created_at)),
      ]),
      el("div", { className: "evidence-card-badges" }, [
        trustBadge(record.trust_level),
        categoryBadge(record.category),
        sentimentBadge(record.sentiment),
        el(
          "span",
          { className: isLowConf ? "confidence-text confidence-low" : "confidence-text" },
          confidenceText(record.confidence)
        ),
      ]),
      el("p", { className: "evidence-card-text" }, record.text || ""),
      el("div", { className: "evidence-card-footer" }, footerItems),
    ]
  );
}

function createEvidenceColumn({ title, records, isInformal, themeId }) {
  const state = {
    sort: "newest",
    category: "",
    visibleCount: PAGE_SIZE,
  };

  const countEl = el("span", { className: "evidence-column-count" });
  const listEl = el("div", { className: "evidence-column" });
  const moreWrap = el("div", {});

  const sortSelect = el(
    "select",
    {
      className: "select",
      "aria-label": `${title} sort order`,
      onChange: () => {
        state.sort = sortSelect.value;
        state.visibleCount = PAGE_SIZE;
        updateColumn();
      },
    },
    [
      el("option", { value: "newest", selected: true }, "Newest first"),
      el("option", { value: "confidence" }, "Most confident first"),
    ]
  );

  const categorySelect = el(
    "select",
    {
      className: "select",
      "aria-label": `${title} category filter`,
      onChange: () => {
        state.category = categorySelect.value;
        state.visibleCount = PAGE_SIZE;
        updateColumn();
      },
    },
    CATEGORY_OPTIONS.map((opt) =>
      el("option", { value: opt.value }, opt.label)
    )
  );

  function getFilteredSorted() {
    const filtered = state.category
      ? records.filter((r) => (r.category || "uncertain") === state.category)
      : [...records];

    filtered.sort((a, b) => {
      if (state.sort === "confidence") {
        return (
          (Number(b.confidence) || 0) - (Number(a.confidence) || 0) ||
          String(b.created_at || "").localeCompare(String(a.created_at || ""))
        );
      }
      return (
        String(b.created_at || "").localeCompare(String(a.created_at || "")) ||
        (Number(b.feedback_id) || 0) - (Number(a.feedback_id) || 0)
      );
    });

    return filtered;
  }

  function updateColumn() {
    clear(listEl);
    clear(moreWrap);

    const items = getFilteredSorted();
    countEl.textContent = `${items.length} ${plural(items.length, "record")}`;

    if (records.length === 0) {
      if (isInformal) {
        listEl.appendChild(
          el("div", { className: "evidence-empty-col" }, [
            "No employee-reported notes for this theme yet. ",
            el("a", { href: "#/capture" }, "Add one from the capture form."),
          ])
        );
      } else {
        listEl.appendChild(
          el("div", { className: "evidence-empty-col" }, "No official records for this theme yet.")
        );
      }
      return;
    }

    if (items.length === 0) {
      listEl.appendChild(
        el("div", { className: "evidence-empty-col" }, "No records match the selected category.")
      );
      return;
    }

    const slice = items.slice(0, state.visibleCount);
    for (const rec of slice) {
      listEl.appendChild(buildRecordCard(rec, themeId));
    }

    if (items.length > state.visibleCount) {
      moreWrap.appendChild(
        el(
          "button",
          {
            type: "button",
            className: "btn btn-secondary btn-sm",
            onClick: () => {
              state.visibleCount += PAGE_SIZE;
              updateColumn();
            },
          },
          `Show more (${items.length - state.visibleCount} remaining)`
        )
      );
    }
  }

  function revealRecord(recordId) {
    const idx = getFilteredSorted().findIndex((r) => Number(r.feedback_id) === Number(recordId));
    if (idx === -1 && state.category) {
      state.category = "";
      categorySelect.value = "";
    }
    const items = getFilteredSorted();
    const targetIdx = items.findIndex((r) => Number(r.feedback_id) === Number(recordId));
    if (targetIdx >= state.visibleCount) {
      state.visibleCount = targetIdx + 1;
    }
    updateColumn();
  }

  updateColumn();

  const section = el("section", { className: "evidence-column" }, [
    el("div", { className: "evidence-column-header" }, [
      el("h2", { className: "evidence-column-title" }, title),
      countEl,
    ]),
    el("div", { className: "evidence-column-controls" }, [sortSelect, categorySelect]),
    listEl,
    moreWrap,
  ]);

  return { section, revealRecord };
}

export async function render(container, params = {}) {
  const themeId = String((params && params.theme) || "").trim();

  clear(container);
  container.appendChild(
    createLoadingSkeleton({ label: "Loading theme evidence", lines: 6, showHeader: true })
  );

  let recordsResponse;
  let themeMeta = null;

  try {
    const [recRes, allThemes] = await Promise.all([
      getThemeRecords(themeId, { limit: 200, offset: 0 }),
      getThemes(true).catch(() => []),
    ]);
    recordsResponse = recRes;
    if (Array.isArray(allThemes)) {
      themeMeta = allThemes.find((t) => t.theme === themeId) || null;
    }
  } catch (err) {
    clear(container);
    const isNotFound = err && Number(err.status) === 404;
    container.appendChild(
      createStateBox({
        kind: isNotFound ? "empty" : "error",
        headingTag: "h1",
        title: isNotFound ? "Theme not found" : "Could not load theme evidence",
        message: isNotFound
          ? `No theme matches "${themeId}".`
          : getFriendlyErrorMessage(err, "The records for this theme could not be loaded."),
        nextStep: isNotFound
          ? "Return to Themes to pick an available theme."
          : "Select Retry to try loading this theme again.",
        actions: [
          isNotFound
            ? null
            : el(
                "button",
                {
                  type: "button",
                  className: "btn btn-primary",
                  onClick: () => render(container, params),
                },
                "Retry"
              ),
          el("a", { className: "btn btn-secondary", href: "#/themes" }, "Back to themes"),
        ],
      })
    );
    return;
  }

  clear(container);

  const items = Array.isArray(recordsResponse && recordsResponse.items)
    ? recordsResponse.items
    : [];
  const officialRecords = items.filter((r) => r.trust_level !== "employee_reported");
  const informalRecords = items.filter((r) => r.trust_level === "employee_reported");

  // Use independent_reporters straight from the API when available; never recompute.
  const independentReporters = themeMeta ? Number(themeMeta.independent_reporters) || 0 : 0;
  const isStrongSignal = independentReporters >= 3;
  const validIds = new Set(items.map((r) => Number(r.feedback_id)));

  const officialCol = createEvidenceColumn({
    title: "Official feedback",
    records: officialRecords,
    isInformal: false,
    themeId,
  });

  const informalCol = createEvidenceColumn({
    title: "Employee-reported (unverified)",
    records: informalRecords,
    isInformal: true,
    themeId,
  });

  function highlightRecord(recordId) {
    officialCol.revealRecord(recordId);
    informalCol.revealRecord(recordId);
    const card = document.getElementById(`evidence-record-${recordId}`);
    if (!card) return;
    card.scrollIntoView({ behavior: "smooth", block: "center" });
    card.classList.add("is-highlighted");
    card.focus({ preventScroll: true });
    window.setTimeout(() => card.classList.remove("is-highlighted"), 2000);
  }

  const headerMetaChildren = [
    el("span", {}, `${items.length} ${plural(items.length, "record")}`),
    el("span", {}, `${officialRecords.length} official`),
    el("span", {}, `${informalRecords.length} employee-reported`),
  ];

  if (isStrongSignal) {
    headerMetaChildren.push(
      el("span", { className: "badge badge-strong-signal" }, "Strong signal")
    );
  }

  const summaryBox = themeMeta && themeMeta.summary
    ? el("section", { className: "evidence-summary-box", "aria-label": "Theme summary" }, [
        buildCitedSummary(themeMeta.summary, validIds, highlightRecord),
        el("p", { className: "theme-advisory-caption" }, "Advisory, needs human review."),
      ])
    : null;

  container.appendChild(
    el("div", { className: "insights-page evidence-page" }, [
      el("a", { className: "evidence-back-link", href: "#/themes" }, "← Back to themes"),
      el("div", { className: "page-header" }, [
        el("div", {}, [
          el("h1", { className: "page-title" }, themeName(themeId)),
          el("div", { className: "evidence-header-meta" }, headerMetaChildren),
        ]),
      ]),
      el(
        "p",
        { className: "page-subtitle" },
        `${independentReporters} ${plural(independentReporters, "employee")} reported this independently`
      ),
      summaryBox,
      el("div", { className: "evidence-columns" }, [
        officialCol.section,
        informalCol.section,
      ]),
    ])
  );
}
