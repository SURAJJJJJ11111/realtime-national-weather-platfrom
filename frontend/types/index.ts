// ── Shared platform types ─────────────────────────────────────────────────

export type EventCategory =
  | "Rainfall"
  | "Thunderstorm"
  | "Flood"
  | "Heatwave"
  | "Fog"
  | "DustStorm"
  | "StrongWind";

export type VerificationStatus = "pending" | "accepted" | "flagged" | "rejected";
export type SourceType = "api" | "citizen" | "iot" | "social";
export type UserRole = "citizen" | "moderator" | "administrator";
export type RiskLevel = "low" | "moderate" | "high";

export interface Location {
  city: string;
  district: string;
  state: string;
  latitude: number;
  longitude: number;
}

export interface WeatherEvent {
  id: string;
  category: EventCategory;
  title: string;
  description: string;
  location: Location;
  severity: number;
  verification_status: VerificationStatus;
  credibility_score: number;
  source_count: number;
  report_count: number;
  created_at: string;
  updated_at: string;
}

export interface WeatherReport {
  id: string;
  title: string;
  description: string;
  category?: EventCategory;
  location: Location;
  source_type: SourceType;
  verification_status: VerificationStatus;
  credibility_score: number;
  photo_url?: string;
  video_url?: string;
  created_at: string;
}

export interface ApiResponse<T> {
  data: T;
  total?: number;
  page?: number;
  page_size?: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface HistoricalSourceMeta {
  name: string;
  api_url: string;
  period: string;
  available: boolean;
  record_count: number;
  collected_at: string | null;
}

export interface HistoricalMonthlyPoint {
  month: number;
  month_label: string;
  om_temp_mean_c: number | null;
  nasa_temp_mean_c: number | null;
  om_humidity_pct: number | null;
  nasa_humidity_pct: number | null;
  om_precipitation_mm: number | null;
  nasa_precipitation_mm: number | null;
}

export interface HistoricalAnnualPoint {
  year: number;
  om_temp_mean_c: number | null;
  nasa_temp_mean_c: number | null;
  om_humidity_pct: number | null;
  nasa_humidity_pct: number | null;
  om_precipitation_mm: number | null;
  nasa_precipitation_mm: number | null;
}

export interface HistoricalCrossSourceMetric {
  n_paired?: number;
  temp_pearson_r?: number;
  temp_mae_c?: number;
  temp_bias_c?: number;
  humidity_pearson_r?: number;
  precip_pearson_r?: number;
}

export interface HistoricalComparisonResponse {
  available: boolean;
  is_historical: boolean;
  data_category?: string;
  message?: string;
  sources: Record<string, HistoricalSourceMeta>;
  cities: string[];
  selected_city: string;
  selected_year: number | null;
  monthly_comparison: HistoricalMonthlyPoint[];
  annual_comparison: HistoricalAnnualPoint[];
  cross_source_metrics: {
    overall?: Record<string, Record<string, number>>;
    city?: HistoricalCrossSourceMetric;
  };
}
