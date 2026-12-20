/*
 * Safe DOM builders, label formatters, badges, and toast notifications.
 * Record text from the API must NEVER go into innerHTML; el() uses textContent only.
 */

export const THEME_IDS = [
  "app_features",
  "app_performance",
  "coupon_offers",
  "customer_support",
  "delivery_partner",
  "food_quality",
  "late_delivery",
  "order_accuracy",
  "payment_failure",
  "refund_delay",
];

const THEME_LABELS = {
  app_features: "App features",
  app_performance: "App performance",
  coupon_offers: "Coupons and offers",
  customer_support: "Customer support",
  delivery_partner: "Delivery partner",
  food_quality: "Food quality",
  late_delivery: "Late delivery",
  order_accuracy: "Order accuracy",
  payment_failure: "Payment failure",
  refund_delay: "Refund delay",
  uncertain: "Uncertain",
};

const CATEGORY_LABELS = {
  bug: "Bug",
  feature_request: "Feature request",
  complaint: "Complaint",
  suggestion: "Suggestion",
  praise: "Praise",
  question: "Question",
  uncertain: "Uncertain",
};

const SENTIMENT_META = {
  positive: { symbol: "+", label: "Positive", className: "badge-sentiment-positive" },
  neutral: { symbol: "•", label: "Neutral", className: "badge-sentiment-neutral" },
  negative: { symbol: "−", label: "Negative", className: "badge-sentiment-negative" },
  uncertain: { symbol: "?", label: "Uncertain", className: "badge-sentiment-uncertain" },
};

const BOOLEAN_PROPS = new Set(["disabled", "checked", "selected", "hidden", "required", "readOnly", "multiple"]);

/**
 * Safely create a DOM element with attributes and children.
 * Strings and numbers are always inserted as text nodes (never HTML).
 */
export function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);

  if (attrs && typeof attrs === "object") {
    for (const [key, value] of Object.entries(attrs)) {
      if (value === null || value === undefined || value === false) {
        continue;
      }
      if (key === "className" || key === "class") {
        node.className = String(value);
      } else if (key === "dataset" && typeof value === "object") {
        for (const [dataKey, dataVal] of Object.entries(value)) {
          if (dataVal !== null && dataVal !== undefined) {
            node.dataset[dataKey] = String(dataVal);
          }
        }
      } else if (key.startsWith("on") && typeof value === "function") {
        node.addEventListener(key.slice(2).toLowerCase(), value);
      } else if (BOOLEAN_PROPS.has(key)) {
        node[key] = Boolean(value);
      } else if (key === "value") {
        node.value = String(value);
      } else if (key === "htmlFor") {
        node.htmlFor = String(value);
      } else {
        node.setAttribute(key, value === true ? "" : String(value));
      }
    }
  }

  appendChildren(node, children);
  return node;
}

function appendChildren(parent, children) {
  if (children === null || children === undefined || typeof children === "boolean") {
    return;
  }
  if (Array.isArray(children)) {
    for (const item of children) {
      appendChildren(parent, item);
    }
    return;
  }
  if (children instanceof Node) {
    parent.appendChild(children);
    return;
  }
  parent.appendChild(document.createTextNode(String(children)));
}

/**
 * Remove all child nodes from a container element.
 */
export function clear(container) {
  if (container) {
    container.replaceChildren();
  }
}

/**
 * Convert an API theme id (for example "late_delivery") into a friendly label.
 */
