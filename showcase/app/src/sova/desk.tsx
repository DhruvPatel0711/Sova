// The SOVA window: Run, the settings in tabs, and the history. The app and the showcase both draw this. It decides nothing: Python sends the state and gets what was pressed.
import { Eyes } from "./eyes"
import { Tabs } from "radix-ui"
import { type CSSProperties, type KeyboardEvent, type ReactNode, useEffect, useId, useRef, useState } from "react"
import { HoldButton } from "./hold"
import { KeyList } from "./keys"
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
  needs: Record<"requests" | "speech" | "spoken" | "pictures" | "windows", { by: string; key: string; model: string; voice: string; using: string; missing: string; tested: boolean; check?: { good: boolean; text: string } | "busy" | null }>
  /** Kept on this PC: online calls, `old` of them more than a day ago, and whether SOVA's browser has data. */
  calls: { all: number; old: number }; browsed: boolean
}
/** `add` opens Windows' folder window. The page cannot name a folder itself. */
export type DeskMessage = { run: true } | { stop: true } | { add: true } | { remove: string } | { allow: string } | { disallow: string } | { browser: true } | { shortcut: string } | { microphone: string } | { model: string } | { theme: string } | { colour: string } | { pill: string } | { cursor: string } | { spoken: string } | { mode: string } | { online: string } | { full: boolean } | { agree: boolean } | { rules: string } | { unkey: string } | { forgetCalls: true } | { forgetBrowser: true }
  | { need: string; by: string } | { need: string; key: string } | { need: string; model: string } | { need: string; voice: string } | { check: string } | { limit: { name: string; day: number | null } }
  | { key: { company: string; address: string; name: string; key: string } }
export type Send = (m: DeskMessage | HistoryMessage) => void

