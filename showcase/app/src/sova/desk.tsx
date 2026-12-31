// The SOVA window: Run, Settings and Style on one page. The app and the showcase both draw this. It decides nothing: Python sends the state and gets what was pressed.
import { Eyes } from "./eyes"
import { type CSSProperties, type KeyboardEvent, useEffect, useRef, useState } from "react"
import { HoldButton } from "./hold"
import { OwnKeys } from "./keys"
import { Privacy } from "./consent"
import { Menu } from "./menu"
import { History, type HistoryMessage, type HistoryState } from "./memory"
import "./palettes.css"
import "./desk.css"

export const COLOURS = { grey: ["#161616", "Grey"], titan: ["#F7CC43", "Titan"], lagoon: ["#43DBEA", "Lagoon"], sierra: ["#5448E8", "Sierra"], ember: ["#FE894E", "Ember"], olive: ["#C8E445", "Olive"] } as const
const THEMES = { auto: "System", light: "Light", dark: "Dark" }
const PILLS = { glass: "Glass", solid: "Solid" }
const CURSORS = { on: "On", off: "Off" }
const SWITCH = CURSORS
const TESTED = "qwen3:4b-instruct"
const MODES = { ask: "Ask", auto: "Auto", full: "Full control" }

type App = { id: string; name: string }
export type DeskState = {
  status: "off" | "starting" | "on" | "stopping"
  problem?: string | null
  folders: { path: string; missing: boolean }[]
  /** Apps SOVA may press and type in, and the others in the Start menu. */
  apps: App[]
  more: App[]
  shortcut: string
  /** Empty for the one Windows uses. */
  microphone: string
  microphones: string[]
  /** The local model. Empty for the one SOVA was tested with. */
  model: string
  models: string[]
  theme: keyof typeof THEMES; colour: keyof typeof COLOURS; pill: keyof typeof PILLS; cursor: keyof typeof CURSORS; spoken: "on" | "off" | "online"
  mode: "ask" | "auto"; online: keyof typeof SWITCH
  /** Full control, until SOVA stops. It stands beside `mode`, which comes back afterwards. */
  full: boolean
  /** The answer to the privacy page as it is now, and whether there is one. */
  agreed: boolean; answered: boolean
  /** Saved keys, without the keys themselves. `day`: calls a day, null for no limit. */
  keys: { name: string; host: string; day: number | null }[]; companies: string[]
  /** Who answers each need. `using`: the key it takes when none was chosen. `missing`: what an online one still lacks. `check`: how the last check went. */
  needs: Record<"requests" | "speech" | "spoken" | "pictures", { by: string; key: string; model: string; voice: string; using: string; missing: string; tested: boolean; check?: { good: boolean; text: string } | "busy" | null }>
  /** Kept on this PC: online calls, `old` of them more than a day ago, and whether SOVA's browser has data. */
  calls: { all: number; old: number }; browsed: boolean
}
/** `add` opens Windows' folder window. The page cannot name a folder itself. */
export type DeskMessage = { run: true } | { stop: true } | { add: true } | { remove: string } | { allow: string } | { disallow: string } | { browser: true } | { shortcut: string } | { microphone: string } | { model: string } | { theme: string } | { colour: string } | { pill: string } | { cursor: string } | { spoken: string } | { mode: string } | { online: string } | { full: boolean } | { agree: boolean } | { rules: string } | { unkey: string } | { forgetCalls: true } | { forgetBrowser: true }
  | { need: string; by: string } | { need: string; key: string } | { need: string; model: string } | { need: string; voice: string } | { check: string } | { limit: { name: string; day: number | null } }
  | { key: { company: string; address: string; name: string; key: string } }
export type Send = (m: DeskMessage | HistoryMessage) => void
const PAGES = { settings: "Settings", history: "History" }

