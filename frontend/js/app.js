/*
 * Application entry point, hash router, persistent shell, and API health guard.
 */

import { NetworkError, getFeedback, resetDemo } from "./api.js";
import { API_BASE_URL, USE_MOCK } from "./config.js";
import {
  clear,
  createStateBox,
  el,
  getFriendlyErrorMessage,
  openConfirmDialog,
  showToast,
} from "./ui.js";

const VIEW_LOADERS = {
  home: () => import("./views/home.js"),
  capture: () => import("./views/capture.js"),
  import: () => import("./views/import.js"),
  themes: () => import("./views/themes.js"),
  records: () => import("./views/explorer.js"),
  walkthrough: () => import("./views/walkthrough.js"),
};

const HEALTH_CHECK_INTERVAL_MS = 15000;

const NAV_ITEMS = [
  { label: "Home", hash: "#/", match: (path) => path === "/" },
  { label: "Add a note", hash: "#/capture", match: (path) => path === "/capture" },
  { label: "Import CSV", hash: "#/import", match: (path) => path === "/import" },
  {
    label: "Themes",
    hash: "#/themes",
    match: (path) => path === "/themes" || path.startsWith("/themes/"),
  },
  { label: "Records", hash: "#/records", match: (path) => path === "/records" },
  { label: "Walkthrough", hash: "#/walkthrough", match: (path) => path === "/walkthrough" },
];

// Single small application state object shared across the shell.
const appState = {
  apiStatus: USE_MOCK ? "mock" : "checking",
  lastError: null,
  activePath: "/",
  resetting: false,
  confirmOpen: false,
  showingOfflineState: false,
  healthCheckInFlight: false,
  hasCompletedInitialCheck: false,
  healthTimerId: null,
  navOpen: false,
};

function parseHash() {
  const raw = window.location.hash || "#/";
  const cleaned = raw.startsWith("#") ? raw.slice(1) : raw;
  const qIndex = cleaned.indexOf("?");
  const rawPath = qIndex === -1 ? cleaned : cleaned.slice(0, qIndex);
  const rawQuery = qIndex === -1 ? "" : cleaned.slice(qIndex + 1);
  const normalized = rawPath.startsWith("/") ? rawPath : `/${rawPath}`;
  const path = normalized.replace(/\/+$/, "") || "/";
  return {
    path,
    query: new URLSearchParams(rawQuery),
  };
}

function resolveRoute(path, query) {
  if (path === "/") {
    return { loader: VIEW_LOADERS.home, params: { query } };
  }
  if (path === "/capture") {
    return { loader: VIEW_LOADERS.capture, params: { mode: "capture", query } };
  }
  if (path === "/import") {
    return { loader: VIEW_LOADERS.import, params: { query } };
  }
  if (path === "/themes") {
    return { loader: VIEW_LOADERS.themes, params: { query } };
  }
  if (path.startsWith("/themes/")) {
    const rawTheme = path.slice("/themes/".length);
    let theme = rawTheme;
    try {
      theme = decodeURIComponent(rawTheme);
    } catch {
      return null;
    }
    return {
      loader: VIEW_LOADERS.themes,
      params: { theme, query },
    };
  }
  if (path === "/records") {
    return { loader: VIEW_LOADERS.records, params: { query } };
  }
  if (path === "/walkthrough") {
    return { loader: VIEW_LOADERS.walkthrough, params: { query } };
  }
  return null;
}

function statusLabel(status) {
  if (status === "mock") return "Mock mode";
  if (status === "online") return "API online";
  if (status === "offline") return "API unreachable";
  return "Checking API...";
}

function ensureHealthBannerElement() {
  let banner = document.getElementById("health-banner");
  if (!banner) {
    banner = el("div", {
      id: "health-banner",
      className: "health-banner",
      role: "status",
      "aria-live": "polite",
      hidden: true,
    });
    const shell = document.getElementById("app-shell");
    const header = document.getElementById("site-header");
    if (shell && header) {
      shell.insertBefore(banner, header);
    } else if (document.body.firstChild) {
      document.body.insertBefore(banner, document.body.firstChild);
    } else {
      document.body.appendChild(banner);
    }
  }
  return banner;
}

