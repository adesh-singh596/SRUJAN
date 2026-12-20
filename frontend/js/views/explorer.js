/*
 * Records explorer (#/records).
 * Supports URL-persisted filters, 25-row pagination, expandable text cells, and a detail drawer.
 */

import { NetworkError, getFeedback } from "../api.js";
import {
  THEME_IDS,
  categoryBadge,
  clear,
  confidenceText,
  createLoadingSkeleton,
  createStateBox,
  el,
  formatDate,
  getFriendlyErrorMessage,
  sentimentBadge,
  themeBadge,
  themeName,
  trustBadge,
} from "../ui.js";

const PAGE_SIZE = 25;
const FILTER_KEYS = [
  "source",
  "category",
  "sentiment",
  "theme",
  "trust_level",
  "date_from",
  "date_to",
];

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

const SENTIMENT_OPTIONS = [
  { value: "", label: "All sentiments" },
  { value: "positive", label: "Positive" },
  { value: "neutral", label: "Neutral" },
  { value: "negative", label: "Negative" },
  { value: "uncertain", label: "Uncertain" },
];

const TRUST_OPTIONS = [
  { value: "", label: "All trust levels" },
  { value: "official", label: "Official" },
  { value: "employee_reported", label: "Employee-reported (unverified)" },
];

// View-local state (remembered sources list + stale request guard + active drawer cleanup).
const explorerState = {
  seenSources: new Set(),
  requestSeq: 0,
  closeDrawer: null,
};

function readStateFromQuery(query) {
  const params = query instanceof URLSearchParams ? query : new URLSearchParams();
  const filters = {};
  for (const key of FILTER_KEYS) {
    filters[key] = (params.get(key) || "").trim();
  }
  const rawPage = Number.parseInt(params.get("page") || "1", 10);
  const page = Number.isFinite(rawPage) && rawPage > 0 ? rawPage : 1;
  return { filters, page };
}

function buildRecordsHash(filters, page) {
  const params = new URLSearchParams();
  for (const key of FILTER_KEYS) {
    const val = (filters[key] || "").trim();
    if (val) {
      params.set(key, val);
    }
  }
  if (page > 1) {
    params.set("page", String(page));
  }
  const qs = params.toString();
  return `#/records${qs ? `?${qs}` : ""}`;
}

function navigateWithState(filters, page) {
  const nextHash = buildRecordsHash(filters, page);
  if (window.location.hash !== nextHash) {
    window.location.hash = nextHash;
  }
}

function hasActiveFilters(filters) {
  return FILTER_KEYS.some((key) => Boolean(filters[key]));
}

function buildSelect(id, name, options, currentValue, onChange) {
  const select = el(
    "select",
    {
      id,
      name,
      className: "select",
      onChange: (event) => onChange(event.target.value),
    },
    options.map((opt) =>
      el(
        "option",
        { value: opt.value, selected: opt.value === currentValue },
        opt.label
      )
    )
  );
  select.value = currentValue;
  return select;
}

