import type { ReactNode, ButtonHTMLAttributes, SelectHTMLAttributes, InputHTMLAttributes } from "react";
import { Link } from "react-router-dom";
import { ShieldCheck, FlaskConical, Users, Loader2, AlertTriangle } from "lucide-react";
import type { Trust } from "../lib/api";
import { CATEGORY_LABELS, DIFFICULTY_LABELS, fmtScore, scoreTone, toneBg, toneText } from "../lib/format";

export function cx(...c: (string | false | null | undefined)[]) {
  return c.filter(Boolean).join(" ");
}

export function Logo({ size = 22 }: { size?: number }) {
  // 3x3 pixel mark: filled cells spell a stepped "P".
  const on = [1, 1, 0.35, 1, 0.35, 0, 0.35, 0, 0];
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true">
      {on.map((o, i) =>
        o ? <rect key={i} x={2 + (i % 3) * 7} y={2 + Math.floor(i / 3) * 7} width="6" height="6" rx="1" fill="var(--pb-accent)" opacity={o} /> : null,
      )}
    </svg>
  );
}

export function Card({ children, className, pad = true }: { children: ReactNode; className?: string; pad?: boolean }) {
  return <div className={cx("rounded-xl border border-line bg-surface", pad && "p-5", className)}>{children}</div>;
}

export function SectionTitle({ children, right, sub }: { children: ReactNode; right?: ReactNode; sub?: ReactNode }) {
  return (
    <div className="mb-3 flex items-end justify-between gap-4">
      <div>
        <h2 className="text-[11px] font-normal uppercase tracking-[0.08em] text-muted">{children}</h2>
        {sub && <p className="mt-1 text-sm text-faint">{sub}</p>}
      </div>
      {right}
    </div>
  );
}

export function PageHeader({ title, sub, right, kicker }: { title: ReactNode; sub?: ReactNode; right?: ReactNode; kicker?: ReactNode }) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        {kicker && <div className="kicker mb-4">{kicker}</div>}
        <h1 className="display text-[44px]">{title}</h1>
        {sub && <p className="mt-3 max-w-3xl text-[13.5px] leading-relaxed text-body">{sub}</p>}
      </div>
      {right && <div className="flex items-center gap-2">{right}</div>}
    </div>
  );
}

export function Button({ variant = "secondary", size = "md", className, ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "ghost" | "danger"; size?: "sm" | "md" }) {
  return (
    <button
      {...p}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-sm font-normal transition-colors disabled:cursor-not-allowed disabled:opacity-50",
        size === "sm" ? "h-8 px-3 text-[13px]" : "h-9 px-4 text-sm",
        variant === "primary" && "border border-fg bg-fg text-bg hover:bg-body",
        variant === "secondary" && "border border-line-strong text-fg hover:border-fg",
        variant === "ghost" && "text-muted hover:bg-surface-2 hover:text-fg",
        variant === "danger" && "border border-bad/40 bg-bad/10 text-bad hover:bg-bad/20",
        className,
      )}
    />
  );
}

export function LinkButton({ to, children, variant = "secondary", className }: { to: string; children: ReactNode; variant?: "primary" | "secondary"; className?: string }) {
  return (
    <Link
      to={to}
      className={cx(
        "inline-flex h-9 items-center justify-center gap-2 rounded-sm px-4 text-[13.5px] transition-colors",
        variant === "primary" ? "border border-fg bg-fg text-bg hover:bg-body" : "border border-line-strong hover:border-fg",
        className,
      )}
    >
      {children}
    </Link>
  );
}

export function Select({ label, className, children, ...p }: SelectHTMLAttributes<HTMLSelectElement> & { label?: string }) {
  const el = (
    <select
      {...p}
      className={cx("h-9 rounded-lg border border-line bg-surface-2 px-3 text-sm text-fg outline-none hover:border-line-strong focus:border-accent", className)}
    >
      {children}
    </select>
  );
  if (!label) return el;
  return (
    <label className="flex flex-col gap-1.5">
      <span className="text-xs font-medium text-muted">{label}</span>
      {el}
    </label>
  );
}

