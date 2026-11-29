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
