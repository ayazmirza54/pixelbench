import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { Columns2, SplitSquareHorizontal, Layers, Flame, ScanSearch, ZoomIn, ZoomOut, Maximize } from "lucide-react";
import type { Mismatch } from "../lib/api";
import { Segmented, Toggle, cx } from "./ui";

export type ViewMode = "side" | "slider" | "overlay" | "heatmap" | "boxes";

interface Props {
  refSrc: string;
  candSrc?: string;
  heatSrc?: string;
  pageWidth: number; // CSS px of the viewport
  mismatches?: Mismatch[];
  refLabel?: ReactNode;
  candLabel?: ReactNode;
  initialMode?: ViewMode;
}

type Zoom = "fit" | number;

function useNatural(src?: string) {
  const [size, setSize] = useState<{ w: number; h: number } | null>(null);
  useEffect(() => {
    if (!src) return setSize(null);
    const img = new Image();
    img.onload = () => setSize({ w: img.naturalWidth, h: img.naturalHeight });
    img.src = src;
  }, [src]);
  return size;
}

function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [w, setW] = useState(0);
  useLayoutEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([e]) => setW(e.contentRect.width));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

const PANE_H = "min(72vh, 900px)";

export default function CompareViewer({ refSrc, candSrc, heatSrc, pageWidth, mismatches = [], refLabel = "Reference", candLabel = "Generated", initialMode = "slider" }: Props) {
  const [mode, setMode] = useState<ViewMode>(candSrc ? initialMode : "side");
  const [zoom, setZoom] = useState<Zoom>("fit");
  const [split, setSplit] = useState(50);
  const [opacity, setOpacity] = useState(50);
  const [diffBlend, setDiffBlend] = useState(false);
  const [boxKinds, setBoxKinds] = useState({ missing_text: true, typography: true, position: true });
  const refSize = useNatural(refSrc);
  const candSize = useNatural(candSrc);
  const [wrapRef, wrapW] = useWidth<HTMLDivElement>();

  const natW = refSize?.w ?? pageWidth;
  const paneW = mode === "side" ? (wrapW - 12) / 2 : wrapW;
  const scale = zoom === "fit" ? Math.max(0.05, (paneW - 2) / natW) : zoom;
  const dispW = natW * scale;
  const hRef = (refSize?.h ?? 0) * scale;
  const hCand = (candSize ? candSize.h * (natW / candSize.w) : 0) * scale;
  const stackH = Math.max(hRef, hCand);
  const cssToImg = natW / pageWidth;

  const step = (dir: 1 | -1) => {
    const cur = zoom === "fit" ? scale : zoom;
    const levels = [0.25, 0.33, 0.5, 0.67, 0.75, 1, 1.5, 2, 3, 4];
    const next = dir > 0 ? levels.find((l) => l > cur + 0.001) : [...levels].reverse().find((l) => l < cur - 0.001);
    if (next) setZoom(next);
  };

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-3">
        <Segmented<ViewMode>
          value={mode}
          onChange={setMode}
          options={[
            { value: "side", label: <><Columns2 size={14} /> Side by side</> },
            ...(candSrc
              ? ([
                  { value: "slider", label: <><SplitSquareHorizontal size={14} /> Slider</> },
                  { value: "overlay", label: <><Layers size={14} /> Overlay</> },
                  { value: "heatmap", label: <><Flame size={14} /> Heatmap</> },
                  { value: "boxes", label: <><ScanSearch size={14} /> Mismatches</> },
                ] as { value: ViewMode; label: ReactNode }[])
              : []),
          ]}
        />
        <div className="ml-auto flex items-center gap-1 rounded-lg border border-line bg-surface-2 p-0.5">
          <button className="flex h-7 w-7 items-center justify-center rounded-md text-muted hover:text-fg" aria-label="Zoom out" onClick={() => step(-1)}><ZoomOut size={14} /></button>
          <span className="num w-12 text-center text-xs text-muted">{Math.round(scale * 100)}%</span>
          <button className="flex h-7 w-7 items-center justify-center rounded-md text-muted hover:text-fg" aria-label="Zoom in" onClick={() => step(1)}><ZoomIn size={14} /></button>
          <button className={cx("flex h-7 items-center gap-1 rounded-md px-2 text-xs", zoom === "fit" ? "bg-surface-3 text-fg" : "text-muted hover:text-fg")} onClick={() => setZoom("fit")}><Maximize size={12} /> Fit</button>
          <button className={cx("h-7 rounded-md px-2 text-xs", zoom === 1 ? "bg-surface-3 text-fg" : "text-muted hover:text-fg")} onClick={() => setZoom(1)}>1:1</button>
        </div>
      </div>

      {mode === "overlay" && (
        <div className="flex flex-wrap items-center gap-4 text-xs text-muted">
          <label className="flex items-center gap-2">Generated opacity
            <input type="range" min={0} max={100} value={opacity} onChange={(e) => setOpacity(+e.target.value)} className="w-48" />
            <span className="num w-8">{opacity}%</span>
          </label>
          <Toggle checked={diffBlend} onChange={setDiffBlend} label="Difference blend" />
        </div>
      )}
      {mode === "boxes" && (
        <div className="flex flex-wrap items-center gap-4 text-xs">
          {([["missing_text", "Missing text", "var(--pb-bad)"], ["typography", "Typography", "var(--pb-warn)"], ["position", "Position", "var(--pb-info)"]] as const).map(([k, l, c]) => (
            <label key={k} className="flex cursor-pointer items-center gap-2 text-muted">
              <input type="checkbox" checked={boxKinds[k]} onChange={(e) => setBoxKinds({ ...boxKinds, [k]: e.target.checked })} />
              <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: c }} /> {l}
              <span className="num text-faint">{mismatches.filter((m) => m.kind === k).length}</span>
            </label>
          ))}
          <span className="text-faint">Dashed = reference position · solid = generated position</span>
        </div>
      )}

      <div ref={wrapRef} className="w-full">
        {mode === "side" ? (
          <SideBySide refSrc={refSrc} candSrc={candSrc} dispW={dispW} refLabel={refLabel} candLabel={candLabel} />
        ) : (
          <Pane label={null}>
            <div className="relative mx-auto" style={{ width: dispW, height: mode === "heatmap" ? hRef || undefined : stackH || undefined }}>
              {mode === "heatmap" && heatSrc && <img src={heatSrc} alt="Pixel difference heatmap" draggable={false} style={{ width: dispW }} className="block select-none" />}
              {mode === "slider" && candSrc && (
                <SliderStack refSrc={refSrc} candSrc={candSrc} dispW={dispW} split={split} setSplit={setSplit} refLabel={refLabel} candLabel={candLabel} />
              )}
              {mode === "overlay" && candSrc && (
                <>
                  <img src={refSrc} alt="Reference" draggable={false} style={{ width: dispW }} className="absolute left-0 top-0 block select-none" />
                  <img src={candSrc} alt="Generated" draggable={false} style={{ width: dispW, opacity: opacity / 100, mixBlendMode: diffBlend ? "difference" : "normal" }} className="absolute left-0 top-0 block select-none" />
                </>
              )}
              {mode === "boxes" && (
                <>
                  <img src={refSrc} alt="Reference with mismatches" draggable={false} style={{ width: dispW }} className="block select-none opacity-60" />
                  <svg className="pointer-events-none absolute left-0 top-0" width={dispW} height={hRef}>
                    {mismatches.filter((m) => boxKinds[m.kind]).map((m, i) => {
                      const s = scale * cssToImg;
                      const color = m.kind === "missing_text" ? "var(--pb-bad)" : m.kind === "typography" ? "var(--pb-warn)" : "var(--pb-info)";
                      const [x0, y0, x1, y1] = m.ref_box;
                      return (
                        <g key={i}>
                          <rect x={x0 * s} y={y0 * s} width={(x1 - x0) * s} height={(y1 - y0) * s} fill="none" stroke={color} strokeWidth={1.5} strokeDasharray="4 3">
                            <title>{`${m.kind}: ${m.text}`}</title>
                          </rect>
                          {m.cand_box && (
                            <>
                              <rect x={m.cand_box[0] * s} y={m.cand_box[1] * s} width={(m.cand_box[2] - m.cand_box[0]) * s} height={(m.cand_box[3] - m.cand_box[1]) * s} fill={color} fillOpacity={0.12} stroke={color} strokeWidth={1.5} />
                              <line x1={((x0 + x1) / 2) * s} y1={((y0 + y1) / 2) * s} x2={((m.cand_box[0] + m.cand_box[2]) / 2) * s} y2={((m.cand_box[1] + m.cand_box[3]) / 2) * s} stroke={color} strokeWidth={1} />
                            </>
                          )}
                        </g>
                      );
                    })}
                  </svg>
                </>
              )}
            </div>
          </Pane>
        )}
      </div>
    </div>
  );
}