const PATHS = {
  play: "M8 5.5v13l10.5-6.5z", folder: "M3.5 6.5a1 1 0 0 1 1-1h4.6l2 2.2h8.4a1 1 0 0 1 1 1v8.8a1 1 0 0 1-1 1h-15a1 1 0 0 1-1-1z", plus: "M12 5v14M5 12h14", close: "M6 6l12 12M18 6L6 18",
  tick: "M5 12.5l4.5 4.5L19 7", alert: "M12 7v6M12 16.6v.1M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z", down: "M7 10l5 5 5-5",
  key: "M12 12a4 4 0 1 0-8 0 4 4 0 0 0 8 0zM12 12h9M17 12v3.5M20.5 12v2.5",
}
export const Icon = ({ name }: { name: keyof typeof PATHS }) => <svg className="desk-icon" viewBox="0 0 24 24" aria-hidden="true"><path d={PATHS[name]} /></svg>
/** The logo on a dark tile. The same drawing as sova.ico, which icon.py makes. */
export const Logo = () => <span className="desk-logo"><Eyes size={32} line={4} /></span>

const nameOf = (key: string) => key.trim().replace(/^./, (c) => c.toUpperCase())
export const Keys = ({ shortcut }: { shortcut: string }) => <span className="desk-keys">{shortcut.split("+").map((k) => <kbd key={k}>{nameOf(k)}</kbd>)}</span>

/** Press it, then press the new keys. Tab leaves it, Escape keeps the old keys. */
function Shortcut({ value, disabled, onChange }: { value: string; disabled: boolean; onChange: (keys: string) => void }) {
  const [asking, setAsking] = useState(false)
  const [hint, setHint] = useState("")
  const end = () => { setAsking(false); setHint("") }
  const down = (e: KeyboardEvent) => {
    if (!asking || e.key === "Tab") return
    e.preventDefault()
    if (e.key === "Escape") return end()
    if (["Control", "Alt", "Shift", "Meta"].includes(e.key) || e.repeat) return
    const key = e.code === "Space" ? "space" : /^(Key[A-Z]|Digit\d)$/.test(e.code) ? e.code.slice(-1).toLowerCase() : /^F\d+$/.test(e.code) ? e.code.toLowerCase() : ""
    const held = [e.ctrlKey && "ctrl", e.altKey && "alt", e.shiftKey && "shift", e.metaKey && "win"].filter(Boolean)
    if (!key) return setHint("Use a letter, a number, an F key or Space.")
    if (!held.length && !/^f\d/.test(key)) return setHint("Hold Ctrl, Alt or Shift as well.")
    end()
    onChange([...held, key].join("+"))
  }
  return (
    <>
      <div className="desk-name"><h3 id="desk-shortcut">Shortcut</h3><small role="status">{hint || "Hold it to talk, tap it to type."}</small></div>
      <button type="button" className={asking ? "desk-press" : undefined} disabled={disabled} aria-describedby="desk-shortcut" onClick={() => setAsking(true)} onKeyDown={down} onKeyUp={(e) => { if (asking) e.preventDefault() }} onBlur={end}>
        {asking ? "Press the new keys" : <><Keys shortcut={value} /> Change</>}
      </button>
    </>
  )
}

function Segments<T extends string>({ name, options, value, disabled, onChange }: { name: string; options: Record<T, string>; value: T; disabled?: boolean; onChange: (v: T) => void }) {
  const all = Object.entries(options) as [T, string][]
  return (
    <div className="desk-segments" role="radiogroup" aria-label={name} style={{ "--n": all.length, "--at": all.findIndex(([v]) => v === value) } as CSSProperties}>
      {all.map(([v, text]) => <label key={v}><input type="radio" name={name} checked={v === value} disabled={disabled} onChange={() => onChange(v)} />{text}</label>)}
    </div>
  )
}

