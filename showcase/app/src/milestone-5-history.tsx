// The three looks the user chose from on 2026-12-25. The chosen one, 1C, is in sova/memory.tsx.
import { type ReactNode, useEffect, useRef, useState } from "react"
import "./milestone-5-history.css"

export type Entry = { id: number; time: string; said: string; did: string; names: string[]; outcome: string; undo: boolean }
export type Pick = { id: number; kind: string; words: string; picked: string }
export type HistoryState = { query: string; found: number; entries: Entry[]; picks: Pick[]; problem?: string | null }
export type HistoryMessage = { history: string; count: number; forget?: number; unpick?: number; forgetAll?: true }
export type Layout = "list" | "days" | "fold"
const STEP = 20

const PATHS = { search: "M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM15.5 15.5L20 20", bin: "M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12", close: "M6 6l12 12M18 6L6 18", down: "M7 10l5 5 5-5", alert: "M12 7v6M12 16.6v.1M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z" }
const Icon = ({ name }: { name: keyof typeof PATHS }) => <svg className="desk-icon" viewBox="0 0 24 24" aria-hidden="true"><path d={PATHS[name]} /></svg>

const dayOf = (time: string) => {
  const d = new Date(time), days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 864e5)
  return days === 0 ? "Today" : days === 1 ? "Yesterday" : d.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", ...(d.getFullYear() !== new Date().getFullYear() && { year: "numeric" }) })
}
const clock = (time: string) => new Date(time).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })
const ENDS: Record<string, string> = { declined: "You said no", stopped: "Stopped", failed: "Did not work", refused: "Not allowed", interrupted: "Interrupted", partly: "Partly done", "put off": "Not finished", started: "Working on it" }
const KINDS: Record<string, string> = { file: "File for", folder: "Folder for", app: "App for", "new spreadsheet": "New spreadsheets" }

/** A question in the place of what it is about. The first thing with the focus is the answer that deletes nothing. */
function Sure({ children, yes, onYes, onNo }: { children: ReactNode; yes: string; onYes: () => void; onNo: () => void }) {
  return (
    <div className="mem-sure" role="group" aria-label={yes} onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); onNo() } }}>
      <p>{children}</p><span><button type="button" autoFocus onClick={onNo}>Keep</button><button type="button" className="mem-yes" onClick={onYes}>{yes}</button></span>
    </div>
  )
}

function Row({ e, layout, onDelete }: { e: Entry; layout: Layout; onDelete: () => void }) {
  const [open, setOpen] = useState(false), [sure, setSure] = useState(false)
  const bin = useRef<HTMLButtonElement>(null)
  const title = e.said || e.did || "A request without words"
  const end = [ENDS[e.outcome], e.said && e.did !== ENDS[e.outcome] ? e.did : ""].filter(Boolean).join(". ")
  const files = e.names.length > 0 && <ul className="mem-names">{(layout === "fold" ? e.names : e.names.slice(0, 2)).map((n) => <li key={n}>{n}</li>)}{layout !== "fold" && e.names.length > 2 && <li>and {e.names.length - 2} more</li>}</ul>
  if (sure) return <li className="mem-row"><Sure yes="Delete" onYes={onDelete} onNo={() => { setSure(false); requestAnimationFrame(() => bin.current?.focus()) }}>Delete “{title.slice(0, 80)}”?{e.undo && " Its files stay where they are, but SOVA can then no longer undo it."}</Sure></li>
  return (
    <li className="mem-row" data-layout={layout}>
      {layout === "days" && <time dateTime={e.time}>{clock(e.time)}</time>}
      {layout === "fold"
        ? <button type="button" className="mem-open" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="down" /><span>{title}</span><time dateTime={e.time}>{dayOf(e.time)}</time></button>
        : <div className="mem-text"><p>{title}</p><small>{layout === "list" && `${dayOf(e.time)}, ${clock(e.time)}. `}{end}</small>{files}</div>}
      {layout === "fold" && open && <div className="mem-more"><small>{clock(e.time)}{end && `. ${end}`}</small>{files}<button type="button" ref={bin} onClick={() => setSure(true)}><Icon name="bin" />Delete</button></div>}
      {layout !== "fold" && <button type="button" ref={bin} className="desk-remove" title="Delete" aria-label={`Delete ${title}`} onClick={() => setSure(true)}><Icon name="bin" /></button>}
    </li>
  )
}