function buildFilterBar(filters) {
  const sourceSet = new Set(explorerState.seenSources);
  if (filters.source) {
    sourceSet.add(filters.source);
  }
  const sourceOptions = [
    { value: "", label: "All sources" },
    ...Array.from(sourceSet)
      .sort((a, b) => a.localeCompare(b))
      .map((src) => ({ value: src, label: src })),
  ];

  const themeOptions = [
    { value: "", label: "All themes" },
    ...THEME_IDS.map((id) => ({ value: id, label: themeName(id) })),
    { value: "uncertain", label: themeName("uncertain") },
  ];

  const updateFilter = (key, value) => {
    const nextFilters = { ...filters, [key]: value.trim() };
    navigateWithState(nextFilters, 1);
  };

  const clearAll = () => {
    navigateWithState(
      Object.fromEntries(FILTER_KEYS.map((key) => [key, ""])),
      1
    );
  };

  const activeCount = FILTER_KEYS.filter((k) => Boolean(filters[k])).length;

  return el("section", { className: "filter-bar", "aria-label": "Filter records" }, [
    el("div", { className: "filter-grid" }, [
      el("div", { className: "field" }, [
        el("label", { className: "label", htmlFor: "filter-source" }, "Source"),
        buildSelect("filter-source", "source", sourceOptions, filters.source, (v) =>
          updateFilter("source", v)
        ),
      ]),
      el("div", { className: "field" }, [
        el("label", { className: "label", htmlFor: "filter-category" }, "Category"),
        buildSelect("filter-category", "category", CATEGORY_OPTIONS, filters.category, (v) =>
          updateFilter("category", v)
        ),
      ]),
      el("div", { className: "field" }, [
        el("label", { className: "label", htmlFor: "filter-sentiment" }, "Sentiment"),
        buildSelect("filter-sentiment", "sentiment", SENTIMENT_OPTIONS, filters.sentiment, (v) =>
          updateFilter("sentiment", v)
        ),
      ]),
      el("div", { className: "field" }, [
        el("label", { className: "label", htmlFor: "filter-theme" }, "Theme"),
        buildSelect("filter-theme", "theme", themeOptions, filters.theme, (v) =>
          updateFilter("theme", v)
        ),
      ]),
      el("div", { className: "field" }, [
        el("label", { className: "label", htmlFor: "filter-trust" }, "Trust level"),
        buildSelect("filter-trust", "trust_level", TRUST_OPTIONS, filters.trust_level, (v) =>
          updateFilter("trust_level", v)
        ),
      ]),
      el("div", { className: "field" }, [
        el("label", { className: "label", htmlFor: "filter-date-from" }, "Date from"),
        el("input", {
          id: "filter-date-from",
          name: "date_from",
          type: "date",
          className: "input",
          value: filters.date_from,
          onChange: (event) => updateFilter("date_from", event.target.value),
        }),
      ]),
      el("div", { className: "field" }, [
        el("label", { className: "label", htmlFor: "filter-date-to" }, "Date to"),
        el("input", {
          id: "filter-date-to",
          name: "date_to",
          type: "date",
          className: "input",
          value: filters.date_to,
          onChange: (event) => updateFilter("date_to", event.target.value),
        }),
      ]),
    ]),
    el("div", { className: "filter-actions" }, [
      el(
        "span",
        { className: "field-hint" },
        activeCount === 0
          ? "Showing all records. Select any row to inspect full details."
          : `${activeCount} filter${activeCount === 1 ? "" : "s"} active.`
      ),
      el(
        "button",
        {
          type: "button",
          className: "btn btn-secondary btn-sm",
          disabled: activeCount === 0,
          onClick: clearAll,
        },
        "Clear filters"
      ),
    ]),
  ]);
}

function renderLoadingSkeleton(resultsSlot) {
  clear(resultsSlot);
  resultsSlot.appendChild(
    createLoadingSkeleton({
      label: "Loading feedback records",
      lines: 6,
      showHeader: true,
    })
  );
}

function renderEmptyState(resultsSlot, filters, onClear) {
  clear(resultsSlot);
  const filtered = hasActiveFilters(filters);

  resultsSlot.appendChild(
    createStateBox({
      kind: "empty",
      title: filtered ? "No records match these filters" : "No feedback records yet",
      message: filtered
        ? "Nothing in the database matched every active filter."
        : "There are no imported or employee-reported records to display right now.",
      nextStep: filtered
        ? "Widen your date range or clear filters to see more feedback."
        : "Add an informal note, import a CSV file, or select Reset demo data in the header.",
      actions: filtered
        ? [
            el(
              "button",
              { type: "button", className: "btn btn-primary", onClick: onClear },
              "Clear filters"
            ),
          ]
        : [
            el("a", { className: "btn btn-primary", href: "#/capture" }, "Add a note"),
            el("a", { className: "btn btn-secondary", href: "#/import" }, "Import a CSV"),
          ],
    })
  );
}

function renderErrorState(resultsSlot, err, filters, onRetry, onClear) {
  clear(resultsSlot);
  const isBadDateOrFilter = err && err.status === 400 && hasActiveFilters(filters);

  resultsSlot.appendChild(
    createStateBox({
      kind: "error",
      title: "Could not load records",
      message: getFriendlyErrorMessage(err, "The data service returned an error while loading records."),
      nextStep: isBadDateOrFilter
        ? "Check that dates use YYYY-MM-DD format, or clear your filters and retry."
        : "Select Retry to request the records again.",
      actions: [
        el(
          "button",
          { type: "button", className: "btn btn-primary", onClick: onRetry },
          "Retry"
        ),
        isBadDateOrFilter
          ? el(
              "button",
              { type: "button", className: "btn btn-secondary", onClick: onClear },
              "Clear filters"
            )
          : null,
      ],
    })
  );
}

