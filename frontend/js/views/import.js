/*
 * CSV import screen (route #/import).
 * Lets visitors upload a .csv file, validates file type before sending,
 * calls api.importCsv(), and displays the full row-level import report.
 */

import { ApiError, NetworkError, importCsv } from "../api.js";
import { API_BASE_URL } from "../config.js";
import {
  clear,
  createLoadingSkeleton,
  createStateBox,
  el,
  getFriendlyErrorMessage,
  showToast,
} from "../ui.js";

const MAX_FILE_BYTES = 5 * 1024 * 1024; // Matches backend 5 MB limit.
const SCROLL_ERROR_THRESHOLD = 50; // Scroll table when more than 50 failed rows exist.

const OPTIONAL_COLUMNS = [
  "created_at",
  "source",
  "customer",
  "product_area",
  "source_record_id",
];

/**
 * Render the CSV import screen into the given container element.
 */
export function render(container) {
  clear(container);

  // Local view state kept inside render() so navigating away starts fresh.
  const state = {
    file: null,
    fileError: "",
    uploading: false,
    progressText: "",
    result: null,
    apiError: null,
    isDragOver: false,
  };

  const root = el("section", { className: "import-view", "aria-labelledby": "import-heading" });
  const topSlot = el("div", {});
  const liveSlot = el("div", {
    id: "import-live-region",
    "aria-live": "polite",
    "aria-atomic": "false",
  });
  root.appendChild(buildHeader());
  root.appendChild(topSlot);
  root.appendChild(buildHintBox());
  root.appendChild(liveSlot);
  container.appendChild(root);

  function rerender(focusTargetId = null) {
    clear(topSlot);
    topSlot.appendChild(buildUploadPanel(state, handlers));

    clear(liveSlot);
    if (state.uploading) {
      liveSlot.appendChild(
        createLoadingSkeleton({
          label: "Importing CSV file and checking rows",
          lines: 4,
          showHeader: true,
          className: "import-result-space",
        })
      );
    } else if (state.apiError) {
      liveSlot.appendChild(buildApiErrorBox(state, handlers));
    } else if (state.result) {
      liveSlot.appendChild(buildReportSection(state.result, handlers));
    } else {
      liveSlot.appendChild(buildEmptyReportNote());
    }

    if (focusTargetId) {
      const target = root.querySelector(`#${focusTargetId}`);
      if (target && typeof target.focus === "function") {
        target.focus();
      }
    }
  }

  const handlers = {
    onFileChosen(fileList) {
      if (state.uploading) return;
      const picked = fileList && fileList.length > 0 ? fileList[0] : null;
      if (!picked) return;

      const validationMessage = validateFile(picked);
      if (validationMessage) {
        state.file = null;
        state.fileError = validationMessage;
        state.result = null;
        state.apiError = null;
        rerender("import-file-trigger");
        return;
      }

      state.file = picked;
      state.fileError = "";
      state.result = null;
      state.apiError = null;
      rerender("import-submit-btn");
    },

    onClearFile() {
      if (state.uploading) return;
      state.file = null;
      state.fileError = "";
      state.apiError = null;
      rerender("import-file-trigger");
    },

    onDragState(active) {
      if (state.isDragOver === active) return;
      state.isDragOver = active;
      const zone = root.querySelector("#import-drop-zone");
      if (zone) {
        zone.classList.toggle("is-dragover", active);
      }
    },

    async onSubmit() {
      if (!state.file || state.uploading) return;

      state.uploading = true;
      state.fileError = "";
      state.apiError = null;
      state.result = null;
      state.progressText = `Uploading and checking "${state.file.name}"...`;
      rerender();

      try {
        const response = await importCsv(state.file);
        state.result = normalizeImportResult(response);
        state.uploading = false;
        state.progressText = "";

        if (state.result.saved > 0) {
          showToast(
            `Imported ${state.result.saved} new ${pluralize(state.result.saved, "record", "records")}.`,
            "success"
          );
        } else if (state.result.duplicates > 0) {
          showToast("No new records added. All valid rows were already imported.", "info");
        } else {
          showToast("Import finished with no records saved.", "error");
        }

        rerender("import-report-heading");
      } catch (err) {
        state.uploading = false;
        state.progressText = "";
        state.apiError = err;
        if (err instanceof NetworkError) {
          // Let the app shell show the persistent offline banner and start recovering.
          window.dispatchEvent(new CustomEvent("srujan:network-error", { detail: err }));
        }
        rerender("import-error-heading");
      }
    },

    onResetForAnother() {
      state.file = null;
      state.fileError = "";
      state.uploading = false;
      state.progressText = "";
      state.result = null;
      state.apiError = null;
      state.isDragOver = false;
      rerender("import-file-trigger");
    },
  };

  rerender();
}

