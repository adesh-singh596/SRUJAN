/*
 * Themes overview view (#/themes).
 * When params.theme is provided (route #/themes/<theme_id>), delegates to evidence.js.
 */

import { getThemes } from "../api.js";
import {
  clear,
  createLoadingSkeleton,
  createStateBox,
  el,
  getFriendlyErrorMessage,
  themeName,
} from "../ui.js";
import { render as renderEvidence } from "./evidence.js";

const SVG_NS = "http://www.w3.org/2000/svg";

function plural(count, singular, pluralWord = `${singular}s`) {
  return count === 1 ? singular : pluralWord;
}

function summarizeTrend(trend) {
  if (!Array.isArray(trend) || trend.length < 2) {
    return null;
  }
  const counts = trend.map((pt) => Number(pt && pt.count) || 0);
  const total = counts.reduce((sum, v) => sum + v, 0);
  if (total === 0) {
    return null;
  }

  const mid = Math.floor(counts.length / 2);
  const firstHalf = counts.slice(0, mid).reduce((sum, v) => sum + v, 0);
  const secondHalf = counts.slice(mid).reduce((sum, v) => sum + v, 0);
  const diff = secondHalf - firstHalf;

  if (diff > 0) return `Up ${diff} over 4 weeks`;
  if (diff < 0) return `Down ${Math.abs(diff)} over 4 weeks`;
  return "Steady over 4 weeks";
}

function buildTrendSparkline(trend, label) {
  const counts = trend.map((pt) => Number(pt && pt.count) || 0);
  const width = 144;
  const height = 36;
  const pad = 4;
  const maxVal = Math.max(1, ...counts);
  const stepX = counts.length > 1 ? (width - pad * 2) / (counts.length - 1) : 0;

  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("class", "theme-trend-svg");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", label);

  const titleEl = document.createElementNS(SVG_NS, "title");
  titleEl.textContent = label;
  svg.appendChild(titleEl);

  const points = counts.map((val, idx) => {
    const x = pad + idx * stepX;
    const y = height - pad - (val / maxVal) * (height - pad * 2);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });

  const polyline = document.createElementNS(SVG_NS, "polyline");
  polyline.setAttribute("class", "theme-trend-line");
  polyline.setAttribute("points", points.join(" "));
  svg.appendChild(polyline);

  const lastIdx = counts.length - 1;
  const lastX = pad + lastIdx * stepX;
  const lastY = height - pad - (counts[lastIdx] / maxVal) * (height - pad * 2);
  const dot = document.createElementNS(SVG_NS, "circle");
  dot.setAttribute("class", "theme-trend-dot");
  dot.setAttribute("cx", lastX.toFixed(1));
  dot.setAttribute("cy", lastY.toFixed(1));
  dot.setAttribute("r", "2.5");
  svg.appendChild(dot);

  return svg;
}

function buildSummaryStrip(themes) {
  let totalRecords = 0;
  let officialTotal = 0;
  let informalTotal = 0;
  let strongSignals = 0;

  for (const item of themes) {
    totalRecords += Number(item.count) || 0;
    officialTotal += Number(item.official_count) || 0;
    informalTotal += Number(item.informal_count) || 0;
    if ((Number(item.independent_reporters) || 0) >= 3) {
      strongSignals += 1;
    }
  }

  return el("section", { className: "themes-summary-strip", "aria-label": "Theme totals" }, [
    el("div", { className: "themes-stat" }, [
      el("span", { className: "themes-stat-value" }, String(totalRecords)),
      el("span", { className: "themes-stat-label" }, "Total records"),
    ]),
    el("div", { className: "themes-stat" }, [
      el("span", { className: "themes-stat-value" }, String(officialTotal)),
      el("span", { className: "themes-stat-label" }, "Official records"),
    ]),
    el("div", { className: "themes-stat" }, [
      el("span", { className: "themes-stat-value" }, String(informalTotal)),
      el("span", { className: "themes-stat-label" }, "Employee-reported (unverified)"),
    ]),
    el("div", { className: "themes-stat" }, [
      el("span", { className: "themes-stat-value" }, String(strongSignals)),
      el("span", { className: "themes-stat-label" }, "Themes with a strong signal"),
    ]),
  ]);
}