export function History({ state: s, send, layout }: { state: HistoryState; send: (m: HistoryMessage) => void; layout: Layout }) {
  const [query, setQuery] = useState(s.query), [count, setCount] = useState(STEP), [all, setAll] = useState(false)
  const box = useRef<HTMLInputElement>(null), first = useRef(true)
  useEffect(() => {
    if (first.current) { first.current = false; return }
    const wait = setTimeout(() => { setCount(STEP); send({ history: query, count: STEP }) }, 150)
    return () => clearTimeout(wait)
  }, [query]) // eslint-disable-line
  const erase = (what: Partial<HistoryMessage>) => { send({ history: query, count, ...what }); box.current?.focus() }
  const groups = layout === "days" && !s.query ? [...new Set(s.entries.map((e) => dayOf(e.time)))].map((day) => [day, s.entries.filter((e) => dayOf(e.time) === day)] as const) : [["", s.entries] as const]
  return (
    <div className="mem">
      <p className="mem-about">What you asked and how it ended, kept only on this computer. Requests about passwords, codes and card numbers are left out, and so is everything SOVA typed for you.</p>
      <label className="mem-search"><Icon name="search" /><span className="desk-hidden">Search the history</span>
        <input ref={box} type="text" value={query} placeholder="Search, for example: lease last month" spellCheck={false} onChange={(e) => setQuery(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape") setQuery("") }} />
        {query && <button type="button" className="desk-remove" aria-label="Clear the search" onClick={() => { setQuery(""); box.current?.focus() }}><Icon name="close" /></button>}</label>
      {s.problem && <div className="desk-problem" role="alert"><Icon name="alert" /><p>{s.problem}</p></div>}
      <p className="desk-hidden" role="status">{s.query ? `${s.found} found` : `${s.found} entries`}</p>
      {!s.entries.length && <p className="mem-none">{s.query ? "Nothing fits. Try another word, or part of a file name." : "Nothing here yet. Your next request will be the first."}</p>}
      {groups.map(([day, entries]) => entries.length > 0 && <section key={day} aria-label={day || "Entries"}>{day && <h3 className="mem-day">{day}</h3>}
        <ul className="desk-group mem-list">{entries.map((e) => <Row key={e.id} e={e} layout={layout === "days" && s.query ? "list" : layout} onDelete={() => erase({ forget: e.id })} />)}</ul></section>)}
      {s.found > s.entries.length && <button type="button" onClick={() => { setCount(count + STEP); send({ history: query, count: count + STEP }) }}>Show more ({s.found - s.entries.length})</button>}
      {!s.query && <section aria-labelledby="mem-picks"><h2 id="mem-picks">Remembered choices</h2><p>When SOVA asks again, these come first. It still asks.</p>
        {s.picks.length ? <ul className="desk-group mem-list">{s.picks.map((p) => <li className="mem-row" key={p.id}><div className="mem-text"><p>{KINDS[p.kind] ?? p.kind}{p.words && ` “${p.words}”`}</p><small>{p.picked}</small></div>
          <button type="button" className="desk-remove" title="Forget" aria-label={`Forget the choice for ${p.words || p.kind}`} onClick={() => erase({ unpick: p.id })}><Icon name="bin" /></button></li>)}</ul> : <p className="mem-none">None yet.</p>}</section>}
      {!s.query && <div className="desk-group mem-all">{all
        ? <Sure yes="Delete everything" onYes={() => { setAll(false); erase({ forgetAll: true }) }} onNo={() => setAll(false)}>Delete the whole history, all remembered choices and the technical log? Your files stay as they are, but SOVA can then undo nothing it did before.</Sure>
        : <div className="desk-row"><div className="desk-name"><h3>Delete everything</h3><small>The history, the choices and the technical log. This cannot be taken back.</small></div><button type="button" onClick={() => setAll(true)}>Delete all</button></div>}</div>}
    </div>
  )
}
