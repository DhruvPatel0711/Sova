// Ways to divide the Settings page into tabs. The user picked C with voice apart on 2027-01-01, so C draws the window itself and A and B stay as a record. The settings are the real ones from sova/desk.tsx, with made-up data behind them.
import { Tabs } from "radix-ui"
import { type ReactNode, useEffect, useRef, useState } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import "./approved.css"
import "./settings-tabs.css"
import * as AC from "@/aceternity/tabs"
import * as SH from "@/components/ui/tabs"
import { Privacy } from "@/sova/consent"
import { Bar, COLOURS, Desk, type DeskState, Icon, ROW_NAMES, type RowName, Rows, Segments, TABS } from "@/sova/desk"
import { KeyList } from "@/sova/keys"
import { History } from "@/sova/memory"
import { type Look, useDesk } from "./desk-example"

const ALL = TABS.flatMap((t) => t.rows === "keys" ? [] : t.rows)
if (ALL.length !== ROW_NAMES.length || new Set(ALL).size !== ALL.length) throw Error("A setting is missing or stands in two tabs")
const TOGETHER: [string, string][] = [["General", "Shortcut, Microphone, Before a change, Browser"], ["Access", "Folders, Apps SOVA may use"], ["Answers", "Online, Requests, Speech to text, Spoken replies, Pictures and screen, Model on this computer"], ["Keys", "Your keys, their limits, Add a key"], ["Privacy", "Privacy page, Count of online calls, Data of SOVA's browser"], ["Style", "Mode, Colour, Pill, Cursor"]]
type Way = "A" | "B" | "C"

/** The looks that were not picked. A: one row in the bar. B: a second row under Settings and History. */
function TabDesk({ way, desk: { state: s, history, send } }: { way: "A" | "B"; desk: ReturnType<typeof useDesk> }) {
  const [at, setAt] = useState(TABS[0].name), [last, setLast] = useState(TABS[0].name), [reading, setReading] = useState(false), box = useRef<HTMLDivElement>(null)
  const go = (name: string) => { setAt(name); if (name === "History") send({ history: "", count: 20 }); else setLast(name); box.current?.scrollTo(0, 0) }
  const jump = (row: RowName | "keys") => { const g = TABS.find((g) => g.rows === row || g.rows.includes(row as RowName))!; go(g.name); requestAnimationFrame(() => box.current?.querySelector<HTMLElement>(`[role=tab][data-name=${g.name}]`)?.focus()) }
  useEffect(() => { box.current?.querySelector("[role=tab][data-state=active]")?.scrollIntoView({ block: "nearest", inline: "nearest" }) }, [at])
  if (!s.answered || reading) return <Privacy first={!s.answered} agreed={s.agreed} companies={s.companies} onRules={() => {}} onAnswer={(agree) => { setReading(false); if (agree !== undefined) send({ agree }) }} />
  const old = at === "History", names = [...TABS.map((g) => g.name), ...(way === "B" ? [] : ["History"])]
  const list = <Tabs.List className="tab-list" aria-label={way === "B" ? "Settings" : "Settings and history"}>{names.map((name) => <Tabs.Trigger key={name} value={name} data-name={name} className="tab">{name}</Tabs.Trigger>)}</Tabs.List>
  return (
    <div className="desk" ref={box}><Tabs.Root value={at} onValueChange={go} className={`tabs-${way}`}>
      <Bar state={s} send={send}>{way === "A" && list}</Bar>
      <main className="desk-main">
        {s.problem && <div className="desk-problem" role="alert"><Icon name="alert" /><p>{s.problem}</p></div>}
        {way === "B" && <Segments name="Page" options={{ settings: "Settings", history: "History" }} value={old ? "history" : "settings"} onChange={(p) => go(p === "history" ? "History" : last)} />}
        {way === "B" && !old && list}
        <div className="tab-panels">
          {/* They stay there when another tab opens, so a half typed key is not lost. */}
          {TABS.map((g) => <Tabs.Content key={g.name} value={g.name} forceMount hidden={g.name !== at} className="tab-panel" tabIndex={-1}><p>{s.status === "off" ? g.off : g.on}</p>
            {g.rows === "keys" ? <KeyList state={s} send={send} /> : <Rows names={g.rows} state={s} send={send} onRead={() => setReading(true)} onGo={jump} />}</Tabs.Content>)}
          {old && (way === "B" ? <section aria-label="History">{history && <History state={history} on={s.status === "on"} send={send} />}</section>
            : <Tabs.Content value="History" className="tab-panel" tabIndex={-1}>{history && <History state={history} on={s.status === "on"} send={send} />}</Tabs.Content>)}
        </div>
      </main></Tabs.Root></div>
  )
}

