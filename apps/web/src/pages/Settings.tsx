import { useState } from "react";
import { KeyRound, Check, X } from "lucide-react";
import { api, useApi, type Settings } from "../lib/api";
import { useTheme } from "../components/Layout";
import { Button, Card, ErrorNote, Input, PageHeader, SectionTitle, Segmented } from "../components/ui";

export default function SettingsPage() {
  const { data, reload } = useApi<Settings>("/api/settings");
  const { theme, set } = useTheme();
  const [token, setToken] = useState(() => localStorage.getItem("pb-admin-token") ?? "");
  const [maxCost, setMaxCost] = useState(() => localStorage.getItem("pb-default-max-cost") ?? "");
  const [saved, setSaved] = useState<string | null>(null);
  return (
    <div className="max-w-4xl">
      <PageHeader kicker="Settings" title="Providers, keys and limits" sub="API keys are stored by the local API server (data/secrets.json, git-ignored) or read from environment variables. They are never sent back to the browser." />
      <div className="flex flex-col gap-6">
        <Card>
          <SectionTitle>Providers</SectionTitle>
          <div className="flex flex-col">
            {data?.providers.map((p) => <ProviderRow key={p.name} p={p} onSaved={reload} />)}
          </div>
          <p className="mt-4 text-xs text-faint">Environment variables take precedence over keys saved here. Anthropic can also use an <code className="font-mono">ant auth login</code> profile when no key is set.</p>
        </Card>
        <Card>
          <SectionTitle>Execution limits</SectionTitle>
          <div className="grid gap-4 md:grid-cols-2">
            <Input label="Default hard spending limit for new runs (USD)" value={maxCost} onChange={(e) => setMaxCost(e.target.value)} placeholder="e.g. 5" hint="Pre-fills the runner. Paid runs always require a limit." />
            <div className="text-sm text-muted">
              <div className="text-xs font-medium">Server limits</div>
              <div className="mt-2">Max parallel runs: <span className="num text-fg">{data?.max_parallel_runs}</span></div>
              <div>Render timeout: <span className="num text-fg">20s</span> · HTML limit: <span className="num text-fg">2 MB</span></div>
            </div>
          </div>
          <Button className="mt-4" size="sm" onClick={() => { localStorage.setItem("pb-default-max-cost", maxCost); setSaved("limits"); }}>Save</Button>
          {saved === "limits" && <span className="ml-3 text-xs text-good">Saved</span>}
        </Card>
        <Card>
          <SectionTitle>Admin token</SectionTitle>
          <p className="mb-3 text-sm text-muted">
            {data?.admin_token_required ? "This server requires an admin token (PIXELBENCH_ADMIN_TOKEN) for starting runs, saving keys and verifying results." : "No admin token is configured on this server — anyone who can reach it can start runs. Set PIXELBENCH_ADMIN_TOKEN before exposing it beyond localhost."}
          </p>
          <div className="flex gap-2">
            <Input type="password" value={token} onChange={(e) => setToken(e.target.value)} placeholder="X-PixelBench-Token" className="max-w-sm" />
            <Button size="md" onClick={() => { localStorage.setItem("pb-admin-token", token); setSaved("token"); }}>Save in this browser</Button>
          </div>
          {saved === "token" && <span className="mt-2 block text-xs text-good">Saved</span>}
        </Card>
        <Card>
          <SectionTitle>Theme</SectionTitle>
          <Segmented value={(localStorage.getItem("pb-theme") as "dark" | "light" | "system") ?? theme} onChange={(v) => set(v as "dark" | "light" | "system")} options={[{ value: "dark", label: "Dark" }, { value: "light", label: "Light" }, { value: "system", label: "System" }]} />
        </Card>
      </div>
    </div>
  );
}

function ProviderRow({ p, onSaved }: { p: Settings["providers"][number]; onSaved: () => void }) {
  const [v, setV] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const save = async (value: string | null) => {
    setErr(null);
    try { await api("/api/settings/keys", { method: "POST", body: JSON.stringify({ name: p.key_env, value }) }); setV(""); onSaved(); }
    catch (e) { setErr(e instanceof Error ? e.message : String(e)); }
  };
  return (
    <div className="grid items-center gap-3 border-b border-line py-3 last:border-0 md:grid-cols-[180px_1fr_auto]">
      <div>
        <div className="font-medium">{p.name}</div>
        <div className="text-xs text-muted">{p.description}</div>
      </div>
      {p.key_env ? (
        <div className="flex items-center gap-2">
          <KeyRound size={14} className="text-faint" />
          <Input type="password" value={v} onChange={(e) => setV(e.target.value)} placeholder={p.key_present ? `${p.key_env} is set (hidden)` : p.key_env} autoComplete="off" />
          <Button size="sm" disabled={!v} onClick={() => save(v)}>Save</Button>
          {p.key_present && <Button size="sm" variant="ghost" onClick={() => save(null)}>Remove</Button>}
        </div>
      ) : (
        <div className="text-xs text-faint">{p.is_mock ? "No key needed — no API calls are made." : "No key needed."}</div>
      )}
      <div className="flex items-center gap-1.5 text-xs">{p.configured ? <><Check size={14} className="text-good" /> ready</> : <><X size={14} className="text-bad" /> missing key</>}</div>
      {err && <div className="md:col-span-3"><ErrorNote error={err} /></div>}
    </div>
  );
}
