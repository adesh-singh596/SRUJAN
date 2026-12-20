/*
 * Application entry point, hash router, persistent shell, and API health guard.
 */

import { NetworkError, checkHealth, resetDemo } from "./api.js";
import { API_BASE_URL, USE_MOCK } from "./config.js";
import { clear, el, showToast } from "./ui.js";
import { render as renderCapture } from "./views/capture.js";
import { render as renderExplorer } from "./views/explorer.js";
import { render as renderHome } from "./views/home.js";
import { render as renderThemes } from "./views/themes.js";
import { render as renderWalkthrough } from "./views/walkthrough.js";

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
    return { render: renderHome, params: { query } };
  }
  if (path === "/capture") {
    return { render: renderCapture, params: { mode: "capture", query } };
  }
  if (path === "/import") {
    return { render: renderCapture, params: { mode: "import", query } };
  }
  if (path === "/themes") {
    return { render: renderThemes, params: { query } };
  }
  if (path.startsWith("/themes/")) {
    const rawTheme = path.slice("/themes/".length);
    return {
      render: renderThemes,
      params: { theme: decodeURIComponent(rawTheme), query },
    };
  }
  if (path === "/records") {
    return { render: renderExplorer, params: { query } };
  }
  if (path === "/walkthrough") {
    return { render: renderWalkthrough, params: { query } };
  }
  return null;
}

function statusLabel(status) {
  if (status === "mock") return "Mock mode";
  if (status === "online") return "API online";
  if (status === "offline") return "API unreachable";
  return "Checking API...";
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
      title: USE_MOCK ? "Using built-in QuickBite mock data" : `API address: ${API_BASE_URL}`,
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
      onClick: handleResetDemo,
    },
    appState.resetting ? "Resetting..." : "Reset demo data"
  );

  const inner = el("div", { className: "header-inner" }, [
    el("div", { className: "brand-group" }, [
      el("a", { className: "brand-link", href: "#/" }, [
        el("span", { className: "brand-mark", "aria-hidden": "true" }),
        "QuickBite Feedback",
      ]),
      el("span", { className: "brand-tag" }, "SRUJAN"),
      statusPill,
    ]),
    el("div", { className: "header-controls" }, [
      el("nav", { className: "site-nav", "aria-label": "Primary" }, navLinks),
      resetBtn,
    ]),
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
  clear(container);
  const triedUrl = (err && err.url) || API_BASE_URL;

  const box = el("section", { className: "state-box state-error", role: "alert" }, [
    el("h1", { className: "state-title" }, "Cannot reach the feedback API"),
    el(
      "p",
      { className: "state-message" },
      "The frontend could not connect to the backend server. Start the API server or check that cross-origin requests (CORS) from this page are allowed, then try again."
    ),
    el("div", { className: "state-meta" }, `Address tried: ${triedUrl}`),
    el("div", { className: "state-actions" }, [
      el(
        "button",
        {
          type: "button",
          className: "btn btn-primary",
          onClick: () => bootstrapAndRender(),
        },
        "Retry"
      ),
      el(
        "span",
        { className: "field-hint" },
        "For UI development without a backend, set USE_MOCK = true in frontend/js/config.js."
      ),
    ]),
  ]);

  container.appendChild(box);
}

function renderNotFound(container, path) {
  clear(container);
  container.appendChild(
    el("section", { className: "state-box state-empty" }, [
      el("h1", { className: "state-title" }, "Page not found"),
      el(
        "p",
        { className: "state-message" },
        `No screen matches "${path}". Choose a section from the top navigation or return home.`
      ),
      el("div", { className: "state-actions" }, [
        el("a", { className: "btn btn-primary", href: "#/" }, "Go to home"),
      ]),
    ])
  );
}

async function handleResetDemo() {
  appState.resetting = true;
  renderHeader();

  try {
    const result = await resetDemo();
    showToast(`Demo data reset (${result.loaded} records loaded).`, "success");
    await renderCurrentRoute();
  } catch (err) {
    if (err instanceof NetworkError) {
      appState.apiStatus = "offline";
      appState.lastError = err;
      renderHeader();
      const root = document.getElementById("view-root");
      if (root) renderApiErrorScreen(root, err);
    } else {
      showToast(err.message || "Could not reset demo data.", "error");
    }
  } finally {
    appState.resetting = false;
    renderHeader();
  }
}

async function verifyApiConnection() {
  if (USE_MOCK) {
    appState.apiStatus = "mock";
    appState.lastError = null;
    return true;
  }

  appState.apiStatus = "checking";
  renderHeader();

  try {
    await checkHealth();
    appState.apiStatus = "online";
    appState.lastError = null;
    return true;
  } catch (err) {
    appState.apiStatus = "offline";
    appState.lastError = err;
    return false;
  }
}

async function renderCurrentRoute() {
  const root = document.getElementById("view-root");
  if (!root) return;

  const { path, query } = parseHash();
  appState.activePath = path;
  renderHeader();

  if (appState.apiStatus === "offline" && !USE_MOCK) {
    renderApiErrorScreen(root, appState.lastError);
    return;
  }

  const route = resolveRoute(path, query);
  if (!route) {
    renderNotFound(root, path);
    return;
  }

  try {
    await route.render(root, route.params);
  } catch (err) {
    if (err instanceof NetworkError && !USE_MOCK) {
      appState.apiStatus = "offline";
      appState.lastError = err;
      renderHeader();
      renderApiErrorScreen(root, err);
      return;
    }

    clear(root);
    root.appendChild(
      el("section", { className: "state-box state-error", role: "alert" }, [
        el("h1", { className: "state-title" }, "Could not load this view"),
        el("p", { className: "state-message" }, err.message || "An unexpected error occurred."),
        el("div", { className: "state-actions" }, [
          el(
            "button",
            {
              type: "button",
              className: "btn btn-primary",
              onClick: () => renderCurrentRoute(),
            },
            "Retry"
          ),
        ]),
      ])
    );
  }
}

async function bootstrapAndRender() {
  renderFooter();
  await verifyApiConnection();
  await renderCurrentRoute();
}

window.addEventListener("hashchange", () => {
  if (appState.apiStatus === "offline" && !USE_MOCK) {
    verifyApiConnection().then(() => renderCurrentRoute());
  } else {
    renderCurrentRoute();
  }
});

window.addEventListener("DOMContentLoaded", () => {
  bootstrapAndRender();
});