const Live = ({ src }: { src: string }) => <iframe title="Live preview from 21st.dev" src={src} loading="lazy" sandbox="allow-scripts" style={{ width: "100%", height: 300, border: 0 }} />
const DEMO = ["Access", "Voice", "Models"]
const RAW: [string, string | null, ReactNode][] = [
  ["Tabs, shadcn/ui", null, <SH.Tabs key="1" defaultValue="Access" className="w-full"><SH.TabsList>{DEMO.map((t) => <SH.TabsTrigger key={t} value={t}>{t}</SH.TabsTrigger>)}</SH.TabsList>{DEMO.map((t) => <SH.TabsContent key={t} value={t}>{t}</SH.TabsContent>)}</SH.Tabs>],
  ["Animated Tabs, Aceternity", null, <div key="2" className="h-64 w-full"><AC.Tabs tabs={DEMO.map((t) => ({ title: t, value: t, content: <div className="bg-muted h-32 rounded-xl p-4">{t}</div> }))} contentClassName="mt-10" /></div>],
  ["Settings Tabbed Sections, FlexNative on 21st.dev", "https://21st.dev/@felipemenezes098/components/settings-1", <Live key="3" src="https://cdn.21st.dev/felipemenezes098/settings-1/default/bundle.1789970677195-07bb0c8b-d49b-436a-bca2-1e5f4e300ad4.html" />],
  ["Underline tabs with icons, coss on 21st.dev", "https://21st.dev/@coss.com/components/p-tabs-9", <Live key="4" src="https://cdn.21st.dev/coss.com/p-tabs-9/default/bundle.1790076720910-728a4d72-b943-415d-acc9-f6be4328ac40.html" />],
  ["Vertical tabs with icons, coss on 21st.dev", "https://21st.dev/@coss.com/components/tabs", <Live key="5" src="https://cdn.21st.dev/coss.com/tabs/vertical-with-icons/bundle.1774357976645.html" />],
  ["Vertical Icon Tabs, ReUI on 21st.dev", "https://21st.dev/@sean0205/components/c-tabs-8", <Live key="6" src="https://cdn.21st.dev/sean0205/c-tabs-8/default/bundle.1790120596631-84138bb4-ae25-437b-ac6e-47481d3bb20d.html" />],
]
const WAYS: Record<Way, [string, string]> = {
  A: ["A. One row in the bar", "Every tab is one click away, History too. The row stays in sight when you scroll."],
  B: ["B. A second row under Settings", "Closest to what you have now. Two rows take more height, and History hides the second one."],
  C: ["C. A list on the left (chosen)", "Like the settings of Windows. The names have an icon, and there is room for more. The settings get narrower."],
}
function One({ way, look, size, situation }: { way: Way; look: Look; size: { width: number; height: number }; situation: string }) {
  const desk = useDesk(look), { show } = desk
  useEffect(() => show(situation), [situation]) // eslint-disable-line
  return <section className="tab-one" id={`way-${way}`}><h2 className="text-lg font-semibold">{WAYS[way][0]}</h2><p className="text-muted-foreground mb-3">{WAYS[way][1]}</p>
    <div className="frame" style={size}>{way === "C" ? <Desk state={desk.state} history={desk.history} send={desk.send} /> : <TabDesk way={way} desk={desk} />}</div></section>
}

