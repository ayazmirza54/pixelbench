import { REPO_URL } from "../lib/api";
import { Card, PageHeader } from "../components/ui";

const steps = [
  "git clone " + REPO_URL + ".git && cd pixelbench",
  "pip install -e \".[lpips,anthropic]\" && python -m playwright install chromium",
  "pixelbench generate --core",
  "pixelbench run --model mock/oracle --suite core",
  "pixelbench run --model anthropic/claude-opus-5-5 --max-cost 5 --allow-paid",
  "pixelbench serve",
];

export default function StaticNotice() {
  return (
    <div className="max-w-3xl">
      <PageHeader kicker="Read-only snapshot" title={<>Run benchmarks <em>on your own machine.</em></>}
        sub="This site is a static snapshot. Running models needs a browser sandbox, PyTorch and your own API keys, so the runner and settings only work in a local or Docker install." />
      <Card>
        <div className="mb-3 text-[11px] uppercase tracking-[0.08em] text-muted">Quick start</div>
        <pre className="overflow-auto rounded-sm bg-surface-2 p-4 font-mono text-[12.5px] leading-relaxed text-body">{steps.join("\n")}</pre>
        <p className="mt-4 text-[13px] text-body">Or with Docker: <code className="font-mono text-fg">docker compose up --build</code>, then open http://127.0.0.1:8000.</p>
        <a href={REPO_URL} className="mt-4 inline-block text-accent underline underline-offset-2">Source on GitHub →</a>
      </Card>
    </div>
  );
}
