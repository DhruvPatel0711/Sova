// Candidates for Milestone 9, for the user to pick from. Example data only; nothing here is connected to SOVA.
import { DropdownMenu as Menu } from "radix-ui"
import { type CSSProperties, type ReactNode, useEffect, useRef, useState } from "react"
import { createRoot } from "react-dom/client"
import "./index.css"
import "./approved.css"
import "@/sova/desk.css"
import "@/sova/memory.css"
import "./milestone-9.css"
import { PlaceholdersAndVanishInput } from "@/aceternity/placeholders-and-vanish-input"
import PromptBar from "@/bits/PromptBar"
import SwipeRow from "@/bits/SwipeRow"
import { Button } from "@/components/ui/button"
import * as DM from "@/components/ui/dropdown-menu"
import { InputGroup, InputGroupAddon, InputGroupButton, InputGroupInput } from "@/components/ui/input-group"
import { COLOURS, Logo } from "@/sova/desk"
import type { Entry } from "@/sova/memory"
import { START } from "./history-example"

const PATHS = { send: "M12 19V6M6 11.5L12 5.5l6 6", pen: "M5 19l1-4L16.5 4.5l3 3L9 18zM14.5 6.5l3 3", again: "M5 12a7 7 0 1 0 2.2-5.1M5 4.5V8h3.5", back: "M9 7L4.5 11.5 9 16M5 11.5h9a5 5 0 0 1 0 10h-2", bin: "M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12", more: "M6 12h.01M12 12h.01M18 12h.01", down: "M7 10l5 5 5-5" }
const Icon = ({ name }: { name: keyof typeof PATHS }) => <svg className="desk-icon" viewBox="0 0 24 24" aria-hidden="true" style={name === "more" ? { strokeWidth: 3 } : undefined}><path d={PATHS[name]} /></svg>
const LONG = "a_file_with_an_extremely_long_name_that_never_seems_to_end_and_has_no_spaces_v12_final.docx"
type Situation = "on" | "off" | "changing"
type Where = "bar" | "button" | "page"
type Look = "line" | "menu" | "icons"

/** One line to type a request. While SOVA cannot take it, the words stay and the line below says why. */
function AskBox({ now, start, onDone, focus }: { now: Situation; start: string; onDone: (text: string) => void; focus?: boolean }) {
  const [text, setText] = useState(start), [late, setLate] = useState(false)
  const box = useRef<HTMLInputElement>(null)
  useEffect(() => { if (start || focus) box.current?.focus() }, []) // eslint-disable-line
  const free = now === "on" && !!text.trim()
  const go = () => { if (now !== "on") setLate(true); else if (text.trim()) { onDone(text.trim()); setText("") } }
  const why = now === "off" ? "Press Run first. Your words stay here." : now === "changing" ? "SOVA is changing files now. Send this when it is done." : ""
  return (
    <div className="ask">
      <div className="ask-box"><input ref={box} type="text" aria-label="What should SOVA do?" placeholder="What should SOVA do?" maxLength={1500} spellCheck={false} autoComplete="off" value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.nativeEvent.isComposing) go() }} />
        <button type="button" className="ask-send" aria-label="Send" title="Send" aria-disabled={!free} onClick={go}><Icon name="send" /></button></div>
      <small role="status">{why && (late || text) ? why : ""}</small>
    </div>
  )
}

function Sure({ children, onYes, onNo }: { children: ReactNode; onYes: () => void; onNo: () => void }) {
  return <div className="mem-sure" role="group" aria-label="Delete" onKeyDown={(e) => { if (e.key === "Escape") onNo() }}><p>{children}</p><span><button type="button" autoFocus onClick={onNo}>Keep</button><button type="button" className="mem-yes" onClick={onYes}>Delete</button></span></div>
}