export function Input({ label, hint, className, ...p }: InputHTMLAttributes<HTMLInputElement> & { label?: string; hint?: ReactNode }) {
  const el = (
    <input
      {...p}
      className={cx(
        "h-9 w-full rounded-lg border border-line bg-surface-2 px-3 text-sm text-fg outline-none placeholder:text-faint hover:border-line-strong focus:border-accent",
        className,
      )}
    />
  );
  if (!label) return el;
  return (
    <label className="flex flex-col gap-1.5">
      <span className="text-xs font-medium text-muted">{label}</span>
      {el}
      {hint && <span className="text-xs text-faint">{hint}</span>}
    </label>
  );
}

export function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: ReactNode }) {
  return (
    <label className="inline-flex cursor-pointer select-none items-center gap-2 text-sm text-muted hover:text-fg" onClick={() => onChange(!checked)}>
      <span
        role="switch"
        aria-checked={checked}
        tabIndex={0}
        onKeyDown={(e) => (e.key === " " || e.key === "Enter") && (e.preventDefault(), onChange(!checked))}
        className={cx("relative h-[18px] w-8 rounded-full transition-colors", checked ? "bg-accent" : "bg-surface-3")}
      >
        <span className={cx("absolute top-[3px] h-3 w-3 rounded-full bg-white transition-all", checked ? "left-[17px]" : "left-[3px]")} />
      </span>
      {label}
    </label>
  );
}