function renderHealthBanner() {
  const banner = ensureHealthBannerElement();
  clear(banner);

  if (USE_MOCK || appState.apiStatus !== "offline") {
    banner.hidden = true;
    return;
  }

  banner.hidden = false;
  banner.appendChild(
    el("div", { className: "health-banner-inner" }, [
      el("span", { className: "health-banner-text" }, [
        el("span", { className: "health-banner-icon", "aria-hidden": "true" }, "⚠"),
        `Cannot reach the data service at ${API_BASE_URL}. Retrying...`,
      ]),
      el(
        "button",
        {
          type: "button",
          className: "btn btn-secondary btn-sm",
          disabled: appState.healthCheckInFlight,
          onClick: () => runHealthCheck({ manual: true }),
        },
        appState.healthCheckInFlight ? "Checking..." : "Retry now"
      ),
    ])
  );
}

function renderHeader() {
  const header = document.getElementById("site-header");
  if (!header) return;
  clear(header);

  const navLinks = NAV_ITEMS.map((item) => {
    const isCurrent = item.match(appState.activePath);
    return el(
      "a",
      {
        className: "nav-link",
        href: item.hash,
        "aria-current": isCurrent ? "page" : null,
      },
      item.label
    );
  });

  const statusPill = el(
    "span",
    {
      className: "api-status",
      role: "status",
      "aria-live": "polite",
      title: USE_MOCK ? "Using built-in QuickBite mock data" : `Data service: ${API_BASE_URL}`,
    },
    [
      el("span", {
        className: "status-dot",
        "data-status": appState.apiStatus,
        "aria-hidden": "true",
      }),
      el("span", {}, statusLabel(appState.apiStatus)),
    ]
  );

  const resetBtn = el(
    "button",
    {
      type: "button",
      className: "btn btn-secondary btn-sm",
      disabled: appState.resetting || appState.apiStatus === "offline",
      onClick: requestResetDemo,
    },
    appState.resetting ? "Resetting..." : "Reset demo data"
  );

  const navToggle = el(
    "button",
    {
      type: "button",
      className: "btn btn-secondary btn-sm nav-toggle",
      "aria-expanded": String(appState.navOpen),
      "aria-controls": "header-controls",
      onClick: () => {
        appState.navOpen = !appState.navOpen;
        renderHeader();
      },
    },
    appState.navOpen ? "Close menu" : "Menu"
  );

  const inner = el("div", { className: "header-inner" }, [
    el("div", { className: "brand-row" }, [
      el("div", { className: "brand-group" }, [
        el("a", { className: "brand-link", href: "#/" }, [
          el("span", { className: "brand-mark", "aria-hidden": "true" }),
          "QuickBite Feedback",
        ]),
        el("span", { className: "brand-tag" }, "SRUJAN"),
        statusPill,
      ]),
      navToggle,
    ]),
    el(
      "div",
      {
        id: "header-controls",
        className: `header-controls${appState.navOpen ? " is-open" : ""}`,
      },
      [
        el("nav", { id: "primary-nav", className: "site-nav", "aria-label": "Primary" }, navLinks),
        resetBtn,
      ]
    ),
  ]);

  header.appendChild(inner);
}

function renderFooter() {
  const footer = document.getElementById("site-footer");
  if (!footer) return;
  clear(footer);

  footer.appendChild(
    el("div", { className: "footer-inner" }, [
      el("span", {}, "Demo data is synthetic (fictional company QuickBite)."),
      el(
        "span",
        { className: "footer-meta" },
        USE_MOCK ? "Offline mock data active" : `API: ${API_BASE_URL}`
      ),
    ])
  );
}