function Pane({ children, label, scrollRef, onScroll }: { children: ReactNode; label: ReactNode; scrollRef?: React.Ref<HTMLDivElement>; onScroll?: () => void }) {
  return (
    <div className="min-w-0 flex-1 overflow-hidden rounded-xl border border-line">
      {label && <div className="flex h-8 items-center gap-2 border-b border-line bg-surface px-3 text-xs font-medium text-muted">{label}</div>}
      <div ref={scrollRef} onScroll={onScroll} className="checker overflow-auto" style={{ maxHeight: PANE_H }}>
        {children}
      </div>
    </div>
  );
}

function SideBySide({ refSrc, candSrc, dispW, refLabel, candLabel }: { refSrc: string; candSrc?: string; dispW: number; refLabel: ReactNode; candLabel: ReactNode }) {
  const a = useRef<HTMLDivElement>(null);
  const b = useRef<HTMLDivElement>(null);
  const lock = useRef(false);
  const [sync, setSync] = useState(true);
  const mirror = useCallback(
    (from: React.RefObject<HTMLDivElement | null>, to: React.RefObject<HTMLDivElement | null>) => () => {
      if (!sync || lock.current || !from.current || !to.current) return;
      lock.current = true;
      to.current.scrollTop = from.current.scrollTop;
      to.current.scrollLeft = from.current.scrollLeft;
      requestAnimationFrame(() => (lock.current = false));
    },
    [sync],
  );
  return (
    <div className="flex flex-col gap-2">
      <div className="flex gap-3">
        <Pane label={refLabel} scrollRef={a} onScroll={mirror(a, b)}>
          <img src={refSrc} alt="Reference screenshot" style={{ width: dispW }} className="block" draggable={false} />
        </Pane>
        {candSrc ? (
          <Pane label={candLabel} scrollRef={b} onScroll={mirror(b, a)}>
            <img src={candSrc} alt="Generated screenshot" style={{ width: dispW }} className="block" draggable={false} />
          </Pane>
        ) : null}
      </div>
      {candSrc && <div className="self-end"><Toggle checked={sync} onChange={setSync} label="Synchronized scrolling" /></div>}
    </div>
  );
}