function openRecordDrawer(record, triggerRow) {
  if (explorerState.closeDrawer) {
    explorerState.closeDrawer();
  }

  if (triggerRow) {
    triggerRow.classList.add("is-selected");
  }

  const isInformal = record.trust_level === "employee_reported";
  const closeBtn = el(
    "button",
    {
      type: "button",
      className: "btn btn-secondary btn-sm",
      "aria-label": "Close record details",
    },
    "Close"
  );

  const detailPairs = [
    ["Record ID", el("span", { className: "mono-value" }, String(record.feedback_id))],
    ["Trust origin", trustBadge(record.trust_level)],
    ["Source", record.source || "—"],
    ["Source record ID", record.source_record_id || "—"],
    ["Reporter", record.reporter_id || "—"],
    [
      "Created",
      el("span", {}, [
        formatDate(record.created_at),
        " ",
        el("span", { className: "mono-value field-hint" }, `(${record.created_at})`),
      ]),
    ],
    ["Product area", record.product_area || "—"],
    ["Customer", record.customer || "—"],
    ["Category", categoryBadge(record.category)],
    ["Sentiment", sentimentBadge(record.sentiment)],
    [
      "Confidence",
      el(
        "span",
        {
          className: `confidence-text ${Number(record.confidence) < 0.4 ? "confidence-low" : ""}`,
        },
        confidenceText(record.confidence)
      ),
    ],
    ["Theme", themeBadge(record.theme)],
    ["Analysis version", el("span", { className: "mono-value" }, record.analysis_version || "—")],
    ["Dedupe key", el("span", { className: "mono-value" }, record.dedupe_key || "—")],
  ];

  const dlItems = [];
  for (const [term, valueNode] of detailPairs) {
    dlItems.push(el("dt", {}, term));
    dlItems.push(el("dd", {}, valueNode));
  }

  const themeLink = el(
    "a",
    {
      className: "btn btn-primary btn-sm",
      href: `#/themes/${encodeURIComponent(record.theme)}`,
      onClick: () => close(false),
    },
    `Open theme: ${themeName(record.theme)}`
  );

  const drawer = el(
    "aside",
    {
      className: "drawer",
      role: "dialog",
      "aria-modal": "true",
      "aria-labelledby": "record-drawer-title",
    },
    [
      el("div", { className: "drawer-header" }, [
        el("h2", { id: "record-drawer-title", className: "action-heading" }, `Record #${record.feedback_id}`),
        closeBtn,
      ]),
      el("div", { className: "drawer-body" }, [
        el(
          "div",
          {
            className: `record-full-text ${isInformal ? "record-informal" : "record-official"}`,
          },
          record.text
        ),
        el("dl", { className: "record-detail-list" }, dlItems),
        el("div", { className: "drawer-footer-actions" }, [themeLink]),
      ]),
    ]
  );

  const backdrop = el(
    "div",
    {
      className: "drawer-backdrop",
      onClick: (event) => {
        if (event.target === backdrop) {
          close();
        }
      },
    },
    drawer
  );

  const onKeyDown = (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      close();
    } else if (event.key === "Tab") {
      // Keep keyboard focus inside the open detail drawer.
      if (event.shiftKey && document.activeElement === closeBtn) {
        event.preventDefault();
        themeLink.focus();
      } else if (!event.shiftKey && document.activeElement === themeLink) {
        event.preventDefault();
        closeBtn.focus();
      }
    }
  };

  const onHashChange = () => close(false);

  function close(restoreFocus = true) {
    document.removeEventListener("keydown", onKeyDown);
    window.removeEventListener("hashchange", onHashChange);
    if (backdrop.isConnected) {
      backdrop.remove();
    }
    if (triggerRow) {
      triggerRow.classList.remove("is-selected");
      if (restoreFocus && triggerRow.isConnected) {
        triggerRow.focus();
      }
    }
    if (explorerState.closeDrawer === close) {
      explorerState.closeDrawer = null;
    }
  }

  closeBtn.addEventListener("click", () => close(true));
  document.addEventListener("keydown", onKeyDown);
  window.addEventListener("hashchange", onHashChange);
  explorerState.closeDrawer = () => close(false);

  document.body.appendChild(backdrop);
  closeBtn.focus();
}

function buildRecordRow(record) {
  const isInformal = record.trust_level === "employee_reported";
  const textValue = String(record.text || "");
  const isLong = textValue.length > 90 || textValue.includes("\n");
  const textEl = el("div", { className: "text-clamp-2" }, textValue);

  let expandBtn = null;
  if (isLong) {
    expandBtn = el(
      "button",
      {
        type: "button",
        className: "expand-toggle",
        "aria-expanded": "false",
        onClick: (event) => {
          event.stopPropagation();
          const expanded = textEl.classList.toggle("is-expanded");
          expandBtn.setAttribute("aria-expanded", String(expanded));
          expandBtn.textContent = expanded ? "Collapse" : "Expand";
        },
      },
      "Expand"
    );
  }

  const confValue = Number(record.confidence);
  const confSpan = el(
    "span",
    { className: `confidence-text ${Number.isFinite(confValue) && confValue < 0.4 ? "confidence-low" : ""}` },
    confidenceText(record.confidence)
  );

  const row = el(
    "tr",
    {
      className: `is-interactive ${isInformal ? "row-informal" : "row-official"}`,
      tabIndex: 0,
      "aria-label": `Open record ${record.feedback_id}`,
      onClick: () => openRecordDrawer(record, row),
      onKeyDown: (event) => {
        if (event.target !== row) return;
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          openRecordDrawer(record, row);
        }
      },
    },
    [
      el("td", {}, formatDate(record.created_at)),
      el("td", {}, record.source || "—"),
      el("td", {}, trustBadge(record.trust_level)),
      el("td", { className: "row-text-cell" }, [textEl, expandBtn]),
      el("td", {}, categoryBadge(record.category)),
      el("td", {}, sentimentBadge(record.sentiment)),
      el("td", {}, themeBadge(record.theme)),
      el("td", {}, confSpan),
    ]
  );

  return row;
}