export function Segmented<T extends string>({ value, options, onChange, size = "md" }: { value: T; options: { value: T; label: ReactNode }[]; onChange: (v: T) => void; size?: "sm" | "md" }) {
  return (
    <div className="inline-flex rounded-lg border border-line bg-surface-2 p-0.5" role="tablist">
      {options.map((o) => (
        <button
          key={o.value}
          role="tab"
          aria-selected={o.value === value}
          onClick={() => onChange(o.value)}
          className={cx(
            "inline-flex items-center gap-1.5 rounded-md font-medium transition-colors",
            size === "sm" ? "h-7 px-2.5 text-xs" : "h-8 px-3 text-[13px]",
            o.value === value ? "bg-surface-3 text-fg shadow-sm" : "text-muted hover:text-fg",
          )}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function TrustBadge({ trust, className }: { trust: Trust; className?: string }) {
  const map = {
    verified: { icon: ShieldCheck, label: "Verified", cls: "border-good/35 bg-good/10 text-good" },
    community: { icon: Users, label: "Unverified", cls: "border-info/35 bg-info/10 text-info" },
    mock: { icon: FlaskConical, label: "Mock", cls: "border-warn/40 bg-warn/10 text-warn" },
  }[trust];
  const I = map.icon;
  return (
    <span className={cx("inline-flex items-center gap-1 rounded-sm border px-1.5 py-0.5 text-[10px] uppercase tracking-[0.06em]", map.cls, className)} title={trust === "mock" ? "Produced by a deterministic mock adapter — not a real model" : undefined}>
      <I size={11} strokeWidth={2.5} />
      {map.label}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const cls: Record<string, string> = {
    ok: "text-good bg-good/10", completed: "text-good bg-good/10", running: "text-accent bg-accent-soft", queued: "text-muted bg-surface-3",
    model_failure: "text-bad bg-bad/10", failed: "text-bad bg-bad/10", rejected: "text-bad bg-bad/10", infra_failure: "text-warn bg-warn/10",
    cancelled: "text-muted bg-surface-3", budget_exhausted: "text-warn bg-warn/10",
  };
  return (
    <span className={cx("inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 font-mono text-[11px] font-medium", cls[status] ?? "bg-surface-3 text-muted")}>
      {status === "running" && <Loader2 size={11} className="animate-spin" />}
      {status.replace(/_/g, " ")}
    </span>
  );
}

export function Score({ value, className, digits = 1 }: { value: number | null | undefined; className?: string; digits?: number }) {
  return <span className={cx("num", toneText[scoreTone(value)], className)}>{fmtScore(value, digits)}</span>;
}

export function MetricBar({ value, weight, label, sub }: { value: number | null | undefined; weight?: number; label: ReactNode; sub?: ReactNode }) {
  const tone = scoreTone(value);
  return (
    <div className="grid grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1">
      <div className="flex items-baseline gap-2 text-[13px]">
        <span className={cx(value === null || value === undefined ? "text-faint" : "text-fg")}>{label}</span>
        {weight !== undefined && <span className="num text-[11px] text-faint">w {(weight * 100).toFixed(0)}%</span>}
        {sub && <span className="text-[11px] text-faint">{sub}</span>}
      </div>
      <Score value={value} className="text-[13px]" />
      <div className="col-span-2 h-1.5 overflow-hidden rounded-full bg-surface-3">
        {value !== null && value !== undefined && <div className={cx("h-full rounded-full", toneBg[tone])} style={{ width: `${Math.max(1, value)}%`, opacity: 0.9 }} />}
      </div>
    </div>
  );
}

export function DifficultyPips({ level, showLabel = false }: { level: number; showLabel?: boolean }) {
  return (
    <span className="inline-flex items-center gap-1.5" title={`L${level} — ${DIFFICULTY_LABELS[level]}`}>
      <span className="inline-flex gap-[3px]">
        {[1, 2, 3, 4, 5].map((i) => (
          <span key={i} className={cx("h-2.5 w-[5px] rounded-[1px]", i <= level ? "bg-accent" : "bg-surface-3")} />
        ))}
      </span>
      <span className="num text-[11px] text-muted">L{level}{showLabel && ` · ${DIFFICULTY_LABELS[level]}`}</span>
    </span>
  );
}

export function CategoryChip({ category }: { category: string }) {
  return <span className="rounded-md bg-surface-3 px-1.5 py-0.5 text-[11px] font-medium text-muted">{CATEGORY_LABELS[category] ?? category}</span>;
}

export function Empty({ icon, title, children }: { icon?: ReactNode; title: ReactNode; children?: ReactNode }) {
  return (
    <div className="pixel-grid flex flex-col items-center justify-center rounded-xl border border-dashed border-line px-6 py-14 text-center">
      {icon && <div className="mb-3 text-faint">{icon}</div>}
      <div className="display text-[26px]">{title}</div>
      {children && <div className="mt-1.5 max-w-md text-sm text-muted">{children}</div>}
    </div>
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 py-10 text-sm text-muted">
      <Loader2 size={16} className="animate-spin" /> {label}…
    </div>
  );
}

export function ErrorNote({ error }: { error: string }) {
  return (
    <div className="flex items-start gap-2 rounded-lg border border-bad/30 bg-bad/10 px-3 py-2.5 text-sm text-bad">
      <AlertTriangle size={16} className="mt-0.5 flex-none" />
      <span>{error}</span>
    </div>
  );
}

export function Stat({ label, value, sub }: { label: ReactNode; value: ReactNode; sub?: ReactNode }) {
  return (
    <div>
      <div className="text-xs text-muted">{label}</div>
      <div className="display mt-1 text-[40px]">{value}</div>
      {sub && <div className="mt-0.5 text-xs text-faint">{sub}</div>}
    </div>
  );
}

export function KV({ k, v, mono = true }: { k: ReactNode; v: ReactNode; mono?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-line py-1.5 text-[13px] last:border-0">
      <span className="text-muted">{k}</span>
      <span className={cx("min-w-0 truncate text-right", mono && "num")}>{v}</span>
    </div>
  );
}