/** What SOVA may do without asking. Full control asks back each time, and only holding the button turns it on. */
function Before({ state: s, send }: { state: DeskState; send: Send }) {
  const [ask, setAsk] = useState(false), keep = useRef<HTMLButtonElement>(null)
  const off = s.status === "off", mode = s.full ? "full" : s.mode
  useEffect(() => { if (ask) keep.current?.focus() }, [ask])
  useEffect(() => { if (!off) setAsk(false) }, [off])
  const no = () => { setAsk(false); requestAnimationFrame(() => document.querySelector<HTMLInputElement>('input[name="Before a change"]:checked')?.focus()) }
  return (
    <div className="desk-row"><div className="desk-name"><h3>Before a change</h3><small>{mode === "full" ? "SOVA does everything at once, also deleting and sending. This ends when SOVA stops." : mode === "auto" ? "SOVA does it at once. It still asks before it deletes, overwrites or sends something, or changes files after a paste." : "SOVA shows what it will do and waits for your click."}</small></div>
      <Segments name="Before a change" options={MODES} value={mode} disabled={!off} onChange={(m) => { if (m === "full") return setAsk(true); setAsk(false); send({ mode: m }) }} />
      {ask && <div className="desk-warn" role="alertdialog" aria-labelledby="desk-sure" aria-describedby="desk-risk" onKeyDown={(e) => { if (e.key === "Escape") no() }}>
        <h4 id="desk-sure"><Icon name="alert" />Are you sure?</h4>
        <p id="desk-risk">SOVA will delete, overwrite and send without asking you. A text in a document, a web page or a window could mislead it into doing that. Some of it cannot be undone.</p>
        <div className="desk-buttons"><button type="button" ref={keep} onClick={no}>Cancel</button><HoldButton className="desk-main-button desk-hold" label="Hold to turn on" onDone={() => { setAsk(false); send({ full: true }) }} /></div></div>}
    </div>
  )
}

type NeedName = keyof typeof NEEDS
/** The choices for a need, what stands under its name, and what is said about each choice. */
const NEEDS = {
  requests: { title: "Requests", about: "Understanding what you want.", choices: { online: "Online", local: "This PC", off: "Off" }, local: "The model on this computer answers. It is slower and makes more mistakes.", off: "SOVA cannot understand any request now.", backup: "Without an answer, SOVA uses the model on this computer." },
  speech: { title: "Speech to text", about: "Your voice becomes words.", choices: { local: "This PC", online: "Online", off: "Off" }, local: "The speech model on this computer listens.", off: "The microphone stays off. You can type.", backup: "Without an answer, the speech model on this computer takes over, if it is here. The Stop button is the sure way to stop." },
  spoken: { title: "Spoken replies", about: "SOVA reads its answers aloud. Press the shortcut to end it.", choices: { on: "Windows", online: "Online", off: "Off" }, on: "The voice that Windows has.", off: "", backup: "Without an answer, the Windows voice speaks." },
  pictures: { title: "Pictures and screen", about: "Questions about what can be seen.", choices: { local: "This PC", online: "Online", off: "Off" }, local: "The picture model on this computer looks.", off: "SOVA does not look at pictures or the screen.", backup: "Without an answer, the picture model on this computer takes over, if it is here." },
} as const

/** A name the user types. It is saved on Enter and when the field is left. */
function Name({ label, value, hint, disabled, onSave }: { label: string; value: string; hint: string; disabled: boolean; onSave: (text: string) => void }) {
  const [text, setText] = useState(value)
  useEffect(() => setText(value), [value])
  const save = () => { if (text.trim() !== value) onSave(text.trim()) }
  return <label className="desk-field"><span>{label}</span><input value={text} disabled={disabled} maxLength={200} placeholder={hint} spellCheck={false} autoComplete="off" onChange={(e) => setText(e.target.value)} onBlur={save}
    onKeyDown={(e) => { if (e.key === "Enter") save(); if (e.key === "Escape") setText(value) }} /></label>
}

