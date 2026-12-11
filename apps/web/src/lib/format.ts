export const CATEGORY_LABELS: Record<string, string> = {
  landing: "Landing", dashboard: "Dashboards", mobile: "Mobile", desktop: "Desktop", gaming: "Gaming", experimental: "Experimental",
};
export const DIFFICULTY_LABELS: Record<number, string> = { 1: "Basic", 2: "Intermediate", 3: "Advanced", 4: "Expert", 5: "Extreme" };
export const METRIC_LABELS: Record<string, string> = {
  ssim: "Structural (SSIM)", lpips: "Perceptual (LPIPS)", layout: "Layout", color: "Color", typography: "Typography",
  responsive: "Responsive", functional: "Functional",
};
export const METRIC_ORDER = ["ssim", "lpips", "layout", "color", "typography", "responsive", "functional"] as const;

// Categorical series palette (accessible on both themes).
export const SERIES = ["#7fc4a6", "#d8c38a", "#e08f72", "#93b6d8", "#b9a3d6", "#a3b86c", "#d98ba0", "#5fa8a0"];

export function fmtScore(v: number | null | undefined, digits = 1): string {
  return v === null || v === undefined ? "—" : v.toFixed(digits);
}
export function fmtCost(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  if (v === 0) return "$0";
  return v < 0.01 ? `$${v.toFixed(4)}` : `$${v.toFixed(3)}`;
}
export function fmtTokens(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return v >= 1000 ? `${(v / 1000).toFixed(1)}k` : `${Math.round(v)}`;
}
export function fmtSecs(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return v < 60 ? `${v.toFixed(1)}s` : `${Math.floor(v / 60)}m ${Math.round(v % 60)}s`;
}
export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}
export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}
/** Score → semantic tone. */
export function scoreTone(v: number | null | undefined): "good" | "mid" | "low" | "none" {
  if (v === null || v === undefined) return "none";
  if (v >= 80) return "good";
  if (v >= 55) return "mid";
  return "low";
}
export const toneText = { good: "text-good", mid: "text-warn", low: "text-bad", none: "text-faint" } as const;
export const toneBg = { good: "bg-good", mid: "bg-warn", low: "bg-bad", none: "bg-faint" } as const;
