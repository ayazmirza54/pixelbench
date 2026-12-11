import { Link, useParams } from "react-router-dom";
import { Download, Play, Columns2 } from "lucide-react";
import { useApi, challengeImage, STATIC, REPO_URL, type Challenge, type ResultBrief, type Trust } from "../lib/api";
import { CATEGORY_LABELS, DIFFICULTY_LABELS } from "../lib/format";
import { Card, DifficultyPips, ErrorNote, KV, LinkButton, Loading, PageHeader, Score, SectionTitle, StatusBadge, TrustBadge } from "../components/ui";

type Row = ResultBrief & { model_key: string; mode: string; trust: Trust };

export default function ChallengeDetail() {
  const { id } = useParams();
  const { data: c, error } = useApi<Challenge>(`/api/challenges/${id}`);
  const { data: rows } = useApi<Row[]>(`/api/compare?challenge_id=${id}`);
  if (error) return <ErrorNote error={error} />;
  if (!c) return <Loading />;
  return (
    <div>
      <PageHeader
        kicker={<Link to="/challenges" className="hover:underline">Challenges</Link>}
        title={<span className="flex items-center gap-3">{c.title} <span className="num text-base font-normal text-faint">{c.id}</span></span>}
        sub={`${CATEGORY_LABELS[c.category]} · L${c.difficulty} ${DIFFICULTY_LABELS[c.difficulty]} · template ${c.template}`}
        right={
          <>
            <a href={STATIC ? `${REPO_URL}/tree/main/benchmarks/public/${c.id}` : `/api/challenges/${c.id}/download`} className="inline-flex h-9 items-center gap-2 rounded-lg border border-line bg-surface-2 px-3 text-sm hover:bg-surface-3"><Download size={14} /> Download bundle</a>
            <LinkButton to={`/arena?challenge=${c.id}`}><Columns2 size={14} /> Arena</LinkButton>
            {!STATIC && <LinkButton to={`/run?challenge=${c.id}`} variant="primary"><Play size={14} /> Run</LinkButton>}
          </>
        }
      />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
        <div className="flex flex-col gap-6">
          {c.viewports.map((v) => (
            <div key={v.name}>
              <SectionTitle>Reference · {v.name} {v.width}×{v.height}</SectionTitle>
              <div className="checker max-h-[760px] overflow-auto rounded-xl border border-line">
                <img src={challengeImage(c.id, `reference-${v.name}.png`)} alt={`${c.title} reference at ${v.name}`} className={v.width < 600 ? "mx-auto w-[390px]" : "w-full"} />
              </div>
            </div>
          ))}
          {c.states.length > 0 && (
            <div>
              <SectionTitle sub={c.interaction_description ?? undefined}>Interactive states</SectionTitle>
              <div className="grid gap-4 md:grid-cols-2">
                {c.states.map((s) => (
                  <figure key={s.name} className="overflow-hidden rounded-xl border border-line bg-surface">
                    {s.screenshot && <div className="checker max-h-80 overflow-hidden"><img src={challengeImage(c.id, s.screenshot)} alt={s.description} className={c.viewports[0].width < 600 ? "mx-auto w-1/2" : "w-full"} /></div>}
                    <figcaption className="border-t border-line px-3 py-2 text-xs text-muted"><span className="font-mono text-fg">{s.name}</span> — {s.description}</figcaption>
                  </figure>
                ))}
              </div>
            </div>
          )}
        </div>
        <aside className="flex flex-col gap-4">
          <Card>
            <div className="mb-2 text-[13px] font-semibold">Specification</div>
            <KV k="Category" v={CATEGORY_LABELS[c.category]} mono={false} />
            <KV k="Difficulty" v={<DifficultyPips level={c.difficulty} showLabel />} mono={false} />
            <KV k="Seed" v={c.seed} />
            <KV k="Generator" v={c.generator_version} />
            <KV k="Source" v={c.source} />
            <KV k="Viewports" v={c.viewports.map((v) => `${v.width}×${v.height}`).join(", ")} />
            <KV k="Hidden functional tests" v={c.functional_tests} />
            <KV k="Components" v={c.components.length} />
            <div className="mt-3 flex flex-wrap gap-1">{c.components.map((k) => <span key={k} className="rounded bg-surface-3 px-1.5 py-0.5 font-mono text-[10.5px] text-muted">{k}</span>)}</div>
            <p className="mt-3 text-xs text-faint">Component metadata and functional tests are hidden from models; they are shown here because this is a public development challenge.</p>
          </Card>
          <Card>
            <div className="mb-2 text-[13px] font-semibold">Results on this challenge</div>
            {!rows?.length && <div className="text-sm text-muted">None yet.</div>}
            {rows?.map((r) => (
              <Link key={r.id} to={`/arena?challenge=${c.id}&result=${r.id}`} className="flex items-center justify-between gap-2 border-b border-line py-2 text-[13px] last:border-0 hover:text-accent">
                <span className="min-w-0"><span className="block truncate">{r.model_key}</span><span className="flex gap-1.5"><TrustBadge trust={r.trust} /> <span className="text-[11px] text-faint">{r.mode}</span></span></span>
                {r.status === "ok" ? <Score value={r.overall} className="font-semibold" /> : <StatusBadge status={r.status} />}
              </Link>
            ))}
          </Card>
        </aside>
      </div>
    </div>
  );
}