function NeedRow({ name, state: s, send }: { name: NeedName; state: DeskState; send: Send }) {
  const need = NEEDS[name], now = s.needs[name], off = s.status === "off", online = now.by === "online", check = now.check
  const locked = !off && name !== "spoken" // the voice may change while SOVA is on
  const said = (need as Record<string, unknown>)[now.by]
  const own = [...(name === "requests" ? [{ value: "", text: "Google Gemini", note: "Tested with SOVA" }] : []), ...s.keys.map((k) => ({ value: k.name, text: k.name, note: k.host }))]
  const stuck = s.online === "off" ? "Online is switched off above, so nothing goes out." : !s.agreed ? "Nothing goes online until you agree under Privacy." : now.missing && `${now.missing}.`
  return (
    <div className="desk-row"><div className="desk-name"><h3>{need.title}</h3><small>{need.about}</small></div>
      <Segments name={need.title} options={need.choices as Record<string, string>} value={now.by} disabled={locked} onChange={(by) => send(name === "spoken" ? { spoken: by } : { need: name, by })} />
      {!online ? typeof said === "string" && said && <small className="desk-more">{said}</small> : <div className="desk-more desk-online">
        <div className="desk-field"><span>Company</span><Menu name={`Company for ${need.title}`} empty={s.keys.length || name === "requests" ? "Choose a key" : "Add a key below first"} disabled={!off} value={now.key} options={own} onChange={(key) => send({ need: name, key })} /></div>
        {now.key && <Name label="Model" value={now.model} hint="As the company writes it" disabled={!off} onSave={(model) => send({ need: name, model })} />}
        {now.key && name === "spoken" && <Name label="Voice" value={now.voice} hint="As the company writes it" disabled={!off} onSave={(voice) => send({ need: name, voice })} />}
        <small role="status">{stuck || `${now.using ? `It uses your key “${now.using}”. ` : ""}${now.tested ? "Tested with SOVA: 20 of 20 requests right." : "Not tested with SOVA."} ${need.backup}`}</small>
        <div className="desk-check"><button type="button" disabled={!off || !!stuck || check === "busy"} onClick={() => send({ check: name })}>{check === "busy" ? "Checking" : "Check it, 1 call"}</button>
          <small role="status">{check && check !== "busy" ? <><Icon name={check.good ? "tick" : "alert"} />{check.text}.</> : "Sends something made up. It may cost a little."}</small></div>
      </div>}
    </div>
  )
}

/** What answers each need: all choices in sight, picked by the user (2A). */
function Answers({ state: s, send }: { state: DeskState; send: Send }) {
  const off = s.status === "off"
  const local = [{ value: "", text: TESTED, note: "Tested with SOVA" }, ...(s.model && !s.models.includes(s.model) ? [{ value: s.model, text: s.model, note: s.models.length ? "Not found" : undefined }] : []), ...s.models.filter((m) => m !== TESTED).map((m) => ({ value: m, text: m, note: "Not tested with SOVA" }))]
  return (
    <section aria-labelledby="desk-answers">
      <h2 id="desk-answers">What answers</h2><p>{off ? "For each need: this PC, or a company you choose." : "Stop SOVA to change these."}</p>
      <div className="desk-group">
        <div className="desk-row"><div className="desk-name"><h3>Online</h3><small>Off keeps every request, recording, reply and picture on this PC, whatever is chosen below.</small></div>
          <Segments name="Online" options={SWITCH} value={s.online} disabled={!off} onChange={(online) => send({ online })} /></div>
        {(Object.keys(NEEDS) as NeedName[]).map((n) => <NeedRow key={n} name={n} state={s} send={send} />)}
        <div className="desk-row"><div className="desk-name"><h3>Model on this computer</h3><small>It answers requests that stay here, or get no answer from online.</small></div>
          <Menu name="Model on this computer" disabled={!off} value={s.model} options={local} onChange={(model) => send({ model })} /></div>
      </div>
    </section>
  )
}

/** One thing SOVA keeps, with a button that asks in its place before it deletes. */
function Kept({ name, more, ask, off, onDelete }: { name: string; more: string; ask: string; off: boolean; onDelete: () => void }) {
  const [sure, setSure] = useState(false), button = useRef<HTMLButtonElement>(null)
  useEffect(() => { if (off) setSure(false) }, [off])
  const close = () => { setSure(false); requestAnimationFrame(() => button.current?.focus()) }
  return (
    <div className="desk-row"><div className="desk-name"><h3>{name}</h3><small>{more}</small></div>
      {sure ? <div className="desk-ask desk-more" role="group" aria-label={ask} onKeyDown={(e) => { if (e.key === "Escape") close() }}><p>{ask}</p>
          <div className="desk-buttons"><button type="button" autoFocus onClick={close}>Keep</button><button type="button" className="desk-main-button" onClick={() => { onDelete(); close() }}>Delete</button></div></div>
        : <button type="button" ref={button} disabled={off} aria-label={`Delete: ${name}`} onClick={() => setSure(true)}>Delete</button>}
    </div>
  )
}