function Row({ e, look, now, onAgain, onBack, onDelete }: { e: Entry; look: Look; now: Situation; onAgain: () => void; onBack: () => void; onDelete: () => void }) {
  const [open, setOpen] = useState(false), [sure, setSure] = useState(false)
  const title = e.said || e.did
  if (sure) return <li className="mem-row"><Sure onYes={onDelete} onNo={() => setSure(false)}>Delete “{title.slice(0, 80)}”?{e.undo && " Its files stay where they are, but SOVA can then no longer undo it."}</Sure></li>
  const acts = [
    ...(e.said ? [{ name: "Ask again", icon: "again" as const, off: false, go: onAgain }] : []),
    ...(e.undo ? [{ name: "Put files back", icon: "back" as const, off: now !== "on", go: onBack }] : []),
    { name: "Delete", icon: "bin" as const, off: false, go: () => setSure(true) }]
  const head = <button type="button" className="mem-open" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="down" /><span>{title}</span><time>{new Date(e.time).toLocaleDateString("en-GB", { day: "numeric", month: "short" })}</time></button>
  return (
    <li className="mem-entry">
      {look === "line" ? head : <div className="act-row">{head}
        {look === "icons" ? acts.map((a) => <button type="button" className="act-icon" key={a.name} disabled={a.off} title={a.off ? "Press Run first" : a.name} aria-label={`${a.name}: ${title}`} onClick={a.go}><Icon name={a.icon} /></button>)
          : <Menu.Root modal={false}><Menu.Trigger asChild><button type="button" className="act-icon" aria-label={`More for ${title}`} title="More"><Icon name="more" /></button></Menu.Trigger>
            <Menu.Portal><Menu.Content className="act-menu" align="end" sideOffset={4}>{acts.map((a) => <Menu.Item key={a.name} disabled={a.off} onSelect={a.go} style={a.off ? { opacity: 0.45 } : undefined}><Icon name={a.icon} />{a.name}</Menu.Item>)}</Menu.Content></Menu.Portal></Menu.Root>}</div>}
      {open && <div className="mem-more"><small>{e.outcome === "put off" ? "Not finished. SOVA asks about it the next time you press Run." : e.did}</small>{e.names.length > 0 && <ul className="mem-names">{e.names.map((n) => <li key={n}>{n}</li>)}</ul>}
        {look === "line" && <div className="act-line">{acts.map((a) => <button type="button" key={a.name} disabled={a.off} title={a.off ? "Press Run first" : undefined} onClick={a.go}><Icon name={a.icon} />{a.name}</button>)}</div>}</div>}
    </li>
  )
}

const ENTRIES: Entry[] = [{ id: 20, time: new Date().toISOString(), said: "sort the scans by sender", did: "3 of 9 changes made", names: ["Documents\\scan_01.pdf → Documents\\Contoso\\scan_01.pdf"], outcome: "put off", undo: true }, ...START.entries.filter((e) => [10, 11, 8, 6].includes(e.id)), { id: 21, time: START.entries[8].time, said: `rename ${LONG}`, did: `Now at Documents\\${LONG}`, names: [`Documents\\${LONG}`], outcome: "done", undo: true }]

