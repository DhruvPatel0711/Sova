// The history in the SOVA window: search it, open an entry, delete one or all. It decides nothing: Python sends the entries and does the deleting.
import { type ReactNode, useEffect, useRef, useState } from "react"
import "./memory.css"

export type Entry = { id: number; time: string; said: string; did: string; names: string[]; outcome: string; undo: boolean }
export type Pick = { id: number; kind: string; words: string; picked: string }
export type HistoryState = { query: string; found: number; entries: Entry[]; picks: Pick[]; problem?: string | null }
export type HistoryMessage = { history: string; count: number; forget?: number; unpick?: number; forgetAll?: true; again?: number; back?: number }
const STEP = 20

const PATHS = { search: "M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.5 0 0 0 0-13zM15.5 15.5L20 20", bin: "M5 7h14M10 7V5h4v2M7 7l1 12h8l1-12", close: "M6 6l12 12M18 6L6 18", again: "M5 12a7 7 0 1 0 2.2-5.1M5 4.5V8h3.5", back: "M9 7L4.5 11.5 9 16M5 11.5h9a5 5 0 0 1 0 10h-2", down: "M7 10l5 5 5-5", alert: "M12 7v6M12 16.6v.1M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z" }
const Icon = ({ name }: { name: keyof typeof PATHS }) => <svg className="desk-icon" viewBox="0 0 24 24" aria-hidden="true"><path d={PATHS[name]} /></svg>

const dayOf = (time: string) => {
  const d = new Date(time), days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 864e5)
  return days === 0 ? "Today" : days === 1 ? "Yesterday" : d.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", ...(d.getFullYear() !== new Date().getFullYear() && { year: "numeric" }) })
}
const short = (time: string) => /day$/.test(dayOf(time)) ? dayOf(time) : new Date(time).toLocaleDateString("en-GB", { day: "numeric", month: "short", ...(new Date(time).getFullYear() !== new Date().getFullYear() && { year: "numeric" }) })
const clock = (time: string) => new Date(time).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })
const ENDS: Record<string, string> = { declined: "You said no", stopped: "Stopped", failed: "Did not work", refused: "Not allowed", interrupted: "Interrupted", partly: "Partly done", "put off": "Not finished. SOVA asks about it the next time you press Run", started: "Working on it" }
const KINDS: Record<string, string> = { file: "File for", folder: "Folder for", app: "App for", "new spreadsheet": "New spreadsheets" }

/** A question in the place of what it is about. The first thing with the focus is the answer that deletes nothing. */
function Sure({ children, yes, onYes, onNo }: { children: ReactNode; yes: string; onYes: () => void; onNo: () => void }) {
  return (
    <div className="mem-sure" role="group" aria-label={yes} onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); onNo() } }}>
      <p>{children}</p><span><button type="button" autoFocus onClick={onNo}>Keep</button><button type="button" className="mem-yes" onClick={onYes}>{yes}</button></span>
    </div>
  )
}

function Row({ e, on, onAgain, onBack, onDelete }: { e: Entry; on: boolean; onAgain: () => void; onBack: () => void; onDelete: () => void }) {
  const [open, setOpen] = useState(false), [sure, setSure] = useState(false)
  const bin = useRef<HTMLButtonElement>(null)
  const title = e.said || e.did || "A request without words"
  const end = [`${dayOf(e.time)}, ${clock(e.time)}`, ENDS[e.outcome], e.said && e.did !== ENDS[e.outcome] ? e.did : ""].filter(Boolean).join(". ")
  if (sure) return <li className="mem-row"><Sure yes="Delete" onYes={onDelete} onNo={() => { setSure(false); requestAnimationFrame(() => bin.current?.focus()) }}>Delete “{title.length > 80 ? `${title.slice(0, 80)}…` : title}”?{e.undo && " Its files stay where they are, but SOVA can then no longer undo it."}</Sure></li>
  return (
    <li className="mem-entry">
      <button type="button" className="mem-open" aria-expanded={open} onClick={() => setOpen(!open)}><Icon name="down" /><span>{title}</span><time dateTime={e.time}>{short(e.time)}</time></button>
      {open && <div className="mem-more"><small>{end}</small>{e.names.length > 0 && <ul className="mem-names">{e.names.map((n, i) => <li key={i}>{n}</li>)}</ul>}
        <div className="mem-acts">
          {e.said && <button type="button" disabled={!on} title="Opens the pill with these words. You can change them first" onClick={onAgain}><Icon name="again" />Ask again</button>}
          {e.undo && <button type="button" disabled={!on} onClick={onBack}><Icon name="back" />Put files back</button>}
          <button type="button" ref={bin} onClick={() => setSure(true)}><Icon name="bin" />Delete</button></div>
        {!on && (e.said || e.undo) && <small>Press Run to {[e.said && "ask again", e.undo && "put files back"].filter(Boolean).join(" or ")}.</small>}</div>}
    </li>
  )
}

