/*
 * HTTP client for the QuickBite Feedback Intelligence API.
 * All fetch() calls live here; view modules must never call fetch directly.
 */

import { API_BASE_URL, REQUEST_TIMEOUT_MS, USE_MOCK } from "./config.js";

/**
 * Structured error returned when the API responds with a 4xx/5xx JSON body.
 */
export class ApiError extends Error {
  constructor(message, status = 400, details = []) {
    super(message || "Request failed");
    this.name = "ApiError";
    this.status = status;
    this.details = Array.isArray(details) ? details : [];
  }
}

/**
 * Error thrown when the API cannot be reached (server stopped, timeout, or CORS block).
 */
export class NetworkError extends Error {
  constructor(message, url, cause = null) {
    super(message || "Unable to reach the feedback API");
    this.name = "NetworkError";
    this.url = url;
    this.cause = cause;
  }
}

async function parseJsonSafely(response) {
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    return null;
  }
  try {
    return await response.json();
  } catch {
    // Malformed JSON should fall back to null instead of throwing a raw SyntaxError.
    return null;
  }
}

function normalizeErrorMessage(body, response) {
  if (body && typeof body.error === "string" && body.error.trim()) {
    return body.error.trim();
  }
  if (body && typeof body.detail === "string" && body.detail.trim()) {
    return body.detail.trim();
  }
  if (response.statusText && response.statusText.trim()) {
    return response.statusText.trim();
  }
  return `Request failed with HTTP ${response.status}`;
}

async function requestJson(path, options = {}) {
  const base = API_BASE_URL.replace(/\/+$/, "");
  const url = `${base}${path}`;
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(url, {
      ...options,
      signal: controller.signal,
    });

    const body = await parseJsonSafely(response);

    if (!response.ok) {
      const message = normalizeErrorMessage(body, response);
      const details = body && Array.isArray(body.details) ? body.details : [];
      throw new ApiError(message, response.status, details);
    }

    if (body === null) {
      throw new ApiError(
        "The server returned an unexpected response format (expected JSON).",
        response.status,
        []
      );
    }

    return body;
  } catch (err) {
    if (err instanceof ApiError || err instanceof NetworkError) {
      throw err;
    }
    if (err && err.name === "AbortError") {
      throw new NetworkError(
        `Request timed out after ${Math.round(REQUEST_TIMEOUT_MS / 1000)} seconds.`,
        url,
        err
      );
    }
    throw new NetworkError(
      "Could not connect to the data service. Check that the backend is running and allows requests from this page (CORS).",
      url,
      err
    );
  } finally {
    window.clearTimeout(timeoutId);
  }
}

/**
 * Check whether the backend root endpoint is reachable.
 */
export async function checkHealth() {
  if (USE_MOCK) {
    return { status: "ok", mode: "mock" };
  }
  return requestJson("/", { method: "GET" });
}

/**
 * Upload a CSV file to POST /import/csv.
 */
export async function importCsv(file) {
  if (USE_MOCK) {
    return mockImportCsv(file);
  }
  const formData = new FormData();
  formData.append("file", file);
  return requestJson("/import/csv", {
    method: "POST",
    body: formData,
  });
}

/**
 * Submit one employee-reported informal note to POST /feedback/informal.
 */