export function themeName(id) {
  if (!id || typeof id !== "string") {
    return "Uncertain";
  }
  const key = id.trim().toLowerCase();
  if (THEME_LABELS[key]) {
    return THEME_LABELS[key];
  }
  const spaced = key.replace(/_/g, " ");
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

/**
 * Format a UTC ISO timestamp in the visitor's local date and time.
 */
export function formatDate(utcString) {
  if (!utcString || typeof utcString !== "string") {
    return "Unknown date";
  }
  const trimmed = utcString.trim();
  const hasZone = /([zZ]|[+-]\d{2}:\d{2})$/.test(trimmed);
  const parsed = new Date(hasZone ? trimmed : `${trimmed}Z`);
  if (Number.isNaN(parsed.getTime())) {
    return utcString;
  }
  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(parsed);
}

/**
 * Render a calm badge for a theme id, keeping "uncertain" clearly marked.
 */
export function themeBadge(themeId) {
  const key = (themeId || "uncertain").toLowerCase();
  const label = themeName(key);
  const isUncertain = key === "uncertain";
  return el(
    "span",
    { className: `badge ${isUncertain ? "badge-uncertain" : "badge-category"}` },
    isUncertain ? `? ${label}` : label
  );
}

/**
 * Render a badge for a feedback category, keeping "uncertain" clearly marked.
 */
export function categoryBadge(category) {
  const key = (category || "uncertain").toLowerCase();
  const label = CATEGORY_LABELS[key] || themeName(key);
  const isUncertain = key === "uncertain";
  return el(
    "span",
    { className: `badge ${isUncertain ? "badge-uncertain" : "badge-category"}` },
    isUncertain ? `? ${label}` : label
  );
}

/**
 * Render a sentiment badge with both symbol and label (never colour alone).
 */
export function sentimentBadge(sentiment) {
  const key = (sentiment || "uncertain").toLowerCase();
  const meta = SENTIMENT_META[key] || SENTIMENT_META.uncertain;
  return el(
    "span",
    { className: `badge ${meta.className}` },
    `${meta.symbol} ${meta.label}`
  );
}

/**
 * Render a trust-origin badge distinguishing official imports from informal notes.
 */
export function trustBadge(trustLevel) {
  if (trustLevel === "employee_reported") {
    return el(
      "span",
      {
        className: "badge badge-trust-informal",
        title: "Logged informally by an employee; not independently verified",
      },
      "✎ Employee-reported (unverified)"
    );
  }
  return el(
    "span",
    {
      className: "badge badge-trust-official",
      title: "Imported from an official customer feedback source",
    },
    "✓ Official"
  );
}

/**
 * Format confidence (0 to 1) in plain language, flagging values under 0.4.
 */
export function confidenceText(value) {
  const num = Number(value);
  if (!Number.isFinite(num)) {
    return "Confidence unknown";
  }
  const clamped = Math.max(0, Math.min(1, num));
  const pct = Math.round(clamped * 100);
  if (clamped < 0.4) {
    return `${pct}% sure (low confidence)`;
  }
  return `${pct}% sure`;
}

/**
 * Build a consistent loading skeleton block shared across views.
 */
export function createLoadingSkeleton({
  label = "Loading content",
  lines = 5,
  showHeader = true,
  className = "",
} = {}) {
  const children = [];
  if (showHeader) {
    children.push(el("div", { className: "skeleton skeleton-block" }));
  }
  const safeLines = Math.max(1, Number(lines) || 1);
  for (let i = 0; i < safeLines; i += 1) {
    const isLast = i === safeLines - 1;
    children.push(
      el("div", {
        className: `skeleton skeleton-line${isLast ? " skeleton-line-short" : ""}`,
      })
    );
  }
  return el(
    "div",
    {
      className: `panel loading-skeleton${className ? ` ${className}` : ""}`,
      role: "status",
      "aria-busy": "true",
      "aria-label": label,
    },
    children
  );
}

/**
 * Turn an error object into a calm, plain-language message (never a stack trace).
 */
export function getFriendlyErrorMessage(err, fallback = "Something went wrong. Try again in a moment.") {
  if (!err) {
    return fallback;
  }
  if (typeof err === "string") {
    return err.trim() || fallback;
  }
  if (typeof err.message === "string" && err.message.trim()) {
    return err.message.trim();
  }
  return fallback;
}

/**
 * Build a consistent empty or error state box with plain language and next steps.
 */
export function createStateBox({
  kind = "empty",
  title = "",
  message = "",
  nextStep = "",
  meta = "",
  details = [],
  actions = [],
  headingTag = "h2",
  headingId = null,
  className = "",
} = {}) {
  const isError = kind === "error";
  const boxClass = [
    "state-box",
    isError ? "state-error" : "state-empty",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  const children = [];

  if (title) {
    children.push(
      el(
        headingTag,
        {
          id: headingId || undefined,
          className: "state-title",
          tabIndex: headingId ? -1 : undefined,
        },
        [isError ? "⚠ " : "○ ", title]
      )
    );
  }

  if (message) {
    children.push(el("p", { className: "state-message" }, message));
  }

  if (nextStep) {
    children.push(el("p", { className: "state-next-step" }, nextStep));
  }

  if (meta) {
    children.push(el("div", { className: "state-meta" }, meta));
  }

  if (Array.isArray(details) && details.length > 0) {
    children.push(
      el(
        "ul",
        { className: "state-detail-list" },
        details.map((item) => el("li", {}, String(item)))
      )
    );
  }

  const validActions = Array.isArray(actions) ? actions.filter(Boolean) : [];
  if (validActions.length > 0) {
    children.push(el("div", { className: "state-actions" }, validActions));
  }

  return el(
    "section",
    {
      className: boxClass,
      role: isError ? "alert" : "status",
    },
    children
  );
}

/**
 * Show an accessible in-page confirmation dialog (replaces browser alert/confirm).
 * Resolves with true when confirmed, false when cancelled.
 */
export function openConfirmDialog({
  title = "Are you sure?",
  message = "",
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  confirmVariant = "primary",
} = {}) {
  return new Promise((resolve) => {
    const previousFocus = document.activeElement;
    const titleId = "confirm-dialog-title";
    const descId = "confirm-dialog-desc";
    let settled = false;

    const finish = (confirmed) => {
      if (settled) return;
      settled = true;
      document.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("hashchange", onCancel);
      if (backdrop.isConnected) {
        backdrop.remove();
      }
      if (previousFocus && typeof previousFocus.focus === "function" && previousFocus.isConnected) {
        previousFocus.focus();
      }
      resolve(confirmed);
    };

    const onCancel = () => finish(false);

    const cancelBtn = el(
      "button",
      {
        type: "button",
        className: "btn btn-secondary",
        onClick: onCancel,
      },
      cancelLabel
    );

    const confirmBtn = el(
      "button",
      {
        type: "button",
        className: `btn btn-${confirmVariant === "secondary" ? "secondary" : "primary"}`,
        onClick: () => finish(true),
      },
      confirmLabel
    );

    const dialog = el(
      "div",
      {
        className: "confirm-dialog",
        role: "alertdialog",
        "aria-modal": "true",
        "aria-labelledby": titleId,
        "aria-describedby": descId,
      },
      [
        el("h2", { id: titleId, className: "confirm-dialog-title" }, title),
        el("p", { id: descId, className: "confirm-dialog-message" }, message),
        el("div", { className: "confirm-dialog-actions" }, [cancelBtn, confirmBtn]),
      ]
    );

    const backdrop = el(
      "div",
      {
        className: "confirm-backdrop",
        onClick: (event) => {
          if (event.target === backdrop) {
            onCancel();
          }
        },
      },
      dialog
    );

    const onKeyDown = (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onCancel();
      } else if (event.key === "Tab") {
        // Keep focus inside the two dialog buttons while it is open.
        if (event.shiftKey && document.activeElement === cancelBtn) {
          event.preventDefault();
          confirmBtn.focus();
        } else if (!event.shiftKey && document.activeElement === confirmBtn) {
          event.preventDefault();
          cancelBtn.focus();
        }
      }
    };

    document.addEventListener("keydown", onKeyDown);
    window.addEventListener("hashchange", onCancel);
    document.body.appendChild(backdrop);
    cancelBtn.focus();
  });
}

/**
 * Show a temporary notification toast in the bottom-right corner.
 */
export function showToast(message, kind = "info") {
  let root = document.getElementById("toast-root");
  if (!root) {
    root = el("div", {
      id: "toast-root",
      className: "toast-container",
      "aria-live": "polite",
      "aria-atomic": "false",
    });
    document.body.appendChild(root);
  }

  const safeKind = kind === "success" || kind === "error" ? kind : "info";
  const toast = el("div", { className: `toast toast-${safeKind}`, role: "status" }, [
    el("span", {}, String(message)),
    el(
      "button",
      {
        type: "button",
        className: "btn btn-ghost btn-sm",
        "aria-label": "Dismiss notification",
        onClick: () => toast.remove(),
      },
      "Dismiss"
    ),
  ]);

  root.appendChild(toast);
  window.setTimeout(() => {
    if (toast.isConnected) {
      toast.remove();
    }
  }, 4500);
}