function Page() {
  const [colour, setColour] = useState<DeskState["colour"]>("grey"), [round, setRound] = useState(0), [narrow, setNarrow] = useState(false), [situation, setSituation] = useState("Ready to run")
  const [dark, setDark] = useState(() => matchMedia("(prefers-color-scheme: dark)").matches)
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); document.documentElement.dataset.colour = colour }, [dark, colour])
  const look = { dark, setDark, colour, setColour }
  return (
    <main className="px-5 py-6 text-[15px]">
      <div className="flex flex-wrap items-center gap-2"><h1 className="mr-auto text-2xl font-semibold">Settings in tabs: C, with voice apart</h1>
        <select className="ctl" aria-label="Situation" value={situation} onChange={(e) => setSituation(e.target.value)}>{["Ready to run", "Everything online", "SOVA is on", "No key yet", "This PC only", "Shortcut in use", "Folder is gone", "First start, no folders", "Very long names"].map((s) => <option key={s}>{s}</option>)}</select>
        <select className="ctl" aria-label="Colour" value={colour} onChange={(e) => setColour(e.target.value as DeskState["colour"])}>{Object.entries(COLOURS).map(([id, [, name]]) => <option key={id} value={id}>{name}</option>)}</select>
        <button className="ctl" aria-pressed={narrow} onClick={() => setNarrow(!narrow)}>Smallest window</button><button className="ctl" onClick={() => setRound(round + 1)}>Reset</button><button className="ctl" onClick={() => setDark(!dark)}>Light / dark</button></div>
      <p className="text-muted-foreground mt-2 max-w-prose">These are the real settings with made-up data. Do not type a real key here. Each window has the size it has on your screen. Press the tabs, or use the arrow keys.</p>
      <div className="tab-ways" key={round}>{(Object.keys(WAYS) as Way[]).map((w) => <One key={w} way={w} look={look} situation={situation} size={narrow ? { width: 404, height: 389 } : { width: 704, height: 784 }} />)}</div>
      <section className="mt-10"><h2 className="text-xl font-semibold">What is in each tab</h2><div className="pair mt-3">{([["Voice apart (chosen)", TABS.map((g) => [g.name, g.rows === "keys" ? "Your keys, their limits, Add a key" : g.rows.map((r) => NAMES[r]).join(", ")])], ["All answers together", TOGETHER]] as [string, [string, string][]][]).map(([title, tabs]) => <section className="cell tab-table" key={title}><h3>{title}</h3><dl>{tabs.map(([name, what]) => <div key={name}><dt>{name}</dt><dd>{what}</dd></div>)}</dl></section>)}</div></section>
      <section className="mt-10"><h2 className="text-xl font-semibold">The originals, untouched</h2><p className="text-muted-foreground mb-3">The 21st.dev previews need the internet. React Bits has no tabs among the parts collected here.</p>
        <div className="pair">{RAW.map(([name, url, part]) => <section className="cell" key={name}><h3>{url ? <a className="underline" href={url} target="_blank" rel="noreferrer">{name}</a> : name}</h3><div style={url ? { padding: 0 } : { padding: 16 }}>{part}</div></section>)}</div></section>
    </main>
  )
}
const NAMES: Record<RowName, string> = { folders: "Folders", apps: "Apps SOVA may use", before: "Before a change", browser: "Browser", shortcut: "Shortcut", microphone: "Microphone", online: "Online", requests: "Requests", speech: "Speech to text", spoken: "Spoken replies", pictures: "Pictures and screen", windows: "Working in apps", local: "Model on this computer", agreed: "Privacy page", calls: "Count of online calls", browsed: "Data of SOVA's browser", theme: "Mode", colour: "Colour", pill: "Pill", cursor: "Cursor" }
createRoot(document.getElementById("root")!).render(<Page />)