export function History({ state: s, on, send }: { state: HistoryState; on: boolean; send: (m: HistoryMessage) => void }) {
  const [query, setQuery] = useState(""), [count, setCount] = useState(STEP), [all, setAll] = useState(false)
  const box = useRef<HTMLInputElement>(null), first = useRef(true)
  useEffect(() => {
    if (first.current) { first.current = false; return }
    const wait = setTimeout(() => { setCount(STEP); send({ history: query, count: STEP }) }, 150)
    return () => clearTimeout(wait)
  }, [query]) // eslint-disable-line
  useEffect(() => {  // what SOVA did meanwhile shows when the user comes back to the window
    const again = () => send({ history: query, count })
    const news = ["focus", "sova-ended"]
    news.forEach((n) => window.addEventListener(n, again))
    return () => news.forEach((n) => window.removeEventListener(n, again))
  }, [query, count]) // eslint-disable-line
  const erase = (what: Partial<HistoryMessage>) => { send({ history: query, count, ...what }); box.current?.focus() }
  return (
    <div className="mem">
      <p className="mem-about">What you asked and how it ended, kept only on this computer. Requests about passwords, codes and card numbers are left out, and so is everything SOVA typed for you.</p>
      <label className="mem-search"><Icon name="search" /><span className="desk-hidden">Search the history</span>
        <input ref={box} type="text" value={query} placeholder="Search, for example: lease last month" spellCheck={false} onChange={(e) => setQuery(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape") setQuery("") }} />
        {query && <button type="button" className="desk-remove" aria-label="Clear the search" onClick={() => { setQuery(""); box.current?.focus() }}><Icon name="close" /></button>}</label>
      {s.problem && <div className="desk-problem" role="alert"><Icon name="alert" /><p>{s.problem}</p></div>}
      <p className="desk-hidden" role="status">{s.query ? `${s.found} found` : `${s.found} entries`}</p>
      {!s.entries.length && <p className="mem-none">{s.query ? "Nothing fits. Try another word, or part of a file name." : "Nothing here yet. Your next request will be the first."}</p>}
      {s.entries.length > 0 && <ul className="desk-group mem-list" aria-label="Entries">{s.entries.map((e) => <Row key={e.id} e={e} on={on} onAgain={() => send({ history: query, count, again: e.id })} onBack={() => send({ history: query, count, back: e.id })} onDelete={() => erase({ forget: e.id })} />)}</ul>}
      {s.found > s.entries.length && <button type="button" onClick={() => { setCount(count + STEP); send({ history: query, count: count + STEP }) }}>Show more ({(s.found - s.entries.length).toLocaleString("en-GB")})</button>}
      {!s.query && <section aria-labelledby="mem-picks"><h2 id="mem-picks">Remembered choices</h2><p>When SOVA asks again, these come first. It still asks.</p>
        {s.picks.length ? <ul className="desk-group mem-list">{s.picks.map((p) => <li className="mem-row" key={p.id}><div className="mem-text"><p>{KINDS[p.kind] ?? p.kind}{p.words && ` “${p.words}”`}</p><small>{p.picked}</small></div>
          <button type="button" className="desk-remove" title="Forget" aria-label={`Forget the choice for ${p.words || p.kind}`} onClick={() => erase({ unpick: p.id })}><Icon name="bin" /></button></li>)}</ul> : <p className="mem-none">None yet.</p>}</section>}
      {!s.query && <div className="desk-group mem-all">{all
        ? <Sure yes="Delete everything" onYes={() => { setAll(false); erase({ forgetAll: true }) }} onNo={() => setAll(false)}>Delete the whole history, all remembered choices and the technical log? Your files stay as they are, but SOVA can then undo nothing it did before.</Sure>
        : <div className="desk-row"><div className="desk-name"><h3>Delete everything</h3><small>The history, the choices and the technical log. This cannot be taken back.</small></div><button type="button" onClick={() => setAll(true)}>Delete all</button></div>}</div>}
    </div>
  )
}
