// The user's own keys in the SOVA window. A key is typed here once and sent to Python, which gives it to Windows. It never comes back.
import { type FormEvent, useEffect, useRef, useState } from "react"
import { type DeskState, Icon, type Send } from "./desk"
import { Menu } from "./menu"

const OTHER = "Other"
const DAYS = [20, 60, 100, 200, 500, 1000]
const limits = (day: number | null) => [...[...new Set([...DAYS, ...(day ? [day] : [])])].sort((a, b) => a - b).map((n) => ({ value: `${n}`, text: `${n} calls a day` })), { value: "", text: "No limit", note: "SOVA does not hold back costs" }]

function AddKey({ state, send, onDone }: { state: DeskState; send: Send; onDone: () => void }) {
  const [company, setCompany] = useState(state.companies[0] ?? OTHER), [address, setAddress] = useState(""), [key, setKey] = useState(""), [name, setName] = useState(""), [wrong, setWrong] = useState("")
  const sent = useRef<{ state: DeskState; name: string }>(undefined), box = useRef<HTMLInputElement>(null)
  useEffect(() => { // the first state after sending says how it went
    if (!sent.current || sent.current.state === state) return
    const wanted = sent.current.name.toLowerCase(); sent.current = undefined
    if (state.problem) setWrong(state.problem)
    else if (state.keys.some((k) => k.name.toLowerCase() === wanted)) onDone()
  }, [state]) // eslint-disable-line
  const save = (e: FormEvent) => {
    e.preventDefault()
    if (!key.trim()) { setWrong("Paste the key first."); return box.current?.focus() }
    setWrong(""); sent.current = { state, name: name.trim() || company }
    send({ key: { company, address, name, key } })
  }
  return (
    <form className="desk-form" onSubmit={save} onKeyDown={(e) => { if (e.key === "Escape" && !e.defaultPrevented) onDone() }}>
      <div className="desk-field"><span>Company</span><Menu name="Company" value={company} options={[...state.companies.map((c) => ({ value: c, text: c })), { value: OTHER, text: OTHER, note: "Any company that speaks the OpenAI format" }]} onChange={(c) => { setCompany(c); setWrong("") }} /></div>
      {company === OTHER && <label className="desk-field"><span>Address</span><input value={address} onChange={(e) => setAddress(e.target.value)} placeholder="https://api.example.com/v1" spellCheck={false} autoComplete="off" /></label>}
      <label className="desk-field"><span>Key</span><input ref={box} type="password" value={key} onChange={(e) => { setKey(e.target.value); setWrong("") }} autoComplete="off" spellCheck={false} aria-invalid={!!wrong} aria-describedby="desk-key-wrong" /><small>Windows keeps it. SOVA never shows it again and sends it only to this company.</small></label>
      <label className="desk-field"><span>Name, if you like</span><input value={name} onChange={(e) => setName(e.target.value)} placeholder={company} maxLength={40} spellCheck={false} autoComplete="off" /><small>For voice we recommend a key of its own. You see its cost apart, and can remove it alone.</small></label>
      <p id="desk-key-wrong" className="desk-wrong" role="status">{wrong && <><Icon name="alert" /><span>{wrong}</span></>}</p>
      <div className="desk-buttons"><button type="button" onClick={onDone}>Cancel</button><button type="submit" className="desk-main-button">Save the key</button></div>
    </form>
  )
}

export function OwnKeys({ state: s, send }: { state: DeskState; send: Send }) {
  const [adding, setAdding] = useState(false), [sure, setSure] = useState(""), add = useRef<HTMLButtonElement>(null)
  const off = s.status === "off", back = () => requestAnimationFrame(() => add.current?.focus())
  useEffect(() => { if (!off) { setAdding(false); setSure("") } }, [off])
  return (
    <section aria-labelledby="desk-keys">
      <h2 id="desk-keys">Your keys</h2><p>{off ? "For online models. One key can serve several needs. The limit counts all of them, speech too." : "Stop SOVA to change these."}</p>
      <div className="desk-group">
        {s.keys.length > 0 && <ul className="desk-keylist">{s.keys.map((k) => <li key={k.name}>{sure === k.name
          ? <div className="desk-ask" role="group" aria-label={`Remove ${k.name}`} onKeyDown={(e) => { if (e.key === "Escape") { setSure(""); back() } }}><p>Remove the key “{k.name}”? What uses it comes back to this PC. SOVA cannot show it to you. To use it again you need a copy of your own.</p>
              <div className="desk-buttons"><button type="button" autoFocus onClick={() => { setSure(""); back() }}>Keep</button><button type="button" className="desk-main-button" onClick={() => { setSure(""); send({ unkey: k.name }); back() }}>Remove</button></div></div>
          : <><Icon name="key" /><span>{k.name}<small>Saved, for {k.host}</small></span><Menu name={`Limit for ${k.name}`} disabled={!off} value={k.day === null ? "" : `${k.day}`} options={limits(k.day)} onChange={(day) => send({ limit: { name: k.name, day: day ? +day : null } })} /><button type="button" className="desk-remove" disabled={!off} title="Remove this key" aria-label={`Remove the key ${k.name}`} onClick={() => setSure(k.name)}><Icon name="close" /></button></>}</li>)}</ul>}
        <div className="desk-add">{adding ? <AddKey state={s} send={send} onDone={() => { setAdding(false); back() }} /> : <button type="button" ref={add} disabled={!off} onClick={() => setAdding(true)}><Icon name="plus" />Add a key</button>}</div>
      </div>
    </section>
  )
}