const PATHS = {
  play: "M8 5.5v13l10.5-6.5z", folder: "M3.5 6.5a1 1 0 0 1 1-1h4.6l2 2.2h8.4a1 1 0 0 1 1 1v8.8a1 1 0 0 1-1 1h-15a1 1 0 0 1-1-1z", plus: "M12 5v14M5 12h14", close: "M6 6l12 12M18 6L6 18",
  tick: "M5 12.5l4.5 4.5L19 7", alert: "M12 7v6M12 16.6v.1M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z", down: "M7 10l5 5 5-5",
  voice: "M12 4a2.5 2.5 0 0 0-2.5 2.5v5a2.5 2.5 0 0 0 5 0v-5A2.5 2.5 0 0 0 12 4zM6.5 11.5a5.5 5.5 0 0 0 11 0M12 17v3", model: "M4 8h9M17 8h3M4 16h3M11 16h9M15 6a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM9 14a2 2 0 1 0 0 4 2 2 0 0 0 0-4z",
  lock: "M6 11h12v8.5H6zM8.5 11V8a3.5 3.5 0 0 1 7 0v3", style: "M12 3.5s6 6.2 6 10.5a6 6 0 0 1-12 0c0-4.3 6-10.5 6-10.5z", history: "M4.5 12a7.5 7.5 0 1 0 2.4-5.5M4.5 4.5V8H8M12 8v4.3l2.8 1.7",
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

export function Segments<T extends string>({ name, options, value, disabled, onChange }: { name: string; options: Record<T, string>; value: T; disabled?: boolean; onChange: (v: T) => void }) {
  const all = Object.entries(options) as [T, string][], group = useId() // the showcase draws more than one window
  return (
    <div className="desk-segments" role="radiogroup" aria-label={name} style={{ "--n": all.length, "--at": all.findIndex(([v]) => v === value) } as CSSProperties}>
      {all.map(([v, text]) => <label key={v}><input type="radio" name={group} checked={v === value} disabled={disabled} onChange={() => onChange(v)} />{text}</label>)}
    </div>
  )
}

/** What SOVA may do without asking. Full control asks back each time, and only holding the button turns it on. */
function Before({ state: s, send }: { state: DeskState; send: Send }) {
  const [ask, setAsk] = useState(false), keep = useRef<HTMLButtonElement>(null), row = useRef<HTMLDivElement>(null)
  const off = s.status === "off", mode = s.full ? "full" : s.mode
  useEffect(() => { if (ask) keep.current?.focus() }, [ask])
  useEffect(() => { if (!off) setAsk(false) }, [off])
  const no = () => { setAsk(false); requestAnimationFrame(() => row.current?.querySelector<HTMLInputElement>("input:checked")?.focus()) }
  return (
    <div className="desk-row" ref={row}><div className="desk-name"><h3>Before a change</h3><small>{mode === "full" ? "SOVA does everything at once, also deleting and sending. This ends when SOVA stops." : mode === "auto" ? "SOVA does it at once. It still asks before it deletes, overwrites or sends something, or changes files after a paste." : "SOVA shows what it will do and waits for your click."}</small></div>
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
  windows: { title: "Working in apps", about: "For what SOVA's simple steps cannot do in an app you allowed.", choices: { off: "Off", online: "Online" }, off: "SOVA presses and types only what you name.", backup: "For each step the text of the window goes out, also of an open document. Without an answer, SOVA stops." },
} as const

/** A name the user types. It is saved on Enter and when the field is left. */
function Name({ label, value, hint, disabled, onSave }: { label: string; value: string; hint: string; disabled: boolean; onSave: (text: string) => void }) {
  const [text, setText] = useState(value)
  useEffect(() => setText(value), [value])
  const save = () => { if (text.trim() !== value) onSave(text.trim()) }
  return <label className="desk-field"><span>{label}</span><input value={text} disabled={disabled} maxLength={200} placeholder={hint} spellCheck={false} autoComplete="off" onChange={(e) => setText(e.target.value)} onBlur={save}
    onKeyDown={(e) => { if (e.key === "Enter") save(); if (e.key === "Escape") setText(value) }} /></label>
}

function NeedRow({ name, state: s, send, onGo }: { name: NeedName } & RowProps) {
  const need = NEEDS[name], now = s.needs[name], off = s.status === "off", online = now.by === "online", check = now.check
  const locked = !off && name !== "spoken" // the voice may change while SOVA is on
  const said = (need as Record<string, unknown>)[now.by]
  const own = [...(name === "requests" ? [{ value: "", text: "Google Gemini", note: "Tested with SOVA" }] : []), ...s.keys.map((k) => ({ value: k.name, text: k.name, note: k.host }))]
  const stuck = s.online === "off" ? "Online is switched off, so nothing goes out." : !s.agreed ? "Nothing goes online until you agree under Privacy." : now.missing && `${now.missing}.`
  const to = s.online === "off" ? ["online", "Show the switch"] as const : !s.agreed ? ["agreed", "Show Privacy"] as const : !s.keys.length || name === "requests" && !now.key ? ["keys", "Add a key"] as const : null
  return (
    <div className="desk-row"><div className="desk-name"><h3>{need.title}</h3><small>{need.about}</small></div>
      <Segments name={need.title} options={need.choices as Record<string, string>} value={now.by} disabled={locked} onChange={(by) => send(name === "spoken" ? { spoken: by } : { need: name, by })} />
      {!online ? typeof said === "string" && said && <small className="desk-more">{said}</small> : <div className="desk-more desk-online">
        <div className="desk-field"><span>Company</span><Menu name={`Company for ${need.title}`} empty={s.keys.length || name === "requests" ? "Choose a key" : "Add a key first"} disabled={!off} value={now.key} options={own} onChange={(key) => send({ need: name, key })} /></div>
        {now.key && <Name label="Model" value={now.model} hint="As the company writes it" disabled={!off} onSave={(model) => send({ need: name, model })} />}
        {now.key && name === "spoken" && <Name label="Voice" value={now.voice} hint="As the company writes it" disabled={!off} onSave={(voice) => send({ need: name, voice })} />}
        <small role="status">{stuck || `${now.using ? `It uses your key “${now.using}”. ` : ""}${now.tested ? "Tested with SOVA: 20 of 20 requests right." : "Not tested with SOVA."} ${need.backup}`}</small>
        {stuck && to && <button type="button" className="desk-go" onClick={() => onGo(to[0])}>{to[1]}</button>}
        <div className="desk-check"><button type="button" disabled={!off || !!stuck || check === "busy"} onClick={() => send({ check: name })}>{check === "busy" ? "Checking" : "Check it, 1 call"}</button>
          <small role="status">{check && check !== "busy" ? <><Icon name={check.good ? "tick" : "alert"} />{check.text}.</> : "Sends something made up. It may cost a little."}</small></div>
      </div>}
    </div>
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

type RowProps = { state: DeskState; send: Send; /** Opens the privacy page. */ onRead: () => void; /** Opens the tab that has this setting. */ onGo: (to: RowName | "keys") => void }

function Colours({ state: s, send }: RowProps) {
  const group = useId()
  return (
    <div className="desk-row wide"><div><h3>Colour</h3><small>For this window and for the pill.</small></div>
      <div className="desk-colours" role="radiogroup" aria-label="Colour">{(Object.keys(COLOURS) as (keyof typeof COLOURS)[]).map((c) => (
        <label key={c}><input type="radio" name={group} checked={c === s.colour} onChange={() => send({ colour: c })} /><i style={{ background: COLOURS[c][0] }} />{COLOURS[c][1]}{c === s.colour && <Icon name="tick" />}</label>))}</div></div>
  )
}

/** Every setting, one row each. */
const ROWS = {
  folders: ({ state: s, send }) => (
    <div className="desk-row wide">
      <div><h3>Folders</h3><small>SOVA works only in the folders you add here, and in what is inside them.</small></div>
      {s.folders.length > 0 && <ul className="desk-folders">{s.folders.map((f) => (
        <li key={f.path}><Icon name={f.missing ? "alert" : "folder"} /><span>{f.path}{f.missing && <small>This folder is gone. Remove it, or bring it back.</small>}</span>
          <button type="button" className="desk-remove" disabled={s.status !== "off"} title="Remove from the list" aria-label={`Remove ${f.path} from the list`} onClick={() => send({ remove: f.path })}><Icon name="close" /></button></li>))}</ul>}
      <button type="button" disabled={s.status !== "off"} onClick={() => send({ add: true })}><Icon name="plus" />Add a folder</button>
    </div>
  ),
  apps: ({ state: s, send }) => (
    <div className="desk-row wide">
      <div><h3 id="desk-apps">Apps SOVA may use</h3><small>SOVA can open any app. It presses and types only in these. Leave games out: their anti-cheat could ban you.</small></div>
      {s.apps.length > 0 && <ul className="desk-folders">{s.apps.map((a) => (
        <li key={a.id}><span>{a.name}</span>
          <button type="button" className="desk-remove" disabled={s.status !== "off"} title="Remove from the list" aria-label={`Remove ${a.name} from the list`} onClick={() => send({ disallow: a.id })}><Icon name="close" /></button></li>))}</ul>}
      <Menu name="Add an app" empty="Add an app" disabled={s.status !== "off"} value="" options={s.more.map((a) => ({ value: a.id, text: a.name }))} onChange={(allow) => send({ allow })} />
    </div>
  ),
  before: Before,
  browser: ({ state: s, send }) => (
    <div className="desk-row"><div className="desk-name"><h3>Browser</h3><small>SOVA has its own browser window. Open it here to sign in to a site yourself. Close it before you press Run.</small></div>
      <button type="button" disabled={s.status !== "off"} onClick={() => send({ browser: true })}>Open browser</button></div>
  ),
  shortcut: ({ state: s, send }) => <div className="desk-row"><Shortcut value={s.shortcut} disabled={s.status !== "off"} onChange={(shortcut) => send({ shortcut })} /></div>,
  microphone: ({ state: s, send }) => (
    <div className="desk-row"><div className="desk-name"><h3>Microphone</h3><small>It is on only while you hold the shortcut.</small></div>
      <Menu name="Microphone" disabled={s.status !== "off"} value={s.microphone} onChange={(microphone) => send({ microphone })}
        options={[{ value: "", text: "The one Windows uses" }, ...(s.microphone && !s.microphones.includes(s.microphone) ? [{ value: s.microphone, text: s.microphone, note: "Not connected" }] : []), ...[...new Set(s.microphones)].map((m) => ({ value: m, text: m }))]} /></div>
  ),
  online: ({ state: s, send }) => (
    <div className="desk-row"><div className="desk-name"><h3>Online</h3><small>Off keeps every request, recording, reply and picture on this PC, whatever is chosen here and under Voice.</small></div>
      <Segments name="Online" options={SWITCH} value={s.online} disabled={s.status !== "off"} onChange={(online) => send({ online })} /></div>
  ),
  requests: (p) => <NeedRow name="requests" {...p} />,
  speech: (p) => <NeedRow name="speech" {...p} />,
  spoken: (p) => <NeedRow name="spoken" {...p} />,
  pictures: (p) => <NeedRow name="pictures" {...p} />,
  windows: (p) => <NeedRow name="windows" {...p} />,
  local: ({ state: s, send }) => {
    const local = [{ value: "", text: TESTED, note: "Tested with SOVA" }, ...(s.model && !s.models.includes(s.model) ? [{ value: s.model, text: s.model, note: s.models.length ? "Not found" : undefined }] : []), ...s.models.filter((m) => m !== TESTED).map((m) => ({ value: m, text: m, note: "Not tested with SOVA" }))]
    return (
      <div className="desk-row"><div className="desk-name"><h3>Model on this computer</h3><small>It answers requests that stay here, or get no answer from online.</small></div>
        <Menu name="Model on this computer" disabled={s.status !== "off"} value={s.model} options={local} onChange={(model) => send({ model })} /></div>
    )
  },
  agreed: ({ state: s, send, onRead }) => (
    <div className="desk-row"><div className="desk-name"><h3>{s.agreed ? "You agreed" : "SOVA works on this PC only"}</h3><small>{s.agreed ? "SOVA may use the companies you chose." : "Nothing goes to an online model until you agree."}</small></div>
      <button type="button" onClick={onRead}>{s.agreed ? "Read it again" : "Read and agree"}</button></div>
  ),
  calls: ({ state: s, send }) => (
    <Kept name="Count of online calls" off={!s.calls.old} onDelete={() => send({ forgetCalls: true })} ask="Delete the count? The last 24 hours stay, because the limits need them."
      more={!s.calls.all ? "No calls in the last 31 days." : `${s.calls.all === 1 ? "1 call" : `${s.calls.all} calls`} in the last 31 days, without any words. ${s.calls.old ? "" : "The last 24 hours stay, because the limits need them."}`} />
  ),
  browsed: ({ state: s, send }) => (
    <Kept name="Data of SOVA's browser" off={s.status !== "off" || !s.browsed} onDelete={() => send({ forgetBrowser: true })} ask="Delete all sign-ins, cookies and visits of SOVA's browser? This cannot be undone. You will have to sign in again."
      more={!s.browsed ? "There is none." : s.status === "off" ? "Sign-ins, cookies and visits. Close its window first." : "Sign-ins, cookies and visits. Stop SOVA to delete them."} />
  ),
  theme: ({ state: s, send }) => (
    <div className="desk-row"><div className="desk-name"><h3>Mode</h3></div><Segments name="Mode" options={THEMES} value={s.theme} onChange={(theme) => send({ theme })} /></div>
  ),
  colour: Colours,
  pill: ({ state: s, send }) => (
    <div className="desk-row"><div className="desk-name"><h3>Pill</h3><small>Glass lets the desktop shine through.</small></div><Segments name="Pill" options={PILLS} value={s.pill} onChange={(pill) => send({ pill })} /></div>
  ),
  cursor: ({ state: s, send }) => (
    <div className="desk-row"><div className="desk-name"><h3>Cursor</h3><small>SOVA's own cursor stays beside your mouse and shows what SOVA uses.</small></div><Segments name="Cursor" options={CURSORS} value={s.cursor} onChange={(cursor) => send({ cursor })} /></div>
  ),
} satisfies Record<string, (p: RowProps) => ReactNode>
export type RowName = keyof typeof ROWS
export const ROW_NAMES = Object.keys(ROWS) as RowName[]
export const Rows = ({ names, ...p }: { names: RowName[] } & RowProps) => <div className="desk-group">{names.map((n) => { const Row = ROWS[n] as (p: RowProps) => ReactNode; return <Row key={n} {...p} /> })}</div>

const TITLE = { off: "SOVA is off", starting: "SOVA is starting", on: "SOVA is on", stopping: "SOVA is stopping" }

/** What SOVA does now, with Run and Stop. `children` stand under it and stay in sight as well. */
export function Bar({ state: s, send, children }: { state: DeskState; send: Send; children?: ReactNode }) {
  const off = s.status === "off", busy = s.status === "starting" || s.status === "stopping", empty = off && !s.folders.length
  const words = s.shortcut.split("+").map(nameOf).join(" + ")
  const about = empty ? "Add a folder under Access, then press Run." : off ? "Press Run to use it." : s.status === "on" ? `Hold ${words} to talk, tap it to type.` : s.status === "starting" ? "This takes a few seconds." : "It finishes the file in hand first."
  return (
    <header className="desk-bar"><div>
      <Logo />
      <div className="desk-status" role="status"><h1>{TITLE[s.status]}{s.full && ", Full control"}</h1><p>{about}</p></div>
      {/* One button that changes its name, so it keeps the keyboard focus. */}
      <button type="button" className="desk-run" data-on={s.status === "on" || undefined} aria-disabled={busy || empty} onClick={() => { if (!busy && !empty) send(off ? { run: true } : { stop: true }) }}>
        {busy ? <i className="desk-wait" /> : off ? <Icon name="play" /> : <i />}{busy ? "Wait" : off ? "Run" : "Stop"}
      </button>
    </div>{children}</header>
  )
}

const LOCKED = "Stop SOVA to change these.", FREE = "Changes are saved at once."
export type Tab = { name: string; icon: keyof typeof PATHS; rows: RowName[] | "keys"; /** What stands above the settings while SOVA is off, and while it is on. */ off: string; on: string }
/** Which setting is in which tab: the user's pick of 2027-01-01. Voice has its own tab, so that no tab is long when everything is online. */
export const TABS: Tab[] = [
  { name: "Access", icon: "folder", rows: ["folders", "apps", "before"], off: FREE, on: LOCKED },
  { name: "Voice", icon: "voice", rows: ["shortcut", "microphone", "speech", "spoken"], off: FREE, on: `${LOCKED} Spoken replies can change at any time.` },
  { name: "Models", icon: "model", rows: ["online", "requests", "pictures", "windows", "local"], off: "For each need: this PC, or a company you choose.", on: LOCKED },
  { name: "Keys", icon: "key", rows: "keys", off: "For online models. One key can serve several needs. The limit counts all of them, speech too.", on: LOCKED },
  { name: "Privacy", icon: "lock", rows: ["agreed", "calls", "browser", "browsed"], off: "What may leave this PC, and what SOVA keeps on it.", on: "Stop SOVA to open its browser or delete the browser's data." },
  { name: "Style", icon: "style", rows: ["theme", "colour", "pill", "cursor"], off: FREE, on: FREE },
]
const HISTORY = "History"

export function Desk({ state: s, history, send }: { state: DeskState; history: HistoryState | null; send: Send }) {
  const [at, setAt] = useState(TABS[0].name), [reading, setReading] = useState(false), box = useRef<HTMLDivElement>(null)
  const open = (name: string) => { setAt(name); box.current?.scrollTo(0, 0); if (name === HISTORY) send({ history: "", count: 20 }) }
  const go = (to: RowName | "keys") => {
    const { name } = TABS.find((t) => t.rows === to || t.rows.includes(to as RowName))!
    open(name); requestAnimationFrame(() => box.current?.querySelector<HTMLElement>("[role=tab][data-state=active]")?.focus())
  }
  if (!s.answered || reading) return <Privacy first={!s.answered} agreed={s.agreed} companies={s.companies} onRules={(rules) => send({ rules })} onAnswer={(agree) => { setReading(false); if (agree !== undefined) send({ agree }) }} />
  return (
    <div className="desk" ref={box}>
      <Bar state={s} send={send} />
      <Tabs.Root value={at} onValueChange={open} orientation="vertical" asChild><main className="desk-main desk-tabbed">
        {s.problem && <div className="desk-problem" role="alert"><Icon name="alert" /><p>{s.problem}</p></div>}
        <Tabs.List className="desk-tabs" aria-label="Settings and history">{[...TABS, { name: HISTORY, icon: "history" as const }].map((t) => <Tabs.Trigger key={t.name} value={t.name} className="desk-tab" onClick={() => { if (t.name !== at) open(t.name) /* a screen reader presses without the mouse button */ }}><Icon name={t.icon} />{t.name}</Tabs.Trigger>)}</Tabs.List>
        <div className="desk-panels">
          {/* The settings stay there when another tab opens, so a half typed key is not lost. */}
          {TABS.map((t) => <Tabs.Content key={t.name} value={t.name} forceMount hidden={t.name !== at} tabIndex={-1}><p>{s.status === "off" ? t.off : t.on}</p>
            {t.rows === "keys" ? <KeyList state={s} send={send} /> : <Rows names={t.rows} state={s} send={send} onRead={() => setReading(true)} onGo={go} />}</Tabs.Content>)}
          <Tabs.Content value={HISTORY} tabIndex={-1}>{history && <History state={history} on={s.status === "on"} send={send} />}</Tabs.Content>
        </div>
      </main></Tabs.Root>
    </div>
  )
}