/**
 * Page heading and single-line description.
 */
function buildHeader() {
  return el("header", { className: "page-header" }, [
    el("div", {}, [
      el("h1", { id: "import-heading", className: "page-title" }, "Import CSV feedback"),
      el(
        "p",
        { className: "page-subtitle" },
        "Upload a spreadsheet of customer feedback. Duplicates are skipped and every failed row is listed."
      ),
    ]),
  ]);
}

/**
 * Drop zone, hidden file input, selected file summary, and import submit button.
 */
function buildUploadPanel(state, handlers) {
  const fileInput = el("input", {
    id: "import-file-input",
    className: "sr-only",
    type: "file",
    accept: ".csv,text/csv",
    "aria-label": "Choose a CSV file",
    "aria-describedby": "import-dropzone-help",
    disabled: state.uploading,
    onChange: (event) => {
      handlers.onFileChosen(event.target.files);
      // Clear value so picking the same file again still triggers onChange.
      event.target.value = "";
    },
  });

  const dropZoneClass = [
    "import-dropzone",
    state.isDragOver ? "is-dragover" : "",
    state.fileError ? "has-error" : "",
    state.uploading ? "is-disabled" : "",
  ]
    .filter(Boolean)
    .join(" ");

  const triggerLabel = el(
    "label",
    {
      id: "import-file-trigger",
      className: "btn btn-secondary",
      htmlFor: "import-file-input",
      tabIndex: state.uploading ? -1 : 0,
      role: "button",
      "aria-disabled": state.uploading ? "true" : null,
      onKeyDown: (event) => {
        if ((event.key === "Enter" || event.key === " ") && !state.uploading) {
          event.preventDefault();
          fileInput.click();
        }
      },
    },
    state.file ? "Choose a different file" : "Choose a CSV file"
  );

  const dropZone = el(
    "div",
    {
      id: "import-drop-zone",
      className: dropZoneClass,
      onDragEnter: (event) => {
        event.preventDefault();
        if (!state.uploading) handlers.onDragState(true);
      },
      onDragOver: (event) => {
        event.preventDefault();
        if (!state.uploading) handlers.onDragState(true);
      },
      onDragLeave: (event) => {
        event.preventDefault();
        if (!event.currentTarget.contains(event.relatedTarget)) {
          handlers.onDragState(false);
        }
      },
      onDrop: (event) => {
        event.preventDefault();
        handlers.onDragState(false);
        if (!state.uploading && event.dataTransfer && event.dataTransfer.files) {
          handlers.onFileChosen(event.dataTransfer.files);
        }
      },
      onClick: (event) => {
        if (state.uploading) return;
        // Let the native label/input handle clicks directly so the chooser opens once.
        if (event.target.closest("label, button, input")) return;
        fileInput.click();
      },
    },
    [
      fileInput,
      el("p", { className: "import-dropzone-title" }, "Drag and drop a .csv file here"),
      el("p", { id: "import-dropzone-help", className: "field-hint import-dropzone-sub" }, "or select one from your computer (UTF-8, up to 5 MB)."),
      triggerLabel,
    ]
  );

  const children = [dropZone];

  if (state.fileError) {
    children.push(
      el("p", { className: "import-inline-error", role: "alert" }, `File rejected: ${state.fileError}`)
    );
  }

  if (state.file) {
    children.push(
      el("div", { className: "import-file-summary", role: "status" }, [
        el("div", { className: "import-file-info" }, [
          el("span", { className: "import-file-name" }, state.file.name),
          el("span", { className: "import-file-size" }, formatFileSize(state.file.size)),
        ]),
        el(
          "button",
          {
            type: "button",
            className: "btn btn-ghost btn-sm",
            disabled: state.uploading,
            onClick: handlers.onClearFile,
          },
          "Remove file"
        ),
      ])
    );
  }

  const actions = el("div", { className: "import-actions" }, [
    el(
      "button",
      {
        id: "import-submit-btn",
        type: "button",
        className: "btn btn-primary",
        disabled: !state.file || state.uploading,
        onClick: handlers.onSubmit,
      },
      state.uploading ? "Importing..." : "Import file"
    ),
    state.uploading
      ? el("span", { className: "import-progress", role: "status", "aria-live": "polite" }, state.progressText)
      : el("span", { className: "field-hint" }, "Records are checked for duplicates before saving."),
  ]);

  children.push(actions);

  return el("div", { className: "panel import-panel" }, children);
}

