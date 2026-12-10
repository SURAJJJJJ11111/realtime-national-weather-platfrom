import axios from "axios";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export const apiClient = axios.create({
  baseURL: `${API_BASE}/api/v1`,
  headers: { "Content-Type": "application/json" },
  withCredentials: true,
  timeout: 30_000,
});

function getCookie(name: string): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp(`(^| )${name}=([^;]+)`));
  return match ? decodeURIComponent(match[2]) : null;
}

// Attach CSRF token on state-changing requests (JWT is sent via httpOnly cookie)
apiClient.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const method = (config.method ?? "get").toLowerCase();
    if (["post", "put", "patch", "delete"].includes(method)) {
      const csrf = getCookie("nwip_csrf");
      if (csrf) config.headers["X-CSRF-Token"] = csrf;
    }
  }
  return config;
});

// Global error handler
apiClient.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      if (typeof window !== "undefined") {
        window.location.href = "/auth/login";
      }
    }
    return Promise.reject(err);
  }
);

// ── Health ────────────────────────────────────────────────────────────────
export const healthCheck = () => apiClient.get("/health");

// ── Weather events ────────────────────────────────────────────────────────
export const getWeatherEvents = (params?: Record<string, unknown>) =>
  apiClient.get("/weather/events", { params });

export const getWeatherEventById = (id: string) =>
  apiClient.get(`/weather/events/${id}`);

// ── Reports ───────────────────────────────────────────────────────────────
export const submitReport = (data: FormData) =>
  apiClient.post("/reports", data, {
    headers: { "Content-Type": "multipart/form-data" },
  });

export const getReports = (params?: Record<string, unknown>) =>
  apiClient.get("/reports", { params });

// ── Analytics ─────────────────────────────────────────────────────────────
export const getAnalyticsSummary = () => apiClient.get("/analytics/summary");
export const getEventAnalytics = () => apiClient.get("/analytics/events");

// ── Historical Reference (NASA POWER & Open-Meteo) ────────────────────────
export const getHistoricalComparison = (params?: { city?: string; year?: number }) =>
  apiClient.get("/weather/historical-comparison", { params });