function buildThemeCard(item) {
  const count = Number(item.count) || 0;
  const officialCount = Number(item.official_count) || 0;
  const informalCount = Number(item.informal_count) || 0;
  const independentReporters = Number(item.independent_reporters) || 0;
  const isStrongSignal = independentReporters >= 3;

  const splitTotal = Math.max(1, officialCount + informalCount);
  const officialPct = Math.round((officialCount / splitTotal) * 100);
  const informalPct = 100 - officialPct;

  const trendText = summarizeTrend(item.trend);
  const themeHref = `#/themes/${encodeURIComponent(item.theme)}`;

  const summaryEl = el(
    "p",
    { className: "theme-summary-text" },
    item.summary || "No summary available yet."
  );

  const toggleBtn = el(
    "button",
    {
      type: "button",
      className: "expand-toggle",
      onClick: () => {
        const expanded = summaryEl.classList.toggle("is-expanded");
        toggleBtn.textContent = expanded ? "Show less" : "Read more";
      },
    },
    "Read more"
  );

  const children = [
    el("div", { className: "theme-card-header" }, [
      el("h2", { className: "theme-card-title" }, [
        el("a", { className: "theme-card-link", href: themeHref }, themeName(item.theme)),
      ]),
      el(
        "span",
        { className: "theme-card-total" },
        `${count} ${plural(count, "record")}`
      ),
    ]),
  ];

  if (isStrongSignal) {
    children.push(
      el("div", { className: "theme-signal-row" }, [
        el("span", { className: "badge badge-strong-signal" }, "Strong signal"),
        el(
          "span",
          {},
          `${independentReporters} ${plural(independentReporters, "employee")} reported this independently`
        ),
      ])
    );
  } else if (independentReporters > 0) {
    children.push(
      el("div", { className: "theme-signal-row" }, [
        el(
          "span",
          {},
          `${independentReporters} ${plural(independentReporters, "employee")} reported this independently`
        ),
      ])
    );
  }

  children.push(
    el("div", { className: "theme-split-block" }, [
      el(
        "div",
        {
          className: "theme-split-bar",
          role: "img",
          "aria-label": `${officialCount} official and ${informalCount} employee-reported`,
        },
        [
          officialCount > 0
            ? el("div", {
                className: "theme-split-official",
                style: `width: ${officialPct}%`,
              })
            : null,
          informalCount > 0
            ? el("div", {
                className: "theme-split-informal",
                style: `width: ${informalPct}%`,
              })
            : null,
        ]
      ),
      el("div", { className: "theme-split-labels" }, [
        el("span", {}, `Solid: ${officialCount} official`),
        el("span", {}, `Striped: ${informalCount} employee-reported`),
      ]),
    ])
  );

  if (trendText) {
    children.push(
      el("div", { className: "theme-trend-block" }, [
        buildTrendSparkline(item.trend, trendText),
        el("span", { className: "theme-trend-text" }, trendText),
      ])
    );
  } else {
    children.push(
      el("div", { className: "theme-trend-block" }, [
        el("span", { className: "theme-trend-text" }, "Not enough data for a trend"),
      ])
    );
  }

  children.push(
    el("div", {}, [
      summaryEl,
      toggleBtn,
    ]),
    el(
      "p",
      { className: "theme-advisory-caption" },
      "Summary built only from the linked records. Advisory, needs human review."
    ),
    el("div", { className: "theme-card-footer" }, [
      el("a", { className: "btn btn-secondary btn-sm", href: themeHref }, "See evidence"),
    ])
  );

  return el("article", { className: "theme-card" }, children);
}

export async function render(container, params = {}) {
  // Route #/themes/<theme_id> is routed through themes.js by app.js.
  if (params && params.theme) {
    return renderEvidence(container, params);
  }

  clear(container);
  container.appendChild(
    createLoadingSkeleton({ label: "Loading themes", lines: 6, showHeader: true })
  );

  let themes;
  try {
    themes = await getThemes(false);
  } catch (err) {
    clear(container);
    container.appendChild(
      createStateBox({
        kind: "error",
        headingTag: "h1",
        title: "Could not load themes",
        message: getFriendlyErrorMessage(err, "The themes list could not be fetched."),
        nextStep: "Select Retry to request the themes again.",
        actions: [
          el(
            "button",
            {
              type: "button",
              className: "btn btn-primary",
              onClick: () => render(container, params),
            },
            "Retry"
          ),
        ],
      })
    );
    return;
  }

  clear(container);

  if (!Array.isArray(themes) || themes.length === 0) {
    container.appendChild(
      createStateBox({
        kind: "empty",
        headingTag: "h1",
        title: "No themes yet",
        message: "No themes yet. Import a CSV or add a note.",
        nextStep: "Once records are added, they are grouped into themes automatically.",
        actions: [
          el("a", { className: "btn btn-primary", href: "#/import" }, "Import CSV"),
          el("a", { className: "btn btn-secondary", href: "#/capture" }, "Add a note"),
        ],
      })
    );
    return;
  }

  let sortBy = "count";
  const grid = el("div", { className: "themes-grid" });

  function renderGrid() {
    clear(grid);
    const sorted = [...themes].sort((a, b) => {
      if (sortBy === "reporters") {
        return (
          (Number(b.independent_reporters) || 0) - (Number(a.independent_reporters) || 0) ||
          (Number(b.count) || 0) - (Number(a.count) || 0) ||
          String(a.theme).localeCompare(String(b.theme))
        );
      }
      return (
        (Number(b.count) || 0) - (Number(a.count) || 0) ||
        String(a.theme).localeCompare(String(b.theme))
      );
    });

    for (const item of sorted) {
      grid.appendChild(buildThemeCard(item));
    }
  }

  const sortSelect = el(
    "select",
    {
      id: "themes-sort",
      className: "select",
      onChange: () => {
        sortBy = sortSelect.value;
        renderGrid();
      },
    },
    [
      el("option", { value: "count", selected: true }, "Most records"),
      el("option", { value: "reporters" }, "Most independent reporters"),
    ]
  );

  renderGrid();

  container.appendChild(
    el("div", { className: "insights-page themes-page" }, [
      el("div", { className: "page-header" }, [
        el("div", {}, [
          el("h1", { className: "page-title" }, "Themes"),
          el(
            "p",
            { className: "page-subtitle" },
            "Select any theme to inspect the official and employee-reported records behind it."
          ),
        ]),
      ]),
      buildSummaryStrip(themes),
      el("div", { className: "themes-toolbar" }, [
        el("span", { className: "page-subtitle" }, `${themes.length} ${plural(themes.length, "theme")}`),
        el("div", { className: "themes-sort-group" }, [
          el("label", { className: "label", htmlFor: "themes-sort" }, "Sort by"),
          sortSelect,
        ]),
      ]),
      grid,
    ])
  );
}