function buildPaginationBar(total, page, filters) {
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const start = (page - 1) * PAGE_SIZE + 1;
  const end = Math.min(total, page * PAGE_SIZE);

  return el("nav", { className: "pagination-bar", "aria-label": "Records pagination" }, [
    el("span", { role: "status", "aria-live": "polite" }, `Showing ${start} to ${end} of ${total}`),
    el("div", { className: "pagination-controls" }, [
      el(
        "button",
        {
          type: "button",
          className: "btn btn-secondary btn-sm",
          disabled: page <= 1,
          onClick: () => navigateWithState(filters, page - 1),
        },
        "Previous"
      ),
      el("span", { className: "pagination-page" }, `Page ${page} of ${totalPages}`),
      el(
        "button",
        {
          type: "button",
          className: "btn btn-secondary btn-sm",
          disabled: page >= totalPages,
          onClick: () => navigateWithState(filters, page + 1),
        },
        "Next"
      ),
    ]),
  ]);
}

function renderTableAndPagination(resultsSlot, data, page, filters) {
  clear(resultsSlot);

  const table = el("div", { className: "table-wrap" }, [
    el("table", { className: "data-table" }, [
      el("thead", {}, [
        el("tr", {}, [
          el("th", { scope: "col" }, "Date"),
          el("th", { scope: "col" }, "Source"),
          el("th", { scope: "col" }, "Trust"),
          el("th", { scope: "col" }, "Text"),
          el("th", { scope: "col" }, "Category"),
          el("th", { scope: "col" }, "Sentiment"),
          el("th", { scope: "col" }, "Theme"),
          el("th", { scope: "col" }, "Confidence"),
        ]),
      ]),
      el("tbody", {}, data.items.map(buildRecordRow)),
    ]),
  ]);

  resultsSlot.appendChild(table);
  resultsSlot.appendChild(buildPaginationBar(data.total, page, filters));
}

export async function render(container, params = {}) {
  if (explorerState.closeDrawer) {
    explorerState.closeDrawer();
  }

  const { filters, page } = readStateFromQuery(params.query);
  const requestId = ++explorerState.requestSeq;

  clear(container);

  const header = el("div", { className: "page-header" }, [
    el("h1", { className: "page-title" }, "Records"),
    el("p", { className: "page-subtitle" }, "Every imported and informal feedback record."),
  ]);

  const filterSlot = el("div", {});
  const resultsSlot = el("div", {});

  filterSlot.appendChild(buildFilterBar(filters));
  renderLoadingSkeleton(resultsSlot);
  container.appendChild(el("div", {}, [header, filterSlot, resultsSlot]));

  const loadRecords = async () => {
    const offset = (page - 1) * PAGE_SIZE;
    const response = await getFeedback({
      ...filters,
      limit: PAGE_SIZE,
      offset,
    });

    if (requestId !== explorerState.requestSeq) {
      return;
    }

    const data = response && typeof response === "object" ? response : {};
    const items = Array.isArray(data.items) ? data.items : [];
    const total = Number(data.total) || 0;

    let discoveredNewSource = false;
    for (const item of items) {
      if (item && item.source && !explorerState.seenSources.has(item.source)) {
        explorerState.seenSources.add(item.source);
        discoveredNewSource = true;
      }
    }
    if (discoveredNewSource) {
      clear(filterSlot);
      filterSlot.appendChild(buildFilterBar(filters));
    }

    if (total === 0 || items.length === 0) {
      // If user requested a page past the end after filtering, jump back to page 1.
      if (total > 0 && page > 1) {
        navigateWithState(filters, 1);
        return;
      }
      renderEmptyState(resultsSlot, filters, () =>
        navigateWithState(Object.fromEntries(FILTER_KEYS.map((k) => [k, ""])), 1)
      );
      return;
    }

    renderTableAndPagination(resultsSlot, { total, items }, page, filters);
  };

  try {
    await loadRecords();
  } catch (err) {
    if (requestId !== explorerState.requestSeq) {
      return;
    }
    if (err instanceof NetworkError) {
      throw err;
    }
    renderErrorState(
      resultsSlot,
      err,
      filters,
      () => render(container, params),
      () => navigateWithState(Object.fromEntries(FILTER_KEYS.map((k) => [k, ""])), 1)
    );
  }
}