/**
 * Concise format hint listing required and optional CSV columns.
 */
function buildHintBox() {
  const optionalChips = OPTIONAL_COLUMNS.map((col) =>
    el("code", { className: "import-column-tag" }, col)
  );

  return el("aside", { className: "import-hint-box", "aria-label": "What this file needs" }, [
    el("h2", { className: "import-hint-title" }, "What this file needs"),
    el("p", { className: "import-hint-line" }, [
      "Required column: ",
      el("code", { className: "import-column-tag import-column-required" }, "text"),
    ]),
    el("p", { className: "import-hint-line" }, ["Optional columns: ", optionalChips]),
    el(
      "p",
      { className: "field-hint import-hint-meta" },
      "Files must be .csv, UTF-8 encoded, up to 5 MB and 5,000 rows. Blank text or unrecognised dates are reported in the failed rows table."
    ),
  ]);
}

/**
 * Calm guidance shown before any file has been imported.
 */
function buildEmptyReportNote() {
  return createStateBox({
    kind: "empty",
    title: "No import report yet",
    message: "Saved counts, duplicates, and row errors will appear here after you upload a file.",
    nextStep: "Choose a .csv file above and select Import file.",
    className: "import-result-space",
  });
}

/**
 * Render API or network error details clearly with recovery guidance.
 */
function buildApiErrorBox(state, handlers) {
  const err = state.apiError;
  const isNetwork = err instanceof NetworkError;
  const isApi = err instanceof ApiError;

  let title = "Could not import this file";
  const message = getFriendlyErrorMessage(err, "An unexpected error occurred while importing.");
  let nextStep = "Check the file format and try again.";
  let details = [];
  let metaText = "";

  if (isNetwork) {
    title = "Cannot reach the data service";
    nextStep = "Make sure the backend server is running and allows requests from this page, then try again.";
    metaText = `Address tried: ${err.url || `${API_BASE_URL}/import/csv`}`;
  } else if (isApi) {
    title = `Import failed (HTTP ${err.status})`;
    nextStep = "Fix the reported issue or choose a different .csv file and retry.";
    details = Array.isArray(err.details) ? err.details.map(formatErrorDetail) : [];
  }

  return createStateBox({
    kind: "error",
    headingId: "import-error-heading",
    title,
    message,
    nextStep,
    meta: metaText,
    details,
    className: "import-result-space",
    actions: [
      state.file
        ? el(
            "button",
            { type: "button", className: "btn btn-primary", onClick: handlers.onSubmit },
            "Try again"
          )
        : null,
      el(
        "button",
        {
          type: "button",
          className: "btn btn-secondary",
          onClick: handlers.onResetForAnother,
        },
        "Choose another file"
      ),
    ],
  });
}

/**
 * Render the four-figure import report, plain-language summary,
 * full failed-rows table (never truncated), and post-import buttons.
 */
function buildReportSection(report, handlers) {
  const summaryLine = buildSummarySentence(report);
  const allDuplicates = report.total > 0 && report.saved === 0 && report.duplicates > 0;

  const statsStrip = el("div", { className: "import-stats-strip", role: "region", "aria-label": "Import counts" }, [
    buildStatCell("Total", report.total, "total", "Rows read"),
    buildStatCell("Saved", report.saved, "saved", "New records"),
    buildStatCell("Duplicates", report.duplicates, "duplicates", "Already existed"),
    buildStatCell("Failed", report.failed, "failed", "Not imported"),
  ]);

  const children = [
    el("h2", { id: "import-report-heading", className: "import-section-title", tabIndex: -1 }, "Import report"),
    statsStrip,
    el(
      "p",
      {
        className: `import-summary-line${allDuplicates ? " is-duplicate-notice" : ""}`,
        role: "status",
      },
      summaryLine
    ),
  ];

  if (report.failed > 0 || report.errors.length > 0) {
    children.push(buildErrorsSection(report.failed, report.errors));
  }

  children.push(
    el("div", { className: "import-post-actions" }, [
      el("a", { className: "btn btn-primary", href: "#/records" }, "See records"),
      el(
        "button",
        {
          type: "button",
          className: "btn btn-secondary",
          onClick: handlers.onResetForAnother,
        },
        "Import another file"
      ),
    ])
  );

  return el("section", { className: "panel import-result-space", "aria-labelledby": "import-report-heading" }, children);
}

function buildStatCell(label, value, kind, caption) {
  return el("div", { className: `import-stat import-stat-${kind}` }, [
    el("span", { className: "import-stat-label" }, label),
    el("span", { className: "import-stat-value" }, String(value)),
    el("span", { className: "import-stat-caption" }, caption),
  ]);
}