export async function addInformal(payload) {
  if (USE_MOCK) {
    return mockAddInformal(payload);
  }
  return requestJson("/feedback/informal", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

/**
 * Fetch filtered, paginated feedback records from GET /feedback.
 */
export async function getFeedback(filters = {}) {
  if (USE_MOCK) {
    return mockGetFeedback(filters);
  }
  const params = new URLSearchParams();
  const allowedKeys = [
    "source",
    "category",
    "sentiment",
    "theme",
    "trust_level",
    "date_from",
    "date_to",
    "limit",
    "offset",
  ];
  for (const key of allowedKeys) {
    const val = filters[key];
    if (val !== undefined && val !== null && String(val).trim() !== "") {
      params.set(key, String(val).trim());
    }
  }
  const query = params.toString();
  return requestJson(`/feedback${query ? `?${query}` : ""}`, { method: "GET" });
}

/**
 * Fetch aggregated theme statistics and 4-week trends from GET /themes.
 */
export async function getThemes(includeUncertain = false) {
  if (USE_MOCK) {
    return mockGetThemes(includeUncertain);
  }
  const query = includeUncertain ? "?include_uncertain=true" : "";
  return requestJson(`/themes${query}`, { method: "GET" });
}

/**
 * Fetch records belonging to one theme from GET /themes/{theme}/records.
 */
export async function getThemeRecords(theme, { limit = 50, offset = 0 } = {}) {
  if (USE_MOCK) {
    return mockGetThemeRecords(theme, { limit, offset });
  }
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return requestJson(`/themes/${encodeURIComponent(theme)}/records?${params.toString()}`, {
    method: "GET",
  });
}

/**
 * Reset the backend database back to the synthetic QuickBite demo dataset.
 */
export async function resetDemo() {
  if (USE_MOCK) {
    return mockResetDemo();
  }
  return requestJson("/demo/reset", { method: "POST" });
}

/* -------------------------------------------------------------------------
 * In-memory mock dataset (active only when USE_MOCK === true in config.js)
 * Matches the exact Contract 1 & Contract 3 shapes for QuickBite.
 * ------------------------------------------------------------------------- */

const MOCK_SEED_RECORDS = createInitialMockRecords();
let mockRecords = MOCK_SEED_RECORDS.map((item) => ({ ...item }));
let mockNextId = mockRecords.length + 1;

function daysAgoIso(daysAgo, hour = 14) {
  const dt = new Date(Date.now() - daysAgo * 86400000);
  dt.setUTCHours(hour, 15, 0, 0);
  return dt.toISOString();
}

function createInitialMockRecords() {
  const specs = [
    [1, "app_store", "official", "PLAY-101", null, 26, "Order arrived 45 minutes past promised time and tracking froze near Koramangala.", "delivery", "Priya Nair", "complaint", "negative", 0.91, "late_delivery"],
    [2, "support_csv", "official", "SUP-204", null, 22, "Delivery took over an hour for a 2 km restaurant.", "delivery", "Arjun Mehta", "complaint", "negative", 0.88, "late_delivery"],
    [3, "informal", "employee_reported", null, "rep_ananya", 19, "Merchant at Indiranagar said riders wait 20 min because dispatch pings late.", "delivery", null, "complaint", "negative", 0.79, "late_delivery"],
    [4, "informal", "employee_reported", null, "rep_rohan", 12, "Two evening customers on call asked why live ETA jumped from 15 to 45 mins.", "delivery", "Rohan Kulkarni", "question", "negative", 0.74, "late_delivery"],
    [5, "informal", "employee_reported", null, "rep_meera", 4, "Hallway note from ops standup: Friday dinner delays spiked in HSR Layout.", "delivery", null, "complaint", "negative", 0.82, "late_delivery"],
    [6, "app_store", "official", "PLAY-109", null, 2, "Dinner reached right on time and hot.", "delivery", "Sneha Joshi", "praise", "positive", 0.9, "late_delivery"],

    [7, "support_csv", "official", "SUP-211", null, 25, "UPI deducted Rs 420 twice and the checkout screen showed payment failed.", "payments", "Vikram Rao", "bug", "negative", 0.93, "payment_failure"],
    [8, "app_store", "official", "IOS-302", null, 18, "Card gateway times out whenever I try paying after 9 pm.", "payments", "Kavya Iyer", "bug", "negative", 0.86, "payment_failure"],
    [9, "informal", "employee_reported", null, "rep_kabir", 14, "Support agent mentioned three callers had UPI money debited with no order ID.", "payments", null, "bug", "negative", 0.84, "payment_failure"],
    [10, "informal", "employee_reported", null, "rep_ananya", 8, "Friend tried QuickBite Wallet at lunch and netbanking threw an error.", "payments", "Nikhil Verma", "complaint", "negative", 0.77, "payment_failure"],
    [11, "informal", "employee_reported", null, "rep_rohan", 1, "Campus demo visitor noted UPI auto-retry failed on slow 4G.", "payments", null, "bug", "negative", 0.81, "payment_failure"],

    [12, "support_csv", "official", "SUP-218", null, 24, "Cancelled order three days ago and refund is still pending in bank.", "refunds", "Deepak Sharma", "complaint", "negative", 0.89, "refund_delay"],
    [13, "app_store", "official", "PLAY-114", null, 15, "Waiting five days for my cancelled biryani order money back.", "refunds", "Pooja Desai", "complaint", "negative", 0.85, "refund_delay"],
    [14, "informal", "employee_reported", null, "anonymous", 5, "Customer at booth asked why instant wallet refunds are not default.", "refunds", null, "suggestion", "neutral", 0.68, "refund_delay"],

    [15, "support_csv", "official", "SUP-225", null, 21, "Received veg noodles instead of paneer tikka masala, missing garlic naan.", "orders", "Aditya Kulkarni", "complaint", "negative", 0.92, "order_accuracy"],
    [16, "app_store", "official", "IOS-310", null, 11, "Restaurant forgot the raita twice this week.", "orders", "Meenakshi Pillai", "complaint", "negative", 0.83, "order_accuracy"],
    [17, "informal", "employee_reported", null, "rep_meera", 6, "Kitchen partner said itemized checklist slips help avoid wrong item packs.", "orders", null, "suggestion", "neutral", 0.72, "order_accuracy"],

    [18, "app_store", "official", "PLAY-120", null, 27, "App freezes on the cart screen after the new update.", "app", "Siddharth Jain", "bug", "negative", 0.9, "app_performance"],
    [19, "app_store", "official", "IOS-319", null, 13, "Menu photos take forever to load and battery drains fast.", "app", "Tanvi Kulkarni", "bug", "negative", 0.82, "app_performance"],
    [20, "informal", "employee_reported", null, "rep_kabir", 3, "QA buddy noticed white screen when switching saved addresses quickly.", "app", null, "bug", "negative", 0.87, "app_performance"],

    [21, "app_store", "official", "PLAY-126", null, 20, "Packaging leaked gravy all over the paper bag and food was cold.", "restaurants", "Ritu Malhotra", "complaint", "negative", 0.88, "food_quality"],
    [22, "support_csv", "official", "SUP-233", null, 9, "Fresh hot idlis and spill-proof sambar container, great portion size.", "restaurants", "Harish Bhat", "praise", "positive", 0.91, "food_quality"],
    [23, "informal", "employee_reported", null, "anonymous", 4, "Office lunch group said salad arrived fresh and well packed.", "restaurants", null, "praise", "positive", 0.78, "food_quality"],

    [24, "app_store", "official", "IOS-325", null, 17, "Delivery partner was very polite and waited safely in heavy rain.", "delivery", "Anjali Menon", "praise", "positive", 0.92, "delivery_partner"],
    [25, "support_csv", "official", "SUP-240", null, 7, "Rider refused to come up to the building gate and was rude on call.", "delivery", "Karan Kapoor", "complaint", "negative", 0.84, "delivery_partner"],

    [26, "app_store", "official", "PLAY-131", null, 23, "Promo coupon WELCOME50 says invalid even though it is my first order.", "offers", "Neha Gupta", "bug", "negative", 0.86, "coupon_offers"],
    [27, "informal", "employee_reported", null, "rep_ananya", 10, "Students asked for a flat free delivery pass for weekday lunches.", "offers", null, "feature_request", "neutral", 0.73, "coupon_offers"],

    [28, "app_store", "official", "IOS-331", null, 16, "Please add a one-tap reorder button and a pure veg filter on home screen.", "app", "Rohan Kulkarni", "feature_request", "neutral", 0.85, "app_features"],
    [29, "informal", "employee_reported", null, "rep_meera", 2, "Support lead asked for scheduled dinner orders option before 7 pm rush.", "app", null, "feature_request", "positive", 0.75, "app_features"],

    [30, "support_csv", "official", "SUP-248", null, 14, "Chatbot looped three times before connecting me to a human agent.", "support", "Varun Khanna", "complaint", "negative", 0.88, "customer_support"],
    [31, "informal", "employee_reported", null, "rep_kabir", 6, "Caller praised the support agent who called back within 5 minutes.", "support", "Priya Nair", "praise", "positive", 0.81, "customer_support"],

    [32, "informal", "employee_reported", null, "anonymous", 0, "Okayish experience, nothing specific.", null, null, "uncertain", "uncertain", 0.31, "uncertain"],
  ];

  return specs.map(([id, source, trust, sourceId, reporterId, daysAgo, text, area, customer, category, sentiment, confidence, theme]) => ({
    feedback_id: id,
    source,
    trust_level: trust,
    source_record_id: sourceId,
    reporter_id: reporterId,
    created_at: daysAgoIso(daysAgo),
    text,
    product_area: area,
    customer,
    category,
    sentiment,
    confidence,
    theme,
    analysis_version: "mock-v2",
    dedupe_key: `mock-key-${id}`,
  }));
}

function mockClassifyText(text) {
  const lower = text.toLowerCase();
  let theme = "uncertain";
  if (/late|delay|hour|tracking|eta/.test(lower)) theme = "late_delivery";
  else if (/upi|payment|card|deducted|wallet|netbanking/.test(lower)) theme = "payment_failure";
  else if (/refund|money back|cancelled/.test(lower)) theme = "refund_delay";
  else if (/missing|wrong|instead|forgot/.test(lower)) theme = "order_accuracy";
  else if (/crash|freeze|slow|load|white screen/.test(lower)) theme = "app_performance";
  else if (/cold|stale|taste|packaging|fresh|spill/.test(lower)) theme = "food_quality";
  else if (/rider|driver|polite|rude|delivery partner/.test(lower)) theme = "delivery_partner";
  else if (/coupon|discount|offer|promo|cashback/.test(lower)) theme = "coupon_offers";
  else if (/reorder|filter|dark mode|add |feature|schedule/.test(lower)) theme = "app_features";
  else if (/support|chat|agent|ticket|helpline/.test(lower)) theme = "customer_support";

  let sentiment = "neutral";
  if (/great|good|polite|fresh|hot|love|praised|on time/.test(lower)) sentiment = "positive";
  else if (/late|fail|rude|cold|freeze|crash|missing|wrong|pending|delay|problem|issue/.test(lower)) sentiment = "negative";
  else if (lower.split(/\s+/).length < 3) sentiment = "uncertain";

  let category = "uncertain";
  if (/bug|crash|freeze|fail|error|timeout/.test(lower)) category = "bug";
  else if (/please add|option|feature|wish|schedule/.test(lower)) category = "feature_request";
  else if (/\?$/.test(lower.trim())) category = "question";
  else if (sentiment === "positive") category = "praise";
  else if (sentiment === "negative") category = "complaint";

  const confidence = theme === "uncertain" ? 0.34 : 0.78;
  return { category, sentiment, confidence, theme };
}

function mockGetFeedback(filters = {}) {
  const limit = Math.min(200, Math.max(1, Number(filters.limit) || 50));
  const offset = Math.max(0, Number(filters.offset) || 0);

  const filtered = mockRecords
    .filter((rec) => {
      if (filters.source && rec.source !== filters.source) return false;
      if (filters.category && rec.category !== filters.category) return false;
      if (filters.sentiment && rec.sentiment !== filters.sentiment) return false;
      if (filters.theme && rec.theme !== filters.theme) return false;
      if (filters.trust_level && rec.trust_level !== filters.trust_level) return false;
      const day = rec.created_at.slice(0, 10);
      if (filters.date_from && day < filters.date_from) return false;
      if (filters.date_to && day > filters.date_to) return false;
      return true;
    })
    .sort((a, b) => b.created_at.localeCompare(a.created_at) || b.feedback_id - a.feedback_id);

  return {
    total: filtered.length,
    items: filtered.slice(offset, offset + limit),
  };
}

function mockGetThemes(includeUncertain = false) {
  const grouped = new Map();
  for (const rec of mockRecords) {
    if (!includeUncertain && rec.theme === "uncertain") continue;
    if (!grouped.has(rec.theme)) grouped.set(rec.theme, []);
    grouped.get(rec.theme).push(rec);
  }

  // Build 28-day daily trend buckets so theme sparklines span 4 full weeks.
  const days = [];
  for (let i = 27; i >= 0; i -= 1) {
    days.push(daysAgoIso(i).slice(0, 10));
  }

  const results = [];
  for (const [theme, items] of grouped.entries()) {
    let officialCount = 0;
    let informalCount = 0;
    const reporters = new Set();
    const dayCounts = new Map(days.map((d) => [d, 0]));

    for (const item of items) {
      if (item.trust_level === "official") {
        officialCount += 1;
      } else if (item.trust_level === "employee_reported") {
        informalCount += 1;
        if (item.reporter_id) {
          reporters.add(item.reporter_id);
        }
      }
      const day = item.created_at.slice(0, 10);
      dayCounts.set(day, (dayCounts.get(day) || 0) + 1);
    }

    const trend = Array.from(dayCounts.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([date, count]) => ({ date, count }));

    results.push({
      theme,
      count: items.length,
      official_count: officialCount,
      informal_count: informalCount,
      independent_reporters: reporters.size,
      trend,
      summary: `${items.length} records (${officialCount} official, ${informalCount} employee-reported) linked to this theme.`,
    });
  }

  results.sort((a, b) => b.count - a.count || a.theme.localeCompare(b.theme));
  return results;
}

function mockGetThemeRecords(theme, { limit = 50, offset = 0 } = {}) {
  const cleanTheme = String(theme || "").trim();
  const matching = mockRecords
    .filter((rec) => rec.theme === cleanTheme)
    .sort((a, b) => b.created_at.localeCompare(a.created_at) || b.feedback_id - a.feedback_id);

  if (matching.length === 0) {
    throw new ApiError("Theme not found", 404, []);
  }
  return {
    theme: cleanTheme,
    items: matching.slice(offset, offset + limit),
  };
}

function mockAddInformal(payload) {
  const text = String(payload?.text || "").trim();
  if (!text) {
    throw new ApiError("Validation error", 422, [{ field: "body.text", message: "text must not be empty" }]);
  }
  const createdAt = payload.created_at || new Date().toISOString();
  const day = createdAt.slice(0, 10);
  const reporterId = payload.anonymous ? "anonymous" : (payload.reporter ? payload.reporter.trim() : null);

  const isDuplicate = mockRecords.some(
    (rec) =>
      rec.source === "informal" &&
      (rec.reporter_id || "") === (reporterId || "") &&
      rec.text.trim().toLowerCase() === text.toLowerCase() &&
      rec.created_at.slice(0, 10) === day
  );
  if (isDuplicate) {
    throw new ApiError("Duplicate feedback", 409, []);
  }

  const analysis = mockClassifyText(text);
  const record = {
    feedback_id: mockNextId++,
    source: "informal",
    trust_level: "employee_reported",
    source_record_id: null,
    reporter_id: reporterId,
    created_at: createdAt,
    text,
    product_area: payload.product_area || null,
    customer: payload.customer || null,
    category: analysis.category,
    sentiment: analysis.sentiment,
    confidence: analysis.confidence,
    theme: analysis.theme,
    analysis_version: "mock-v2",
    dedupe_key: `mock-informal-${Date.now()}-${mockNextId}`,
  };
  mockRecords.unshift(record);
  return record;
}

async function mockImportCsv(file) {
  if (!file || !String(file.name || "").toLowerCase().endsWith(".csv")) {
    throw new ApiError("Only .csv files are allowed", 400, []);
  }
  const content = await file.text();
  const lines = content.split(/\r?\n/).filter((line) => line.trim() !== "");
  if (lines.length < 2) {
    throw new ApiError("CSV file has no data rows", 400, []);
  }

  let saved = 0;
  let duplicates = 0;
  let failed = 0;
  const errors = [];

  for (let i = 1; i < lines.length; i += 1) {
    const rawText = lines[i].split(",")[0]?.trim().replace(/^"|"$/g, "") || "";
    if (!rawText) {
      failed += 1;
      errors.push({ row: i + 1, reason: "Missing text value" });
      continue;
    }
    const existing = mockRecords.some((r) => r.text.trim().toLowerCase() === rawText.toLowerCase());
    if (existing) {
      duplicates += 1;
      continue;
    }
    const analysis = mockClassifyText(rawText);
    mockRecords.unshift({
      feedback_id: mockNextId++,
      source: "csv_upload",
      trust_level: "official",
      source_record_id: `MOCK-CSV-${mockNextId}`,
      reporter_id: null,
      created_at: new Date().toISOString(),
      text: rawText,
      product_area: null,
      customer: null,
      category: analysis.category,
      sentiment: analysis.sentiment,
      confidence: analysis.confidence,
      theme: analysis.theme,
      analysis_version: "mock-v2",
      dedupe_key: `mock-csv-${rawText.toLowerCase()}`,
    });
    saved += 1;
  }

  return {
    total: lines.length - 1,
    saved,
    duplicates,
    failed,
    errors,
  };
}

function mockResetDemo() {
  mockRecords = MOCK_SEED_RECORDS.map((item) => ({ ...item }));
  mockNextId = mockRecords.length + 1;
  return { status: "ok", loaded: mockRecords.length };
}
