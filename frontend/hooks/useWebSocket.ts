"use client";
/**
 * useWebSocket — real-time event and alert subscription hook.
 *
 * Usage:
 *   const { events, alerts, connected } = useWebSocket();
 *
 * Automatically reconnects after 3 s on unexpected disconnect.
 * Maintains a rolling window of the 50 most recent messages.
 */
import { useState, useEffect, useRef, useCallback } from "react";

export interface WsWeatherEvent {
  id: string;
  title: string;
  category: string;
  state: string;
  city?: string;
  latitude: number;
  longitude: number;
  severity: number;
  credibility_score: number;
  created_at: string;
}

export interface WsAlert {
  id: string;
  title: string;
  message: string;
  severity: string;
  category: string;
  state: string;
  created_at: string;
}

const WS_BASE =
  (typeof window !== "undefined"
    ? (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/^http/, "ws")
    : "ws://localhost:8000") + "/api/v1/ws";

const MAX_HISTORY = 50;
const RECONNECT_DELAY_MS = 3000;

function useWsChannel<T>(url: string): { items: T[]; connected: boolean } {
  const [items, setItems] = useState<T[]>([]);
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const connect = useCallback(() => {
    if (typeof window === "undefined") return;
    try {
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnected(true);
        if (timerRef.current) clearTimeout(timerRef.current);
      };

      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data as string) as { type: string; data: T };
          setItems((prev) => [msg.data, ...prev].slice(0, MAX_HISTORY));
        } catch {
          // ignore malformed messages
        }
      };

      ws.onerror = () => {
        // onerror is always followed by onclose
      };

      ws.onclose = (ev) => {
        setConnected(false);
        if (!ev.wasClean) {
          timerRef.current = setTimeout(connect, RECONNECT_DELAY_MS);
        }
      };
    } catch {
      timerRef.current = setTimeout(connect, RECONNECT_DELAY_MS);
    }
  }, [url]);

  useEffect(() => {
    connect();
    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
      wsRef.current?.close(1000, "component unmounted");
    };
  }, [connect]);

  // Heartbeat: send ping every 30 s to keep connection alive
  useEffect(() => {
    const id = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send("ping");
      }
    }, 30_000);
    return () => clearInterval(id);
  }, []);

  return { items, connected };
}

export function useWeatherEventStream() {
  return useWsChannel<WsWeatherEvent>(`${WS_BASE}/events`);
}

export function useAlertStream() {
  return useWsChannel<WsAlert>(`${WS_BASE}/alerts`);
}

/** Convenience hook that combines both channels. */
export function useWebSocket() {
  const eventChannel = useWeatherEventStream();
  const alertChannel = useAlertStream();
  return {
    events: eventChannel.items,
    eventsConnected: eventChannel.connected,
    alerts: alertChannel.items,
    alertsConnected: alertChannel.connected,
    connected: eventChannel.connected || alertChannel.connected,
  };
}

export default useWebSocket;