function renderApiErrorScreen(container, err) {
  appState.showingOfflineState = true;
  clear(container);
  const triedUrl = (err && err.url) || API_BASE_URL;

  container.appendChild(
    createStateBox({
      kind: "error",
      headingTag: "h1",
      title: "Cannot reach the data service",
      message: `The frontend could not load data from ${API_BASE_URL}. It will keep checking automatically every 15 seconds.`,
      nextStep:
        "Start the backend server and confirm it allows requests from this page (CORS), or select Retry now.",
      meta: `Address tried: ${triedUrl}`,
      actions: [
        el(
          "button",
          {
            type: "button",
            className: "btn btn-primary",
            onClick: () => runHealthCheck({ manual: true }),
          },
          "Retry now"
        ),
        el(
          "span",
          { className: "field-hint" },
          "For UI development without a backend, set USE_MOCK = true in frontend/js/config.js."
        ),
      ],
    })
  );
}

function renderNotFound(container, path) {
  appState.showingOfflineState = false;
  clear(container);
  container.appendChild(
    createStateBox({
      kind: "empty",
      headingTag: "h1",
      title: "Page not found",
      message: `No screen matches "${path}".`,
      nextStep: "Choose a section from the top navigation or return home.",
      actions: [
        el("a", { className: "btn btn-primary", href: "#/" }, "Go to home"),
        el("a", { className: "btn btn-secondary", href: "#/themes" }, "See themes"),
        el("a", { className: "btn btn-secondary", href: "#/records" }, "View records"),
      ],
    })
  );
}

function markApiOffline(err) {
  if (USE_MOCK) return;
  appState.apiStatus = "offline";
  appState.lastError = err || null;
  renderHeader();
  renderHealthBanner();
}

async function requestResetDemo() {
  if (appState.resetting || appState.confirmOpen) {
    return;
  }
  if (!USE_MOCK && appState.apiStatus === "offline") {
    showToast(`Cannot reset while the data service at ${API_BASE_URL} is unreachable.`, "error");
    return;
  }

  appState.confirmOpen = true;
  let confirmed = false;
  try {
    confirmed = await openConfirmDialog({
      title: "Reset demo data?",
      message:
        "This replaces the current feedback records with the starting synthetic QuickBite dataset. Any notes or CSV rows added during this demo will be removed.",
      confirmLabel: "Reset data",
      cancelLabel: "Cancel",
      confirmVariant: "primary",
    });
  } finally {
    appState.confirmOpen = false;
  }

  if (!confirmed) {
    return;
  }

  appState.resetting = true;
  renderHeader();

  try {
    const result = await resetDemo();
    const loaded = result && Number.isFinite(Number(result.loaded)) ? Number(result.loaded) : 0;
    appState.apiStatus = USE_MOCK ? "mock" : "online";
    appState.lastError = null;
    appState.showingOfflineState = false;
    renderHealthBanner();
    showToast(`Demo data reloaded: ${loaded} records`, "success");
    await renderCurrentRoute();
  } catch (err) {
    if (err instanceof NetworkError) {
      markApiOffline(err);
      showToast(`Cannot reach the data service at ${API_BASE_URL}. Retrying...`, "error");
    } else {
      showToast(getFriendlyErrorMessage(err, "Could not reset demo data."), "error");
    }
  } finally {
    appState.resetting = false;
    renderHeader();
  }
}

/**
 * Check API health using a lightweight read call (GET /feedback?limit=1).
 * Automatically clears the banner and refreshes offline views when the API returns.
 */
async function runHealthCheck({ manual = false } = {}) {
  if (USE_MOCK) {
    appState.apiStatus = "mock";
    appState.lastError = null;
    renderHeader();
    renderHealthBanner();
    return true;
  }

  if (appState.healthCheckInFlight) {
    return appState.apiStatus === "online";
  }

  const wasOffline = appState.apiStatus === "offline";
  appState.healthCheckInFlight = true;
  if (manual && wasOffline) {
    renderHealthBanner();
  }

  try {
    await getFeedback({ limit: 1 });
    appState.apiStatus = "online";
    appState.lastError = null;
    appState.healthCheckInFlight = false;
    renderHeader();
    renderHealthBanner();

    if (wasOffline && appState.hasCompletedInitialCheck) {
      showToast("Data service is back online.", "success");
      if (appState.showingOfflineState) {
        appState.showingOfflineState = false;
        await renderCurrentRoute();
      }
    }
    appState.hasCompletedInitialCheck = true;
    return true;
  } catch (err) {
    appState.healthCheckInFlight = false;
    // NetworkError means unreachable/timeout/CORS. ApiError means the server IS responding.
    if (err instanceof NetworkError) {
      appState.apiStatus = "offline";
      appState.lastError = err;
      appState.hasCompletedInitialCheck = true;
      renderHeader();
      renderHealthBanner();
      return false;
    }

    // Server answered with an HTTP error (e.g. 500): reachable, keep banner clear.
    appState.apiStatus = "online";
    appState.lastError = null;
    appState.hasCompletedInitialCheck = true;
    renderHeader();
    renderHealthBanner();
    return true;
  }
}

