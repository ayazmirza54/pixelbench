import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Search, MousePointerClick, Smartphone } from "lucide-react";
import { useApi, challengeImage, type Challenge } from "../lib/api";
import { CATEGORY_LABELS, DIFFICULTY_LABELS } from "../lib/format";
import { CategoryChip, DifficultyPips, Empty, ErrorNote, Loading, PageHeader, Segmented, Select, cx } from "../components/ui";

export default function Challenges() {
  const { data, error, loading } = useApi<Challenge[]>("/api/challenges");
  const [cat, setCat] = useState("all");
  const [diff, setDiff] = useState("all");
  const [q, setQ] = useState("");
  const list = useMemo(
    () =>
      (data ?? []).filter(
        (c) =>
          (cat === "all" || c.category === cat) &&
          (diff === "all" || String(c.difficulty) === diff) &&
          (!q || `${c.id} ${c.title} ${c.template} ${c.tags.join(" ")}`.toLowerCase().includes(q.toLowerCase())),
      ),
    [data, cat, diff, q],
  );
  return (
    <div>
      <PageHeader
        kicker="Challenge library"
        title="Public development challenges"
        sub="Procedurally generated from fixed seeds — fully reproducible. Hidden evaluation challenges are generated from a private seed and never published."
      />
      <div className="mb-6 flex flex-wrap items-center gap-3">
        <Segmented value={cat} onChange={setCat} options={[{ value: "all", label: "All" }, ...Object.entries(CATEGORY_LABELS).map(([v, l]) => ({ value: v, label: l }))]} />
        <Select value={diff} onChange={(e) => setDiff(e.target.value)} aria-label="Difficulty">
          <option value="all">All difficulties</option>
          {[1, 2, 3, 4, 5].map((d) => <option key={d} value={d}>L{d} — {DIFFICULTY_LABELS[d]}</option>)}
        </Select>
        <label className="relative ml-auto">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-faint" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search challenges" className="h-9 w-64 rounded-lg border border-line bg-surface-2 pl-8 pr-3 text-sm outline-none focus:border-accent" />
        </label>
      </div>
      {error && <ErrorNote error={error} />}
      {loading ? (
        <Loading />
      ) : list.length === 0 ? (
        <Empty title="No challenges match">Try another filter, or generate more with <code className="font-mono">pixelbench generate --seed 42 --count 20</code>.</Empty>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {list.map((c) => <ChallengeCard key={c.id} c={c} />)}
        </div>
      )}
    </div>
  );
}

export function ChallengeCard({ c, compact }: { c: Challenge; compact?: boolean }) {
  const vp = c.viewports[0];
  const mobile = vp.width < 600;
  return (
    <Link to={`/challenges/${c.id}`} className="group overflow-hidden rounded-xl border border-line bg-surface transition-colors hover:border-line-strong">
      <div className={cx("checker relative overflow-hidden", compact ? "h-36" : "h-48")}>
        <img
          src={challengeImage(c.id, `reference-${vp.name}.png`)}
          alt={`${c.title} reference`}
          loading="lazy"
          className={cx("transition-transform duration-300 group-hover:scale-[1.02]", mobile ? "mx-auto w-[46%] origin-top" : "w-full origin-top-left")}
        />
        <div className="absolute left-2 top-2 flex gap-1">
          {c.functional_tests > 0 && <span className="flex items-center gap-1 rounded bg-black/70 px-1.5 py-0.5 text-[10px] font-medium text-white"><MousePointerClick size={10} /> interactive</span>}
          {c.viewports.length > 1 && <span className="flex items-center gap-1 rounded bg-black/70 px-1.5 py-0.5 text-[10px] font-medium text-white"><Smartphone size={10} /> responsive</span>}
        </div>
      </div>
      <div className="flex flex-col gap-2 border-t border-line px-3.5 py-3">
        <div className="flex items-baseline justify-between gap-2">
          <span className="truncate text-[13.5px] font-medium">{c.title}</span>
          <span className="num flex-none text-[11px] text-faint">{c.id}</span>
        </div>
        <div className="flex items-center justify-between">
          <CategoryChip category={c.category} />
          <DifficultyPips level={c.difficulty} />
        </div>
      </div>
    </Link>
  );
}