function SliderStack({ refSrc, candSrc, dispW, split, setSplit, refLabel, candLabel }: { refSrc: string; candSrc: string; dispW: number; split: number; setSplit: (n: number) => void; refLabel: ReactNode; candLabel: ReactNode }) {
  const box = useRef<HTMLDivElement>(null);
  const dragging = useRef(false);
  const move = (clientX: number) => {
    const r = box.current?.getBoundingClientRect();
    if (!r) return;
    setSplit(Math.min(100, Math.max(0, ((clientX - r.left) / r.width) * 100)));
  };
  return (
    <div
      ref={box}
      className="absolute inset-0 cursor-ew-resize select-none"
      onPointerDown={(e) => { dragging.current = true; (e.target as HTMLElement).setPointerCapture?.(e.pointerId); move(e.clientX); }}
      onPointerMove={(e) => dragging.current && move(e.clientX)}
      onPointerUp={() => (dragging.current = false)}
      role="slider"
      aria-label="Before/after split"
      aria-valuenow={Math.round(split)}
      aria-valuemin={0}
      aria-valuemax={100}
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === "ArrowLeft") setSplit(Math.max(0, split - 2));
        if (e.key === "ArrowRight") setSplit(Math.min(100, split + 2));
      }}
    >
      <img src={candSrc} alt="Generated" draggable={false} style={{ width: dispW }} className="absolute left-0 top-0 block" />
      <img src={refSrc} alt="Reference" draggable={false} style={{ width: dispW, clipPath: `inset(0 ${100 - split}% 0 0)` }} className="absolute left-0 top-0 block" />
      <div className="absolute top-0 bottom-0 w-px bg-white shadow-[0_0_0_1px_rgba(0,0,0,.35)]" style={{ left: `${split}%` }}>
        <div className="sticky top-1/2 -ml-3.5 flex h-7 w-7 items-center justify-center rounded-full border border-white/70 bg-black/70 text-[10px] text-white">⇆</div>
      </div>
      <span className="absolute left-2 top-2 rounded bg-black/70 px-1.5 py-0.5 text-[11px] font-medium text-white">{refLabel}</span>
      <span className="absolute right-2 top-2 rounded bg-black/70 px-1.5 py-0.5 text-[11px] font-medium text-white">{candLabel}</span>
    </div>
  );
}