function startHealthPolling() {
  if (USE_MOCK || appState.healthTimerId !== null) {
    return;
  }
  appState.healthTimerId = window.setInterval(() => {
    runHealthCheck();
  }, HEALTH_CHECK_INTERVAL_MS);
}

async function renderCurrentRoute() {
  const root = document.getElementById("view-root");
  if (!root) return;

  const { path, query } = parseHash();
  appState.activePath = path;
  appState.navOpen = false;
  renderHeader();
  renderHealthBanner();

  const route = resolveRoute(path, query);
  if (!route) {
    renderNotFound(root, path);
    return;
  }

  // Static screens like Home and Import stay usable even when the API is offline;
  // data-backed screens show a calm offline state if the service is unreachable.
  const canRenderWhileOffline = path === "/" || path === "/import" || path === "/walkthrough";
  if (appState.apiStatus === "offline" && !USE_MOCK && !canRenderWhileOffline) {
    renderApiErrorScreen(root, appState.lastError);
    return;
  }

  appState.showingOfflineState = false;

  try {
    const viewModule = await route.loader();
    await viewModule.render(root, route.params);
  } catch (err) {
    if (err instanceof NetworkError && !USE_MOCK) {
      markApiOffline(err);
      renderApiErrorScreen(root, err);
      return;
    }

    clear(root);
    root.appendChild(
      createStateBox({
        kind: "error",
        headingTag: "h1",
        title: "Could not load this view",
        message: getFriendlyErrorMessage(err, "An unexpected error occurred while loading this screen."),
        nextStep: "Select Retry, or return home if the problem continues.",
        actions: [
          el(
            "button",
            {
              type: "button",
              className: "btn btn-primary",
              onClick: () => renderCurrentRoute(),
            },
            "Retry"
          ),
          el("a", { className: "btn btn-secondary", href: "#/" }, "Go to home"),
        ],
      })
    );
  }
}

function handleGlobalShortcut(event) {
  // Demo mode shortcut: Shift+R on the home screen opens the reset confirmation.
  if (appState.activePath !== "/") return;
  if (!event.shiftKey || event.ctrlKey || event.metaKey || event.altKey) return;
  if (String(event.key || "").toUpperCase() !== "R") return;

  const target = event.target;
  if (
    target &&
    (target.tagName === "INPUT" ||
      target.tagName === "TEXTAREA" ||
      target.tagName === "SELECT" ||
      target.isContentEditable)
  ) {
    return;
  }

  event.preventDefault();
  requestResetDemo();
}

async function bootstrapAndRender() {
  renderFooter();
  renderHeader();
  renderHealthBanner();
  await runHealthCheck();
  await renderCurrentRoute();
  startHealthPolling();
}

window.addEventListener("srujan:network-error", (event) => {
  markApiOffline(event && event.detail);
});

window.addEventListener("keydown", handleGlobalShortcut);

window.addEventListener("hashchange", () => {
  if (appState.apiStatus === "offline" && !USE_MOCK) {
    runHealthCheck().then(() => renderCurrentRoute());
  } else {
    renderCurrentRoute();
  }
});

// Keep the app calm if any unexpected error escapes a handler (never a raw stack trace).
window.addEventListener("unhandledrejection", (event) => {
  event.preventDefault();
  const reason = event.reason;
  if (reason instanceof NetworkError && !USE_MOCK) {
    markApiOffline(reason);
    return;
  }
  showToast(getFriendlyErrorMessage(reason, "An unexpected error occurred."), "error");
});

window.addEventListener("DOMContentLoaded", () => {
  bootstrapAndRender();
});
