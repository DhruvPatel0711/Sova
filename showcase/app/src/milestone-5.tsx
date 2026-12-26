// Candidates for Milestone 5, for the user to pick from. Example data only; nothing here is connected to SOVA.
import { useEffect, useState } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import "./approved.css"
import "@/sova/desk.css"
import AnimatedList from "@/bits/AnimatedList"
import { Timeline } from "@/aceternity/timeline"
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible"
import { Button } from "@/components/ui/button"
import { COLOURS, Logo } from "@/sova/desk"
import { START, useExample } from "./history-example"
import { History, type Layout } from "./milestone-5-history"

function Window({ layout }: { layout: Layout }) {
  const { state, send } = useExample()
  return <div className="frame" style={{ height: 640, width: "100%" }}><div className="desk"><main className="desk-main"><section><h2>History</h2><History state={state} send={send} layout={layout} /></section></main></div></div>
}

function Place({ tabs }: { tabs: boolean }) {
  const { state, send } = useExample(), [at, setAt] = useState(0)
  const settings = <section><h2>Settings</h2><div className="desk-group">{["Folders", "Apps SOVA may use", "Browser", "Shortcut", "Microphone"].map((n) => <div className="desk-row" key={n}><h3>{n}</h3></div>)}</div></section>
  const history = <section><h2>History</h2><History state={state} send={send} layout="fold" /></section>
  return (
    <div className="frame" style={{ height: 520, width: "100%" }}><div className="desk">
      <header className="desk-bar"><div><Logo /><div className="desk-status"><h1>SOVA is off</h1><p>Press Run to use it.</p></div><button type="button" className="desk-run">Run</button></div></header>
      <main className="desk-main">{tabs ? <><div className="desk-segments" role="radiogroup" aria-label="Page" style={{ "--n": 2, "--at": at } as React.CSSProperties}>{["Settings", "History"].map((n, i) => <label key={n}><input type="radio" name="place" checked={at === i} onChange={() => setAt(i)} />{n}</label>)}</div>{at ? history : settings}</> : <>{settings}{history}</>}</main>
    </div></div>
  )
}

const Live = ({ src }: { src: string }) => <iframe title="Live preview from 21st.dev" src={src} loading="lazy" sandbox="allow-scripts" style={{ width: "100%", height: 420, border: 0 }} />
const CHOICES: { id: string; name: string; why: string; layout: Layout; from: string; url: string; live: string; raw: [string, React.ReactNode] }[] = [
  { id: "1A", name: "One list", why: "Everything about an entry is in sight. Longer to scroll.", layout: "list", from: "Audit Log, 21st.dev", url: "https://21st.dev/@corr/components/audit-log", live: "https://cdn.21st.dev/corr/audit-log/default/bundle.1787190208435-bada1e39-cde7-423a-91de-e5778ee577a6.html",
    raw: ["Animated List, React Bits", <AnimatedList key="l" width={320} maxHeight={260} items={START.entries.slice(0, 6).map((e) => ({ title: e.said || e.did, description: e.did }))} />] },
  { id: "1B", name: "Grouped by day", why: "Easy to see what you did on a day. While you search, it is one list.", layout: "days", from: "Activity Timeline, 21st.dev", url: "https://21st.dev/@olewandowski1/components/timeline-3", live: "https://cdn.21st.dev/7ovr/timeline-3/default/bundle.1789968931098-69c41f2e-b623-4ef3-b00a-236b60b8e1a2.html",
    raw: ["Timeline, Aceternity", <div key="t" className="h-[300px] w-full overflow-auto"><Timeline data={["Today", "Yesterday"].map((title) => ({ title, content: <p className="pb-10">rename the gift list to Presents 2026</p> }))} /></div>] },
  { id: "1C", name: "Short lines that open", why: "Calmest, and most entries at once. One more click to see files or delete.", layout: "fold", from: "Thread List, 21st.dev", url: "https://21st.dev/@aadixc0de/components/thread-list", live: "https://cdn.21st.dev/aadixc0de/thread-list/default/bundle.1794609955612-5bc55778-4d99-4811-a28a-f7ae77feaa26.html",
    raw: ["Collapsible, shadcn/ui", <Collapsible key="c" className="grid w-full gap-2"><p>rename the gift list</p><CollapsibleContent className="grid gap-2"><p>Now at Documents\Presents 2026.docx</p></CollapsibleContent><CollapsibleTrigger asChild><Button variant="outline" size="sm">Show or hide</Button></CollapsibleTrigger></Collapsible>] },
]

function Page() {
  const [colour, setColour] = useState("grey"), [round, setRound] = useState(0)
  const [dark, setDark] = useState(() => matchMedia("(prefers-color-scheme: dark)").matches)
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); document.documentElement.dataset.colour = colour }, [dark, colour])
  return (
    <main className="mx-auto max-w-[1500px] px-4 py-6 text-[15px]">
      <div className="flex flex-wrap items-center gap-2"><h1 className="mr-auto text-2xl font-semibold">Milestone 5: choose the history</h1><select className="ctl" aria-label="Colour" value={colour} onChange={(e) => setColour(e.target.value)}>{Object.entries(COLOURS).map(([id, [, name]]) => <option key={id} value={id}>{name}</option>)}</select><button className="ctl" onClick={() => setRound(round + 1)}>Reset</button><button className="ctl" onClick={() => setDark(!dark)}>Light / dark</button></div>
      <p className="text-muted-foreground mt-2 max-w-prose">Made-up entries. Search, open and delete all work here, and nothing is connected. The parts they are based on are at the end, untouched.</p>
      <section className="mt-8" key={round}><h2 className="text-xl font-semibold">1. How the history looks</h2>
        <div className="pair mt-3" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 420px), 1fr))" }}>{CHOICES.map((c) => <section className="cell" key={c.id}><h3>{c.id}. {c.name}</h3><p className="text-muted-foreground px-4 pt-3" style={{ minHeight: 52 }}>{c.why}</p><div style={{ padding: 12 }}><Window layout={c.layout} /></div></section>)}</div></section>
      <section className="mt-10" key={`p${round}`}><h2 className="text-xl font-semibold">2. Where it is in the SOVA window</h2>
        <div className="pair mt-3"><section className="cell"><h3>2A. A page of its own</h3><p className="text-muted-foreground px-4 pt-3">Settings stay short. One click to switch.</p><div style={{ padding: 12 }}><Place tabs /></div></section>
          <section className="cell"><h3>2B. Under Settings</h3><p className="text-muted-foreground px-4 pt-3">Still one page, but a long one.</p><div style={{ padding: 12 }}><Place tabs={false} /></div></section></div></section>
      <section className="mt-10"><h2 className="text-xl font-semibold">The originals, untouched</h2><p className="text-muted-foreground mb-3">The 21st.dev previews need the internet.</p>
        <div className="pair" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 420px), 1fr))" }}>{CHOICES.map((c) => <section className="cell" key={c.id}><h3>For {c.id}: <a className="underline" href={c.url} target="_blank" rel="noreferrer">{c.from}</a></h3><div style={{ padding: 0 }}><Live src={c.live} /></div><h3 className="border-t">{c.raw[0]}</h3><div>{c.raw[1]}</div></section>)}</div></section>
    </main>
  )
}
createRoot(document.getElementById("root")!).render(<Page />)