/** The SOVA window with the new parts in it. Python is simulated: a sent request becomes the newest entry. */
function Window({ where, look, now }: { where: Where; look: Look; now: Situation }) {
  const [entries, setEntries] = useState(ENTRIES), [page, setPage] = useState(where === "page" ? 0 : 1), [open, setOpen] = useState(false)
  const [again, setAgain] = useState({ text: "", n: 0 }), [note, setNote] = useState("")
  const say = (text: string) => setNote(text)
  const sent = (text: string) => { setEntries((l) => [{ id: Date.now(), time: new Date().toISOString(), said: text, did: "Working on it", names: [], outcome: "started", undo: false }, ...l]); say("Sent. The pill at the top of the screen takes over."); setOpen(false); if (where === "page") setPage(2) }
  const box = <AskBox key={again.n} now={now} start={again.text} focus={open} onDone={sent} />
  const pages = where === "page" ? ["Ask", "Settings", "History"] : ["Settings", "History"]
  const at = pages[page]
  return (
    <div className="frame" style={{ height: 600, width: "100%" }}><div className="desk">
      <header className="desk-bar"><div><Logo /><div className="desk-status"><h1>{now === "off" ? "SOVA is off" : "SOVA is on"}</h1><p>{now === "off" ? "Press Run to use it." : now === "changing" ? "Moving 4 of 8" : "Hold Ctrl + Shift + Space to talk."}</p></div>
        {where === "button" && <button type="button" aria-expanded={open} onClick={() => { setAgain({ text: "", n: again.n + 1 }); setOpen(!open) }}><Icon name="pen" />Type</button>}
        <button type="button" className="desk-run" data-on={now !== "off" || undefined}>{now === "off" ? "Run" : "Stop"}</button></div>
        {(where === "bar" || where === "button" && open) && <div className={where === "bar" ? "ask-place" : "ask-place ask-enter"}>{box}</div>}</header>
      <main className="desk-main">
        <div className="desk-segments" role="radiogroup" aria-label="Page" style={{ "--n": pages.length, "--at": page } as CSSProperties}>{pages.map((n, i) => <label key={n}><input type="radio" name={`page-${where}-${look}`} checked={page === i} onChange={() => setPage(i)} />{n}</label>)}</div>
        {note && <p role="status" style={{ color: "var(--c-quiet)" }}>{note}</p>}
        {at === "Ask" && <section><h2>What should SOVA do?</h2>{box}<p style={{ color: "var(--c-quiet)" }}>For example: rename my photos by the date they were taken.</p></section>}
        {at === "Settings" && <section><h2>Settings</h2><div className="desk-group">
          <div className="desk-row"><div className="desk-name"><h3>Gemini</h3><small>Your requests and folder names go to Google.</small></div></div>
          <label className="desk-row"><span className="desk-name"><h3>Model on this computer</h3><small>It answers when Gemini is off or does not answer. SOVA was tested only with the first one.</small></span><select defaultValue="a"><option value="a">qwen3:4b-instruct</option><option>qwen2.5-coder:7b</option></select></label></div></section>}
        {at === "History" && <section><h2>History</h2><div className="mem"><ul className="desk-group mem-list">{entries.map((e) => <Row key={e.id} e={e} look={look} now={now}
          onAgain={() => { setAgain({ text: e.said, n: again.n + 1 }); setOpen(true); say("Your words are in the box. Change them, or press Enter."); if (where === "page") setPage(0) }}
          onBack={() => say("The pill now shows a card with every file that goes back, and waits for your click.")}
          onDelete={() => setEntries((l) => l.filter((x) => x.id !== e.id))} />)}</ul></div></section>}
      </main>
    </div></div>
  )
}

const Live = ({ src }: { src: string }) => <iframe title="Live preview from 21st.dev" src={src} loading="lazy" sandbox="allow-scripts" style={{ width: "100%", height: 340, border: 0 }} />
const Cell = ({ name, why, children }: { name: string; why: string; children: ReactNode }) => <section className="cell"><h3>{name}</h3><p className="text-muted-foreground px-4 pt-3" style={{ minHeight: 60 }}>{why}</p><div style={{ padding: 12 }}>{children}</div></section>
const THREE = { gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 420px), 1fr))" }
const RAW: [string, string | null, ReactNode][] = [
  ["Input Group, shadcn/ui", null, <InputGroup key="1"><InputGroupInput placeholder="What should SOVA do?" /><InputGroupAddon align="inline-end"><InputGroupButton>Send</InputGroupButton></InputGroupAddon></InputGroup>],
  ["Placeholders And Vanish Input, Aceternity", null, <PlaceholdersAndVanishInput key="2" placeholders={["Tidy my Downloads", "Which files are largest?"]} onChange={() => {}} onSubmit={(e) => e.preventDefault()} />],
  ["Prompt Bar, React Bits", null, <div key="3" className="flex h-72 w-full items-end justify-center"><PromptBar width={340} placeholder="Ask SOVA" /></div>],
  ["Prompt Input, Tinkerers Labs on 21st.dev", "https://21st.dev/@tinkerers-labs/components/prompt-input", <Live key="4" src="https://cdn.21st.dev/tinkerers-labs/prompt-input/default/bundle.1790357269214-9e3c1f4a-c0f2-459e-a111-e1d9f668fc81.html" />],
  ["Dropdown Menu, shadcn/ui", null, <DM.DropdownMenu key="5"><DM.DropdownMenuTrigger asChild><Button variant="outline">More</Button></DM.DropdownMenuTrigger><DM.DropdownMenuContent><DM.DropdownMenuItem>Ask again</DM.DropdownMenuItem><DM.DropdownMenuItem>Put files back</DM.DropdownMenuItem><DM.DropdownMenuSeparator /><DM.DropdownMenuItem>Delete</DM.DropdownMenuItem></DM.DropdownMenuContent></DM.DropdownMenu>],
  ["Swipe Row, React Bits", null, <div key="6" className="w-full"><SwipeRow label="Tidy Downloads" actions={[{ id: "again", label: "Again" }, { id: "delete", label: "Delete" }]}>Tidy Downloads</SwipeRow></div>],
  ["Table Row Actions, FlexNative on 21st.dev", "https://21st.dev/@felipemenezes098/components/table-row-actions", <Live key="7" src="https://cdn.21st.dev/felipemenezes098/table-row-actions/default/bundle.1785551402693-666b9d2c-7271-4f82-84a6-cc8e8a613341.html" />],
  ["Item Action List, ReUI on 21st.dev", "https://21st.dev/@sean0205/components/item-action-list", <Live key="8" src="https://cdn.21st.dev/sean0205/item-action-list/default/bundle.1789959129774-b6a37e99-be31-4b89-88a7-006b62a83d48.html" />],
]

