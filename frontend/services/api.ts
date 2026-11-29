import axios from "axios";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export const apiClient = axios.create({
  baseURL: `${API_BASE}/api/v1`,
  headers: { "Content-Type": "application/json" },
  timeout: 30_000,
});

// Attach JWT token to requests if available
apiClient.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("nwip_token");
    if (token) config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Global error handler
apiClient.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      if (typeof window !== "undefined") {
        localStorage.removeItem("nwip_token");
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
