/*
 * Central frontend configuration.
 * API_BASE_URL is the single source of truth for where the FastAPI server runs.
 */

export const API_BASE_URL = "http://127.0.0.1:8000";

// Set to true to develop and preview the UI without a running backend.
export const USE_MOCK = false;

// Maximum time to wait for any API call before showing a timeout error.
export const REQUEST_TIMEOUT_MS = 8000;