function Page() {
  const [colour, setColour] = useState("grey"), [round, setRound] = useState(0), [now, setNow] = useState<Situation>("on")
  const [dark, setDark] = useState(() => matchMedia("(prefers-color-scheme: dark)").matches)
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); document.documentElement.dataset.colour = colour }, [dark, colour])
  return (
    <main className="mx-auto max-w-[1500px] px-4 py-6 text-[15px]">
      <div className="flex flex-wrap items-center gap-2"><h1 className="mr-auto text-2xl font-semibold">Milestone 9: chosen on 30 December 2026</h1>
        <select className="ctl" aria-label="Situation" value={now} onChange={(e) => setNow(e.target.value as Situation)}><option value="on">SOVA is on</option><option value="off">SOVA is off</option><option value="changing">SOVA is changing files</option></select>
        <select className="ctl" aria-label="Colour" value={colour} onChange={(e) => setColour(e.target.value)}>{Object.entries(COLOURS).map(([id, [, name]]) => <option key={id} value={id}>{name}</option>)}</select>
        <button className="ctl" onClick={() => setRound(round + 1)}>Reset</button><button className="ctl" onClick={() => setDark(!dark)}>Light / dark</button></div>
      <p className="text-muted-foreground mt-2 max-w-prose">The user chose 2A and no request box: the pill and its shortcut are the place to type. The rest stays here as a record. Made-up data, and nothing is connected. Type, send, open an entry and try its buttons. The parts they are based on are at the end, untouched.</p>
      <section className="mt-8" key={round}><h2 className="text-xl font-semibold">1. Where you type a request in the SOVA window: none of these, the pill does it</h2>
        <div className="pair mt-3" style={THREE}>
          <Cell name="1A. Always in the bar" why="In sight on every page, one click less. The bar gets taller."><Window where="bar" look="line" now={now} /></Cell>
          <Cell name="1B. A button that opens it" why="Calmest. The box is there only when you want it."><Window where="button" look="line" now={now} /></Cell>
          <Cell name="1C. A page of its own" why="Most room, but you leave the page you are on."><Window where="page" look="line" now={now} /></Cell></div></section>
      <section className="mt-10" key={`e${round}`}><h2 className="text-xl font-semibold">2. What you can do with an entry: 2A</h2>
        <div className="pair mt-3" style={THREE}>
          <Cell name="2A. Buttons inside the open entry (chosen)" why="The list stays as calm as it is now. Open an entry to see them."><Window where="bar" look="line" now={now} /></Cell>
          <Cell name="2B. A menu on each line" why="No need to open the entry. One more button on every line."><Window where="bar" look="menu" now={now} /></Cell>
          <Cell name="2C. Small buttons on each line" why="Fastest, one click. Busiest, and long requests get less room."><Window where="bar" look="icons" now={now} /></Cell></div></section>
      <section className="mt-10"><h2 className="text-xl font-semibold">The originals, untouched</h2><p className="text-muted-foreground mb-3">The 21st.dev previews need the internet. Aceternity has no match for the actions of an entry.</p>
        <div className="pair" style={THREE}>{RAW.map(([name, url, part]) => <section className="cell" key={name}><h3>{url ? <a className="underline" href={url} target="_blank" rel="noreferrer">{name}</a> : name}</h3><div style={url ? { padding: 0 } : undefined}>{part}</div></section>)}</div></section>
    </main>
  )
}
createRoot(document.getElementById("root")!).render(<Page />)
