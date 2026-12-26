import { Component, useEffect, useRef, useState, type ReactNode } from "react";
import { SLOTS, Toasts, type Cell } from "./demos";

const LIBS = [["shadcn", "shadcn/ui"], ["aceternity", "Aceternity"], ["bits", "React Bits"]] as const;
const ctl = "rounded-md border px-3 py-1.5 text-sm font-medium active:scale-[.97] transition-transform duration-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-foreground";
const saved = (): string[] => { try { return JSON.parse(localStorage.getItem("sova-keep") || "[]"); } catch { return []; } };

class Guard extends Component<{ children: ReactNode }, { bad?: string }> {
  state: { bad?: string } = {};
  static getDerivedStateFromError(e: Error) { return { bad: e.message }; }
  render() { return this.state.bad ? <p role="alert" data-broken>Could not run: {this.state.bad}</p> : this.props.children; }
}

function Demo({ cell, id, kept, onKeep }: { cell: Cell; id: string; kept: boolean; onKeep: () => void }) {
  const [run, setRun] = useState(0), [seen, setSeen] = useState(false), ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const o = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setSeen(true); o.disconnect(); } }, { rootMargin: "80px" });
    o.observe(ref.current!);
    return () => o.disconnect();
  }, []);
  return (
    <article ref={ref} data-demo={id} className={`flex min-w-0 flex-col rounded-xl border ${kept ? "border-foreground ring-1 ring-foreground" : ""}`}>
      <div className="flex flex-wrap items-center gap-2 border-b p-3">
        <h3 className="mr-auto text-sm font-semibold">{cell.name}</h3>
        <button className={ctl} onClick={() => setRun(run + 1)} aria-label={`Replay ${cell.name}`}>Replay</button>
        <button className={`${ctl} ${kept ? "bg-foreground text-background" : ""}`} aria-pressed={kept} onClick={onKeep} aria-label={`Keep ${cell.name}`}>{kept ? "Kept" : "Keep"}</button>
      </div>
      {(cell.warn || cell.night) && <p className="border-b px-3 py-2 text-sm">{cell.warn ?? "Made for dark backgrounds only"}</p>}
      <div data-stage onClickCapture={(e) => { if ((e.target as Element).closest?.("a")) e.preventDefault(); }} className={`relative flex flex-1 items-center justify-center ${cell.box ? "overflow-hidden [transform:translateZ(0)]" : "p-5"} ${cell.night ? "dark rounded-b-xl bg-neutral-950 text-white" : ""} ${cell.tall ? "min-h-[380px]" : "min-h-[200px]"}`}>
        {seen && <Guard key={run}>{cell.render()}</Guard>}
      </div>
    </article>
  );
}

export default function App() {
  const [dark, setDark] = useState(() => matchMedia("(prefers-color-scheme: dark)").matches);
  const [keep, setKeep] = useState(saved), [note, setNote] = useState("");
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); }, [dark]);
  useEffect(() => { try { localStorage.setItem("sova-keep", JSON.stringify(keep)); } catch {} }, [keep]);
  const list = keep.length ? `Keep: ${keep.join(", ")}` : "";
  const copy = async () => {
    if (!list) return setNote("Press Keep on something first");
    try { await navigator.clipboard.writeText(list); setNote("Copied. Paste it to Claude."); } catch { setNote(list); }
  };
  return (
    <>
      <header className="sticky top-0 z-[200] flex flex-wrap items-center gap-3 border-b bg-background px-6 py-3">
        <h1 className="mr-auto text-lg font-semibold">SOVA raw components</h1>
        <p aria-live="polite" className="text-sm">{note || `${keep.length} kept`}</p>
        <button className={ctl} onClick={copy}>Copy my picks</button>
        <button className={ctl} onClick={() => { setKeep([]); setNote(""); }}>Clear</button>
        <button className={ctl} onClick={() => setDark(!dark)}>{dark ? "Show light" : "Show dark"}</button>
      </header>
      <main className="mx-auto grid max-w-[1600px] gap-12 p-6 pb-40">
        {SLOTS.map((s) => (
          <section key={s.id} id={s.id} aria-labelledby={`${s.id}-t`}>
            <h2 id={`${s.id}-t`} className="text-xl font-semibold">{s.name}</h2>
            <p className="mb-4 text-muted-foreground">{s.use}</p>
            <div className="grid gap-4 lg:grid-cols-3">
              {LIBS.map(([k, label]) => (
                <div key={k} className="flex min-w-0 flex-col gap-4">
                  <p className="text-sm font-medium text-muted-foreground">{label}</p>
                  {s[k].map((cell) => { const id = `${s.name} / ${cell.name}`; return <Demo key={id} id={id} cell={cell} kept={keep.includes(id)} onKeep={() => { setNote(""); setKeep((v) => (v.includes(id) ? v.filter((x) => x !== id) : [...v, id])); }} />; })}
                  {!s[k].length && <p className="rounded-xl border border-dashed p-5 text-sm text-muted-foreground">{k === "aceternity" && s.paid ? `${s.paid} would fit, but it is paid.` : "No good match in this library."}</p>}
                </div>
              ))}
            </div>
          </section>
        ))}
      </main>
      <Toasts />
    </>
  );
}