const TITLE = { off: "SOVA is off", starting: "SOVA is starting", on: "SOVA is on", stopping: "SOVA is stopping" }

export function Desk({ state: s, history, send }: { state: DeskState; history: HistoryState | null; send: Send }) {
  const [page, setPage] = useState<keyof typeof PAGES>("settings"), [reading, setReading] = useState(false)
  const off = s.status === "off", busy = s.status === "starting" || s.status === "stopping", empty = off && !s.folders.length
  const words = s.shortcut.split("+").map(nameOf).join(" + ")
  const about = empty ? "Add a folder below, then press Run." : off ? "Press Run to use it." : s.status === "on" ? `Hold ${words} to talk, tap it to type.` : s.status === "starting" ? "This takes a few seconds." : "It finishes the file in hand first."
  if (!s.answered || reading) return <Privacy first={!s.answered} agreed={s.agreed} companies={s.companies} onRules={(rules) => send({ rules })} onAnswer={(agree) => { setReading(false); if (agree !== undefined) send({ agree }) }} />
  return (
    <div className="desk">
      <header className="desk-bar"><div>
        <Logo />
        <div className="desk-status" role="status"><h1>{TITLE[s.status]}{s.full && ", Full control"}</h1><p>{about}</p></div>
        {/* One button that changes its name, so it keeps the keyboard focus. */}
        <button type="button" className="desk-run" data-on={s.status === "on" || undefined} aria-disabled={busy || empty} onClick={() => { if (!busy && !empty) send(off ? { run: true } : { stop: true }) }}>
          {busy ? <i className="desk-wait" /> : off ? <Icon name="play" /> : <i />}{busy ? "Wait" : off ? "Run" : "Stop"}
        </button>
      </div></header>
      <main className="desk-main">
        {s.problem && <div className="desk-problem" role="alert"><Icon name="alert" /><p>{s.problem}</p></div>}
        <Segments name="Page" options={PAGES} value={page} onChange={(p) => { setPage(p); if (p === "history") send({ history: "", count: 20 }) }} />
        {page === "history" ? <section aria-labelledby="desk-history"><h2 id="desk-history">History</h2>{history && <History state={history} on={s.status === "on"} send={send} />}</section> : <>
        <section aria-labelledby="desk-settings">
          <h2 id="desk-settings">Settings</h2>
          <p>{off ? "Changes are saved at once." : "Stop SOVA to change these."}</p>
          <div className="desk-group">
            <div className="desk-row wide">
              <div><h3>Folders</h3><small>SOVA works only in the folders you add here, and in what is inside them.</small></div>
              {s.folders.length > 0 && <ul className="desk-folders">{s.folders.map((f) => (
                <li key={f.path}><Icon name={f.missing ? "alert" : "folder"} /><span>{f.path}{f.missing && <small>This folder is gone. Remove it, or bring it back.</small>}</span>
                  <button type="button" className="desk-remove" disabled={!off} title="Remove from the list" aria-label={`Remove ${f.path} from the list`} onClick={() => send({ remove: f.path })}><Icon name="close" /></button></li>))}</ul>}
              <button type="button" disabled={!off} onClick={() => send({ add: true })}><Icon name="plus" />Add a folder</button>
            </div>
            <div className="desk-row wide">
              <div><h3 id="desk-apps">Apps SOVA may use</h3><small>SOVA can open any app. It presses and types only in these. Leave games out: their anti-cheat could ban you.</small></div>
              {s.apps.length > 0 && <ul className="desk-folders">{s.apps.map((a) => (
                <li key={a.id}><span>{a.name}</span>
                  <button type="button" className="desk-remove" disabled={!off} title="Remove from the list" aria-label={`Remove ${a.name} from the list`} onClick={() => send({ disallow: a.id })}><Icon name="close" /></button></li>))}</ul>}
              <Menu name="Add an app" empty="Add an app" disabled={!off} value="" options={s.more.map((a) => ({ value: a.id, text: a.name }))} onChange={(allow) => send({ allow })} />
            </div>
            <Before state={s} send={send} />
            <div className="desk-row"><div className="desk-name"><h3>Browser</h3><small>SOVA has its own browser window. Open it here to sign in to a site yourself. Close it before you press Run.</small></div>
              <button type="button" disabled={!off} onClick={() => send({ browser: true })}>Open browser</button></div>
            <div className="desk-row"><Shortcut value={s.shortcut} disabled={!off} onChange={(shortcut) => send({ shortcut })} /></div>
            <div className="desk-row"><div className="desk-name"><h3>Microphone</h3><small>It is on only while you hold the shortcut.</small></div>
              <Menu name="Microphone" disabled={!off} value={s.microphone} onChange={(microphone) => send({ microphone })}
                options={[{ value: "", text: "The one Windows uses" }, ...(s.microphone && !s.microphones.includes(s.microphone) ? [{ value: s.microphone, text: s.microphone, note: "Not connected" }] : []), ...[...new Set(s.microphones)].map((m) => ({ value: m, text: m }))]} /></div>
          </div>
        </section>
        <Answers state={s} send={send} />
        <OwnKeys state={s} send={send} />
        <section aria-labelledby="desk-privacy">
          <h2 id="desk-privacy">Privacy</h2>
          <div className="desk-group"><div className="desk-row"><div className="desk-name"><h3>{s.agreed ? "You agreed" : "SOVA works on this PC only"}</h3><small>{s.agreed ? "SOVA may use the companies you chose above." : "Nothing goes to an online model until you agree."}</small></div>
            <button type="button" onClick={() => setReading(true)}>{s.agreed ? "Read it again" : "Read and agree"}</button></div>
            <Kept name="Count of online calls" off={!s.calls.old} onDelete={() => send({ forgetCalls: true })} ask="Delete the count? The last 24 hours stay, because the limits need them."
              more={!s.calls.all ? "No calls in the last 31 days." : `${s.calls.all === 1 ? "1 call" : `${s.calls.all} calls`} in the last 31 days, without any words. ${s.calls.old ? "" : "The last 24 hours stay, because the limits need them."}`} />
            <Kept name="Data of SOVA's browser" off={!off || !s.browsed} onDelete={() => send({ forgetBrowser: true })} ask="Delete all sign-ins, cookies and visits of SOVA's browser? This cannot be undone. You will have to sign in again."
              more={!s.browsed ? "There is none." : off ? "Sign-ins, cookies and visits. Close its window first." : "Sign-ins, cookies and visits. Stop SOVA to delete them."} /></div>
        </section>
        <section aria-labelledby="desk-style">
          <h2 id="desk-style">Style</h2>
          <div className="desk-group">
            <div className="desk-row"><div className="desk-name"><h3>Mode</h3></div><Segments name="Mode" options={THEMES} value={s.theme} onChange={(theme) => send({ theme })} /></div>
            <div className="desk-row wide"><div><h3>Colour</h3><small>For this window and for the pill.</small></div>
              <div className="desk-colours" role="radiogroup" aria-label="Colour">{(Object.keys(COLOURS) as (keyof typeof COLOURS)[]).map((c) => (
                <label key={c}><input type="radio" name="Colour" checked={c === s.colour} onChange={() => send({ colour: c })} /><i style={{ background: COLOURS[c][0] }} />{COLOURS[c][1]}{c === s.colour && <Icon name="tick" />}</label>))}</div></div>
            <div className="desk-row"><div className="desk-name"><h3>Pill</h3><small>Glass lets the desktop shine through.</small></div><Segments name="Pill" options={PILLS} value={s.pill} onChange={(pill) => send({ pill })} /></div>
            <div className="desk-row"><div className="desk-name"><h3>Cursor</h3><small>SOVA's own cursor stays beside your mouse and shows what SOVA uses.</small></div><Segments name="Cursor" options={CURSORS} value={s.cursor} onChange={(cursor) => send({ cursor })} /></div>
          </div>
        </section></>}
      </main>
    </div>
  )
}
