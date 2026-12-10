"use client";
import { useEffect, useState } from "react";

interface AutoRefreshBadgeProps {
  intervalSeconds: number;
  onRefresh: () => void;
  label?: string;
}

export default function AutoRefreshBadge({
  intervalSeconds,
  onRefresh,
  label = "Auto-refresh",
}: AutoRefreshBadgeProps) {
  const [secondsLeft, setSecondsLeft] = useState<number>(intervalSeconds);

  useEffect(() => {
    setSecondsLeft(intervalSeconds);
    const id = setInterval(() => {
      setSecondsLeft((prev) => {
        if (prev <= 1) {
          onRefresh();
          return intervalSeconds;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [intervalSeconds, onRefresh]);

  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-mono rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300">
      <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
      {label}: {secondsLeft}s
    </span>
  );
}