/**
 * Full error table showing every failed row (scrollable if > 50 rows, never hidden).
 */
function buildErrorsSection(failedCount, errors) {
  const displayCount = Math.max(failedCount, errors.length);
  const needsScroll = errors.length > SCROLL_ERROR_THRESHOLD;

  const heading = el("div", { className: "import-errors-header" }, [
    el(
      "h3",
      { className: "import-errors-title" },
      `Failed rows (${displayCount})`
    ),
    needsScroll
      ? el(
          "span",
          { className: "field-hint" },
          `Showing all ${errors.length} failed rows. Scroll inside the table to read every row.`
        )
      : el(
          "span",
          { className: "field-hint" },
          "Every failed row is listed below."
        ),
  ]);

  if (errors.length === 0) {
    return el("div", { className: "import-errors-section" }, [
      heading,
      el(
        "p",
        { className: "field-hint" },
        `${failedCount} ${pluralize(failedCount, "row", "rows")} failed, but the API did not return row details.`
      ),
    ]);
  }

  const rows = errors.map((entry) =>
    el("tr", {}, [
      el("td", { className: "mono-value import-error-row-num" }, String(entry.row ?? "—")),
      el("td", {}, String(entry.reason || "Unknown error")),
    ])
  );

  const table = el("table", { className: "data-table" }, [
    el("thead", {}, [
      el("tr", {}, [
        el("th", { scope: "col" }, "Row"),
        el("th", { scope: "col" }, "Reason"),
      ]),
    ]),
    el("tbody", {}, rows),
  ]);

  const wrapClass = needsScroll ? "table-wrap import-errors-scroll" : "table-wrap";

  return el("div", { className: "import-errors-section" }, [
    heading,
    el("div", { className: wrapClass, tabIndex: needsScroll ? 0 : null, "aria-label": "Failed rows table" }, [table]),
  ]);
}

/**
 * Validate file extension, empty size, and 5 MB limit before calling the API.
 */
function validateFile(file) {
  const name = String(file.name || "").trim();
  if (!name.toLowerCase().endsWith(".csv")) {
    return `"${name || "Selected file"}" is not a .csv file. Choose a file ending in .csv and try again.`;
  }
  if (file.size === 0) {
    return `"${name}" is empty (0 bytes). Choose a CSV file that contains a header and feedback rows.`;
  }
  if (file.size > MAX_FILE_BYTES) {
    return `"${name}" is ${formatFileSize(file.size)}, which exceeds the 5 MB limit. Split the file into smaller parts and try again.`;
  }
  return "";
}

/**
 * Ensure the API response always has safe numeric counts and an errors array.
 */
function normalizeImportResult(raw) {
  const data = raw && typeof raw === "object" ? raw : {};
  return {
    total: toNonNegativeInt(data.total),
    saved: toNonNegativeInt(data.saved),
    duplicates: toNonNegativeInt(data.duplicates),
    failed: toNonNegativeInt(data.failed),
    errors: Array.isArray(data.errors) ? data.errors : [],
  };
}

function toNonNegativeInt(value) {
  const num = Number(value);
  return Number.isFinite(num) && num >= 0 ? Math.trunc(num) : 0;
}

/**
 * Build the plain-language summary sentence below the four report figures.
 */
function buildSummarySentence({ total, saved, duplicates, failed }) {
  if (total === 0) {
    return "0 rows read. The file contained headers only and no feedback rows.";
  }

  // Re-upload demo moment: nothing new was saved because valid rows already existed.
  if (saved === 0 && duplicates > 0) {
    if (failed === 0) {
      return "Nothing new was added. This file was already imported.";
    }
    return `Nothing new was added. This file was already imported. ${failed} ${pluralize(failed, "row", "rows")} could not be imported.`;
  }

  const rowWord = pluralize(total, "row", "rows");
  return `${total} ${rowWord} read. ${saved} saved, ${duplicates} already existed, ${failed} could not be imported.`;
}

function formatErrorDetail(detail) {
  if (typeof detail === "string") {
    return detail;
  }
  if (detail && typeof detail === "object") {
    const field = detail.field ? `${detail.field}: ` : "";
    const msg = detail.message || detail.reason || JSON.stringify(detail);
    return `${field}${msg}`;
  }
  return String(detail);
}

function formatFileSize(bytes) {
  const size = Number(bytes) || 0;
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(2)} MB`;
}

function pluralize(count, singular, plural) {
  return count === 1 ? singular : plural;
}
