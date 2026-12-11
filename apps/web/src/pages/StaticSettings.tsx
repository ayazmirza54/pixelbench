import { Link } from "react-router-dom";
import { REPO_URL } from "../lib/api";
import { Card, PageHeader, SectionTitle } from "../components/ui";

// Static (production) Settings: nothing can be stored on a static site, so this explains bring-your-own-key.
const PROVIDERS = [
  { name: "openrouter", env: "OPENROUTER_API_KEY", url: "https://openrouter.ai/keys", note: "Many models, including free ':free' variants (still need a key)." },
  { name: "anthropic", env: "ANTHROPIC_API_KEY", url: "https://console.anthropic.com/settings/keys", note: "Claude models via the official SDK." },
  { name: "openai", env: "OPENAI_API_KEY", url: "https://platform.openai.com/api-keys", note: "Set --price-in/--price-out for cost limits." },
  { name: "gemini", env: "GEMINI_API_KEY", url: "https://aistudio.google.com/apikey", note: "Google Gemini models." },
  { name: "ollama", env: null, url: "https://ollama.com", note: "Local models, no key, no cost." },
  { name: "mock", env: null, url: null, note: "Deterministic adapters for testing the harness." },
];

// shortcut: snapshot of OpenRouter's free vision models on 2026-12-11; availability changes often.
const FREE_MODELS = [
  "meta/muse-ember-1.1:free",
  "google/gemma-4-31b-it:free",
  "google/gemma-4-26b-a4b-it:free",
  "nvidia/nemotron-3.5-super-vl:free",
  "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",
];

const Code = ({ children }: { children: string }) => (
  <pre className="overflow-auto rounded-sm bg-surface-2 p-3 font-mono text-[12.5px] leading-relaxed text-body">{children}</pre>
);

export default function StaticSettings() {
  return (
    <div className="max-w-4xl">
      <PageHeader kicker="Settings" title={<>Bring <em>your own key.</em></>}
        sub="This site is a read-only snapshot, so it never asks for or stores API keys. Keys live only on your own machine, in an environment variable or the local app's Settings page." />
      <div className="flex flex-col gap-6">
        <Card>
          <SectionTitle>Supported providers</SectionTitle>
          {PROVIDERS.map((p) => (
            <div key={p.name} className="grid gap-2 border-b border-line py-3 last:border-0 md:grid-cols-[150px_220px_1fr]">
              <div className="text-fg">{p.name}</div>
              <div className="font-mono text-[12.5px] text-muted">{p.env ?? "no key needed"}</div>
              <div className="text-[13px] text-body">
                {p.note}{" "}
                {p.url && <a href={p.url} target="_blank" rel="noreferrer" className="text-accent underline underline-offset-2">Get a key →</a>}
              </div>
            </div>
          ))}
        </Card>
        <Card>
          <SectionTitle sub="Free to use, but OpenRouter still requires an API key. Free tiers are often rate-limited.">Free OpenRouter models that accept images</SectionTitle>
          <ul className="flex flex-col gap-1 font-mono text-[12.5px] text-body">
            {FREE_MODELS.map((m) => <li key={m}>openrouter/{m}</li>)}
          </ul>
        </Card>
        <Card>
          <SectionTitle>Set a key and run</SectionTitle>
          <p className="mb-2 text-[13px] text-body">Install (see <a href={REPO_URL} className="text-accent underline underline-offset-2">GitHub</a>), then set your key in PowerShell:</p>
          <Code>{`$env:OPENROUTER_API_KEY = "your-key"`}</Code>
          <p className="my-2 text-[13px] text-body">Run a free model on the full core suite:</p>
          <Code>{"pixelbench run --model openrouter/meta/muse-ember-1.1:free --suite core --concurrency 1"}</Code>
          <p className="my-2 text-[13px] text-body">Or use the local web app, which has a Settings page that saves keys on your machine:</p>
          <Code>{"pixelbench serve   # http://127.0.0.1:8000/settings"}</Code>
          <p className="mt-3 text-[13px] text-body">Paid models need <code className="font-mono text-fg">--allow-paid</code> and a hard <code className="font-mono text-fg">--max-cost</code>. More in the <Link to="/methodology" className="text-accent underline underline-offset-2">methodology</Link>.</p>
        </Card>
      </div>
    </div>
  );
}
